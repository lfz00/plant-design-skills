"""Datum 플랫폼 서버 (표준 라이브러리만). platform/index.html 을 내보내고, 에이전트 4개를 서버 안의 크론으로 돌린다.

실행: start_platform.bat  또는  python server.py
설정: .env 의 이름으로만 읽는다 — GEMINI_API_KEY (필수), GEMINI_MODEL (선택), DATUM_PORT (기본 8780), DATUM_TICK (크론 주기 초, 기본 10)
      키 값은 화면·로그·API 응답 어디에도 내보내지 않는다(있음/없음만).
외부 공개(선택): 기본은 127.0.0.1 전용이다. 프론트를 Vercel 에 두고 이 서버를 test.turnonagi.com 같은 주소로 열 때만 쓴다 —
      DATUM_HOST (바인딩 주소, 컨테이너·역프록시 뒤에서는 0.0.0.0) · DATUM_ALLOWED_HOSTS (허용할 Host, 쉼표) · DATUM_ALLOWED_ORIGINS (허용할 Origin 전체 주소, 쉼표).
      이 서버에는 로그인이 없다. 외부에 열면 앞단(역프록시·접근 제어)에서 막아야 한다.
포트 안전: turnonagi.com(nginx·백엔드)이 같은 PC 에서 돈다. 그쪽 포트(RESERVED_PORTS)나 이미 떠 있는 포트에는 붙지 않고 종료한다.
작업 폴더: work/<프로젝트>/  input/ · hmb/ · system/ · layout/ · _handoff/(md 트리거) · _harness/
"""
import json, os, re, shutil, socket, sys, threading, urllib.parse
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORK = Path(os.environ.get("DATUM_WORK") or ROOT / "work")  # 시험할 때만 다른 폴더로 바꾼다
TRASH = ".trash"  # 삭제한 프로젝트는 work/.trash/<이름>-<시각> 로 옮긴다(되살릴 수 있게)
NAME_RE = re.compile(r"^[0-9A-Za-z가-힣_\-]{1,40}$")
DOC_EXT = {".md", ".txt", ".csv", ".json"}
MAX_UPLOAD = 2 * 1024 * 1024
CTYPE = {".md": "text/markdown; charset=utf-8", ".txt": "text/plain; charset=utf-8", ".json": "application/json; charset=utf-8",
         ".svg": "image/svg+xml", ".png": "image/png", ".log": "text/plain; charset=utf-8", ".html": "text/html; charset=utf-8",
         ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", ".dxf": "application/dxf", ".drawio": "application/xml"}
DOWNLOAD = {".xlsx", ".dxf", ".drawio"}


def load_env(path):
    """KEY=VALUE 줄을 환경변수로 올린다. 이미 있는 환경변수가 우선."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        os.environ.setdefault(name.strip(), value.strip().strip('"').strip("'"))


load_env(ROOT / ".env")
PORT = int(os.environ.get("DATUM_PORT", "8780"))


def csv_env(name):
    return {v.strip().rstrip("/").lower() for v in os.environ.get(name, "").split(",") if v.strip()}


HOST = os.environ.get("DATUM_HOST") or "127.0.0.1"  # 빈 값이면 모든 네트워크에 열리므로 or 로 막는다
EXTRA_HOSTS, EXTRA_ORIGINS = csv_env("DATUM_ALLOWED_HOSTS"), csv_env("DATUM_ALLOWED_ORIGINS")
ALLOWED_HOSTS = {"127.0.0.1", "localhost"} | EXTRA_HOSTS
ALLOWED_ORIGINS = {f"http://127.0.0.1:{PORT}", f"http://localhost:{PORT}"} | EXTRA_ORIGINS
from runtime import agents, llm  # noqa: E402  (.env 를 읽은 뒤 불러온다)
from runtime.scheduler import Scheduler  # noqa: E402

SCHED = Scheduler(WORK, tick=int(os.environ.get("DATUM_TICK", "10")))
STAGE_INPUTS = agents.STAGE_INPUTS


def project_dir(name):
    if not name or not NAME_RE.match(name):
        raise ValueError("프로젝트 이름은 한글·영문·숫자·_- 1~40자")
    return WORK / name


def projects():
    out = []
    for p in sorted(WORK.glob("*")):
        if p.is_dir() and (p / "_handoff").is_dir():
            trig = agents.handoff.triggers(p)
            out.append({"name": p.name, "inputs": [f.name for f in agents.input_files(p)], "handoffs": len(trig),
                        "last": trig[-1][4].name if trig else None})
    return out


def handoffs(W):
    status = {}
    for r in agents.handoff.ledger(W):
        status[r["id"]] = r["event"]
    out = []
    for tid, frm, to, kind, p in agents.handoff.triggers(W):
        meta = agents.handoff.parse(p)
        out.append({"id": tid, "file": p.name, "from": frm, "to": to, "kind": kind, "created": meta.get("created"),
                    "stage": meta.get("stage"), "round": meta.get("round"), "reply_to": meta.get("reply_to"),
                    "inputs": [i[0] for i in meta["inputs"]], "status": status.get(tid, "waiting"),
                    "body": p.read_text(encoding="utf-8").split("\n---\n", 1)[-1].strip()[:20000]})
    return out


def outputs(W):
    want = ["hmb/hmb.json", "hmb/hmb.svg", "hmb/hmb.png", "hmb/hmb.drawio", "hmb/hmb.html", "hmb/report.md", "system/calc_spec.json", "system/equipment.json",
            "system/calc.xlsx", "system/system.html", "system/report.md", "layout/layout.json", "layout/layout.svg", "layout/layout.dxf",
            "layout/site/index.html", "layout/site/axo.html", "layout/report.md",
            "layout/layout_rationale.md", "_harness/brief.md", "_harness/loop_log.md", "_harness/review_package.md"]
    return {f: (W / f).stat().st_size for f in want if (W / f).is_file()}


def busy_on(name):
    return any(b and b[0] == name for b in SCHED.busy.values())


def trash(name):
    """프로젝트 폴더를 work/.trash 로 옮긴다. 실행 중이면 거부."""
    W = project_dir(name)
    if not W.is_dir():
        raise ValueError(f"{name} 프로젝트가 없습니다")
    if busy_on(name):
        raise ValueError(f"{name} 은 에이전트가 작업 중입니다. 끝난 뒤 다시 시도하세요")
    dest = WORK / TRASH / f"{name}-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(W), str(dest))
    return dest


def rerun(name):
    """같은 입력 문서와 첫 요청으로 처음부터 다시 돌린다. 지금 결과는 휴지통으로."""
    W = project_dir(name)
    if not W.is_dir():
        raise ValueError(f"{name} 프로젝트가 없습니다")
    first = next((p for _, frm, to, kind, p in agents.handoff.triggers(W) if frm == "human" and to == "orchestrator" and kind == "task"), None)
    text = first.read_text(encoding="utf-8").split("\n---\n", 1)[-1].strip() if first else ""
    text = text or "input 문서로 설계 패키지(HMB → 계산서 → 배치도)를 만들어줘."
    dest = trash(name)
    (W / "_handoff").mkdir(parents=True)
    if (dest / "input").is_dir():
        shutil.copytree(dest / "input", W / "input")
    else:
        (W / "input").mkdir()
    p = agents.emit(W, "human", "orchestrator", "task", text, inputs=[agents.rel(W, f) for f in agents.input_files(W)])
    return {"trigger": p.name, "trashed": dest.name, "text": text}


def message(req):
    W = project_dir(str(req.get("project", "")))
    agent, text = str(req.get("agent", "")), str(req.get("text", "")).strip()
    if not text:
        raise ValueError("메시지가 비었습니다")
    docs = [agents.rel(W, p) for p in agents.input_files(W)]
    if agent == "orchestrator":
        p = agents.emit(W, "human", "orchestrator", "task", text, inputs=docs)
    elif agent in agents.STAGES:
        missing = [i for i in STAGE_INPUTS[agent] if not (W / i).is_file()]
        if missing:
            raise ValueError(f"{agent} 단독 실행에 필요한 파일이 없습니다: {', '.join(missing)}. 앞 단계를 먼저 돌리세요.")
        p = agents.emit(W, "human", agent, "task", text, stage=agent.upper(), round_="1", inputs=docs + STAGE_INPUTS[agent])
    else:
        raise ValueError("알 수 없는 에이전트")
    return {"ok": True, "trigger": p.name}


# 같은 PC 에서 도는 turnonagi.com 이 쓰는 포트: nginx 80·9080, 프론트 3001-3003, 백엔드 5001-5003·6001-6003·7001-7003·8001-8003,
# 임베딩 8080, 로컬 LLM 11434, cloudflared 지표 20241. 여기에 붙으면 그쪽과 섞이거나 가로채므로 서버를 올리지 않는다.
RESERVED_PORTS = {80, 443, 3001, 3002, 3003, 5001, 5002, 5003, 6001, 6002, 6003, 7001, 7002, 7003, 8001, 8002, 8003, 8080, 9080, 11434, 20241}


class DatumServer(ThreadingHTTPServer):
    """이미 쓰는 포트에는 붙지 않는다. 기본값(SO_REUSEADDR)은 Windows 에서 nginx 같은 서비스와 같은 포트를 조용히 공유한다."""
    allow_reuse_address = os.name != "nt"  # 리눅스(컨테이너)는 재시작 때 TIME_WAIT 때문에 필요하고, 살아 있는 리스너와는 공유되지 않는다

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):  # Windows 전용: 0.0.0.0 끼리뿐 아니라 127.0.0.1 로 떠 있는 서비스 위에 겹쳐 붙는 것도 막는다
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def port_guard():
    """서버를 올리면 안 되는 사유를 돌려준다(없으면 None). 0.0.0.0 으로 떠 있는 서비스 위에 127.0.0.1 로 겹쳐 붙는 것은 소켓 옵션으로 못 막아서 직접 접속해 본다."""
    if PORT in RESERVED_PORTS:
        return f"포트 {PORT} 은 turnonagi.com 쪽 서비스가 쓰는 포트다. DATUM_PORT 를 바꾼다."
    for host in ("127.0.0.1", "::1"):
        try:
            socket.create_connection((host, PORT), timeout=0.5).close()
        except OSError:
            continue
        return f"포트 {PORT} 에 이미 다른 프로그램이 떠 있다({host}). 그 서비스를 건드리지 않으려고 서버를 올리지 않는다."
    return None


class Handler(BaseHTTPRequestHandler):
    server_version = "DatumPlatform/1.0"

    def log_message(self, fmt, *args):
        pass

    _rejected = set()

    def _ok_host(self):
        host = (self.headers.get("Host") or "").split(":")[0].lower()
        origin = self.headers.get("Origin")
        ok = host in ALLOWED_HOSTS and (origin is None or origin.rstrip("/").lower() in ALLOWED_ORIGINS)
        if not ok and (host, origin) not in self._rejected:  # 같은 조합은 한 번만 — 외부 접속이 왜 막히는지 서버 창에서 보이게
            self._rejected.add((host, origin))
            print(f"  [거절] Host={host!r} Origin={origin!r} {self.command} {self.path.split('?')[0]}", flush=True)
        return ok

    def _send(self, code, body, ctype, extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def _body(self, limit=200000):
        n = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(min(n, limit))

    def do_GET(self):
        if not self._ok_host():
            return self._json(403, {"error": "forbidden"})
        u = urllib.parse.urlparse(self.path)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        try:
            if u.path in ("/", "/index.html"):
                return self._send(200, (ROOT / "platform/index.html").read_bytes(), "text/html; charset=utf-8")
            if u.path.startswith("/site/"):  # 배치도 성과품 정적 사이트: /site/<프로젝트>/<경로> → work/<프로젝트>/layout/site/<경로>
                parts = urllib.parse.unquote(u.path).split("/", 3)
                root = (project_dir(parts[2]) / "layout" / "site").resolve()
                f = (root / (parts[3] if len(parts) > 3 and parts[3] else "index.html")).resolve()
                if (root not in f.parents and f != root) or not f.is_file() or f.suffix.lower() not in CTYPE:
                    return self._json(404, {"error": "not found"})
                extra = {"Content-Disposition": f'attachment; filename="{f.name}"'} if "/files/" in f.as_posix() else None
                return self._send(200, f.read_bytes(), CTYPE[f.suffix.lower()], extra)
            if u.path == "/api/status":
                return self._json(200, {"live": True, "llm": llm.status(), "scheduler": SCHED.state(),
                                        "tools": {"libreoffice": bool(shutil.which("soffice") or Path("C:/Program Files/LibreOffice/program/soffice.exe").is_file()),
                                                  "drawio": (Path.home() / "AppData/Local/Programs/draw.io/draw.io.exe").is_file() or bool(shutil.which("drawio"))}})
            if u.path == "/api/projects":
                return self._json(200, projects())
            if u.path == "/api/handoffs":
                return self._json(200, handoffs(project_dir(q.get("project"))))
            if u.path == "/api/outputs":
                return self._json(200, outputs(project_dir(q.get("project"))))
            if u.path == "/api/file":
                W = project_dir(q.get("project")).resolve()
                f = (W / q.get("path", "")).resolve()
                if W not in f.parents or not f.is_file() or f.suffix.lower() not in CTYPE:
                    return self._json(404, {"error": "not found"})
                extra = {"Content-Disposition": f'attachment; filename="{f.name}"'} if f.suffix.lower() in DOWNLOAD else None
                return self._send(200, f.read_bytes(), CTYPE[f.suffix.lower()], extra)
            if u.path == "/api/progress":  # 진행 보드: since 번째 이후 이벤트만
                W = project_dir(q.get("project"))
                lines = agents.rd(W / "_handoff/progress.jsonl").splitlines()
                since = max(0, int(q.get("since", "0") or 0))
                return self._json(200, {"total": len(lines), "events": [json.loads(l) for l in lines[since:since + 500] if l.strip()],
                                        "scheduler": SCHED.state()})
            if u.path == "/api/log":
                W = project_dir(q.get("project"))
                lines = agents.rd(W / "_handoff/cron.log").splitlines()[-200:]
                return self._json(200, {"cron": lines, "loop": agents.rd(W / "_harness/loop_log.md")})
        except ValueError as e:
            return self._json(400, {"error": str(e)})
        except (BrokenPipeError, ConnectionResetError):
            return
        except Exception as e:  # 예외로 연결이 끊기면 화면이 서버가 없다고 보고 데모로 떨어진다
            return self._json(500, {"error": llm.redact(type(e).__name__)})
        self._json(404, {"error": "not found"})

    def do_POST(self):
        if not self._ok_host():
            return self._json(403, {"error": "forbidden"})
        u = urllib.parse.urlparse(self.path)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        try:
            if u.path == "/api/upload":
                W = project_dir(q.get("project"))
                name = Path(urllib.parse.unquote(self.headers.get("X-Filename") or "")).name[:120]
                if Path(name).suffix.lower() not in DOC_EXT:
                    return self._json(200, {"ok": False, "message": "md·txt·csv·json 문서만 받습니다"})
                if int(self.headers.get("Content-Length") or 0) > MAX_UPLOAD:
                    return self._json(200, {"ok": False, "message": "2MB 를 넘는 파일은 받지 않습니다"})
                agents.wr(W / "input" / name, self._body(MAX_UPLOAD).decode("utf-8", "replace"))
                return self._json(200, {"ok": True, "file": f"input/{name}"})
            raw = self._body()
            try:
                raw = raw.decode("utf-8")
            except UnicodeDecodeError:  # 한국어 Windows 콘솔 도구(curl 등)는 cp949 로 보낼 때가 있다
                raw = raw.decode("cp949", "replace")
            req = json.loads(raw or "{}")
            if u.path == "/api/projects":
                W = project_dir(str(req.get("name", "")))
                (W / "input").mkdir(parents=True, exist_ok=True)
                (W / "_handoff").mkdir(exist_ok=True)
                if req.get("sample"):
                    for f in (ROOT / "runtime/samples/feedwater").glob("*.md"):
                        shutil.copyfile(f, W / "input" / f.name)
                return self._json(200, {"ok": True, "project": W.name})
            if u.path == "/api/message":
                return self._json(200, message(req))
            if u.path == "/api/projects/delete":
                dest = trash(str(req.get("project", "")))
                return self._json(200, {"ok": True, "trashed": f"work/{TRASH}/{dest.name}"})
            if u.path == "/api/projects/rerun":
                return self._json(200, {"ok": True, **rerun(str(req.get("project", "")))})
            if u.path == "/api/rebuild":  # 이미 끝난 프로젝트의 성과품을 규칙 스크립트로 (다시) 만든다. Gemini 호출 없음
                W = project_dir(str(req.get("project", "")))
                res = agents.build_deliverables(W, force=bool(req.get("force")))
                return self._json(200, {"ok": all(s != "fail" for _, s, _ in res), "results": [{"name": n, "state": s, "detail": d} for n, s, d in res]})
            if u.path == "/api/scheduler":
                a = req.get("action")
                if a == "start":
                    SCHED.start()
                elif a == "stop":
                    SCHED.stop()
                return self._json(200, SCHED.state())
        except (ValueError, json.JSONDecodeError) as e:
            return self._json(400, {"error": llm.redact(str(e))})
        self._json(404, {"error": "not found"})


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")
        except Exception:
            pass
    why = port_guard()
    if why:
        print(f"[중단] {why}", flush=True)
        sys.exit(1)
    WORK.mkdir(exist_ok=True)
    st = llm.status()
    print(f"Datum 플랫폼 서버: http://{HOST}:{PORT}  (종료: Ctrl+C)")
    print(f"  Gemini  GEMINI_API_KEY {'있음' if st['hasKey'] else '없음'} · {st['message']}" + (f" · 모델 {st['model']}" if st.get("model") else ""))
    print(f"  크론    {SCHED.tick}초마다 · 작업 폴더 {WORK}")
    if EXTRA_HOSTS or EXTRA_ORIGINS:
        print(f"  외부    허용 Host {', '.join(sorted(EXTRA_HOSTS)) or '없음'} · 허용 Origin {', '.join(sorted(EXTRA_ORIGINS)) or '없음'}")
        print("  [주의]  이 서버에는 로그인이 없다. 앞단에서 접근을 막지 않으면 누구나 GEMINI_API_KEY 로 에이전트를 돌릴 수 있다.")
    for p in sorted(WORK.glob("*")):  # 성과품 기능이 생기기 전에 끝난 프로젝트도 켤 때 채운다 (없거나 원본보다 오래된 것만)
        if p.is_dir() and (p / "_handoff").is_dir():
            try:
                res = agents.build_deliverables(p)
            except Exception as e:
                print(f"  성과품  {p.name}: 실패 {type(e).__name__}")
                continue
            built, failed = [n for n, s, _ in res if s == "built"], [f"{n}({d})" for n, s, d in res if s == "fail"]
            if built or failed:
                print(f"  성과품  {p.name}: " + (f"새로 만듦 {', '.join(built)}" if built else "") + (f" · 실패 {', '.join(failed)}" if failed else ""))
    try:
        httpd = DatumServer((HOST, PORT), Handler)
    except OSError as e:  # 크론을 켜기 전에 실패해야 한다
        print(f"[중단] {HOST}:{PORT} 에 붙지 못했다 ({e}). 다른 프로그램이 쓰는 포트일 수 있다.", flush=True)
        sys.exit(1)
    SCHED.start()
    httpd.serve_forever()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        SCHED.stop()
        print("\n서버를 멈췄습니다.")
