"""Gemini 로 도는 에이전트 4개. 트리거 md 하나를 받아 일을 하고, 결과를 다음 md 로 남긴다.

역할 분담은 스킬과 같다: Gemini 는 JSON 초안(hmb.json · calc_spec.json · layout.json)·레드팀·판정만 맡고,
물성·계산·검사·도면·출처 확인은 .claude/skills/*/scripts 가 맡는다. 검사가 FAIL 이면 그 출력을 Gemini 에게 돌려 고치게 한다.
진행 상황은 W/_handoff/progress.jsonl 에 이벤트로 남는다(화면의 진행 보드가 읽는다).
"""
import argparse, json, re, shutil, subprocess, sys, time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from . import llm

ROOT = Path(__file__).resolve().parent.parent
SK = ROOT / ".claude" / "skills"
PY = sys.executable
sys.path.insert(0, str(SK / "plant-orchestrator" / "scripts"))
import handoff  # noqa: E402

STAGES = ["hmb", "system", "layout"]
NEXT = {"hmb": "system", "system": "layout", "layout": None}
SKILL_OF = {"hmb": "hmb-diagram", "system": "system-calc", "layout": "layout-drawing", "orchestrator": "plant-orchestrator"}
FIX_TRIES = 3
MAX_ROUNDS = 3
DOC_LIMIT = 60000


# ── 공통 ──────────────────────────────────────────────────────────────
def sh(args, cwd=ROOT, timeout=600):
    r = subprocess.run([str(a) for a in args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    return r.returncode, (r.stdout + r.stderr).strip()


def last_line(text):
    lines = [l for l in text.splitlines() if l.strip()]
    return lines[-1] if lines else ""


def rd(p):
    return Path(p).read_text(encoding="utf-8") if Path(p).is_file() else ""


def wr(p, text):
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    Path(p).write_text(text, encoding="utf-8", newline="\n")


def wj(p, obj):
    wr(p, json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


def skill(name):
    return rd(SK / SKILL_OF.get(name, name) / "SKILL.md")


def input_files(work):
    d = Path(work) / "input"
    return sorted(p for p in d.glob("*") if p.is_file() and p.suffix.lower() in (".md", ".txt", ".csv", ".json")) if d.is_dir() else []


def docs_text(work):
    out, n = [], 0
    for p in input_files(work):
        t = rd(p)
        out.append(f"=== 파일: input/{p.name} ===\n{t}")
        n += len(t)
        if n > DOC_LIMIT:
            out.append("(이후 문서는 길이 제한으로 생략)")
            break
    return "\n\n".join(out) or "(입력 문서 없음)"


def rel(work, p):
    return Path(p).resolve().relative_to(Path(work).resolve()).as_posix()


def md_list(items):
    return "\n".join(f"- {x}" for x in items) if items else "- 없음"


def unknown_lines(check_out):
    return [l[len("[미확인] "):] for l in check_out.splitlines() if l.startswith("[미확인]")]


def dd_check(html):
    """diagram-design 레이어의 self_check (접근성 SVG 계약·단일 파일 안전·viewBox 안 내용). 레이어가 없으면 미확인."""
    sc = SK / "diagram-design/scripts/self_check.py"
    return sh([PY, sc, html]) if sc.is_file() else (0, "self_check 없음 (diagram-design 레이어 미설치) · 미확인")


def build_deliverables(work, force=False):
    """이미 있는 hmb.json · calc_spec/equipment.json · layout.json 으로 성과품(hmb.html · system.html · layout/site)을 만든다.
    Gemini 를 부르지 않는다(규칙 스크립트만). 성과품이 없거나 원본보다 오래됐을 때만 만들고, force 면 항상 만든다.
    이 기능이 생기기 전에 끝난 프로젝트를 채우는 데 쓴다. 반환: [(이름, 상태 'built'|'skip'|'fail', 설명)]"""
    W = Path(work)
    res = []

    def stale(out, *srcs):
        out = Path(out)
        return force or not out.is_file() or out.stat().st_mtime < max(Path(s).stat().st_mtime for s in srcs)

    hmb, spec, eq, lay = W / "hmb/hmb.json", W / "system/calc_spec.json", W / "system/equipment.json", W / "layout/layout.json"
    jobs = []
    if hmb.is_file():
        jobs.append(("hmb.html", W / "hmb/hmb.html", [hmb], [PY, SK / "hmb-diagram/scripts/hmb_html.py", hmb, "--out", W / "hmb"], W / "hmb/hmb.html"))
    if hmb.is_file() and spec.is_file() and eq.is_file():
        jobs.append(("system.html", W / "system/system.html", [eq, spec, hmb], [PY, SK / "system-calc/scripts/system_html.py", spec, hmb, W / "system"], W / "system/system.html"))
    if lay.is_file() and eq.is_file():
        jobs.append(("layout/site", W / "layout/site/index.html", [lay, eq], [PY, SK / "layout-drawing/scripts/layout_site.py", lay, "--out", W / "layout/site"], W / "layout/site/axo.html"))
    for name, outp, srcs, cmd, checked in jobs:
        if not stale(outp, *srcs):
            res.append((name, "skip", "최신"))
            continue
        code, out = sh(cmd)
        if code:
            res.append((name, "fail", last_line(out)[:160]))
            continue
        c2, o2 = dd_check(checked)
        res.append((name, "built" if c2 == 0 else "fail", f"self_check {last_line(o2)[:80]}"))
    return res


def warn_lines(check_out):
    return [l[len("[WARN] "):] for l in check_out.splitlines() if l.startswith("[WARN]")]


# ── 진행 이벤트 (화면의 진행 보드용) ──────────────────────────────────────
def pevent(work, **ev):
    p = Path(work) / "_handoff" / "progress.jsonl"
    p.parent.mkdir(parents=True, exist_ok=True)
    ev = {"ts": round(time.time(), 2), "t": datetime.now().astimezone().isoformat(timespec="seconds"), **ev}
    with open(p, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(ev, ensure_ascii=False) + "\n")


@contextmanager
def step(work, agent, kind, name):
    """kind: ai(Gemini) · rule(스크립트). with 블록 안에서 s['detail'] 을 채우면 끝 이벤트에 실린다."""
    s = {"detail": "", "ok": True}
    t0 = time.time()
    pevent(work, agent=agent, phase="start", kind=kind, name=name)
    try:
        yield s
    except Exception as e:
        s["ok"], s["detail"] = False, llm.redact(f"{type(e).__name__}: {e}")[:300]
        raise
    finally:
        pevent(work, agent=agent, phase="end", kind=kind, name=name, ok=s["ok"], sec=round(time.time() - t0, 1), detail=str(s["detail"])[:300])


def excerpt(body, n=220):
    lines = [l.strip("#|- ").strip() for l in body.splitlines() if l.strip() and not l.startswith("|---")]
    return " · ".join(lines)[:n]


def emit(work, frm, to, kind, body, stage=None, round_=None, reply_to=None, inputs=()):
    tmp = Path(work) / "_handoff" / f".body-{frm}-{datetime.now().strftime('%H%M%S%f')}.md"
    wr(tmp, body)
    try:
        p = handoff.emit(argparse.Namespace(work=Path(work), frm=frm, to=to, kind=kind, stage=stage, round=round_,
                                            reply_to=reply_to, input=[i for i in inputs if (Path(work) / i).is_file()] or None,
                                            body=str(tmp)))
    finally:
        tmp.unlink(missing_ok=True)
    pevent(work, agent=frm, phase="handoff", kind="md", name=p.name, frm=frm, to=to, md_kind=kind, stage=stage, round=round_, detail=excerpt(body))
    return p


def log(work, agent, msg):
    line = f"{datetime.now().astimezone().isoformat(timespec='seconds')} [{agent}] {msg}"
    with open(Path(work) / "_handoff" / "cron.log", "a", encoding="utf-8", newline="\n") as f:
        f.write(line + "\n")


RULES = """규칙:
- 숫자는 입력 문서에 적힌 값만 쓴다. 추정·보간·경험값을 만들지 않는다. 근거가 없으면 null 로 두고 questions 에 묻는다.
- 모든 값에 source 를 단다: 'input/<파일>.md §절' 형식. 규칙 단계(source_check.py)가 그 파일·절이 실제로 있는지 기계적으로 확인한다.
- questions 에는 네 단계 입력으로 풀리지 않은 것만 쓴다. 지시·브리프에 이미 있는 질문은 되풀이하지 않는다.
- 형식은 예시 JSON 과 같은 키 구조를 지킨다. 다른 설명 문장 없이 JSON 하나만 답한다."""


def task_view(meta, body, prev_name, prev):
    if meta.get("kind") == "rework":
        return f"[이전 {prev_name}]\n{prev}\n\n[이번에 고칠 결함 — 결함이 가리킨 곳만 고친다]\n{body}\n"
    return f"[지시]\n{body}\n"


# ── HMB ──────────────────────────────────────────────────────────────
def run_hmb(work, meta, body):
    W, A = Path(work), "hmb"
    out = W / "hmb"
    system = (f"너는 플랜트 설계 '{SKILL_OF['hmb']}' 스킬의 블루팀(작성자)이다. 아래 SKILL.md 의 계약을 따른다.\n\n{skill('hmb')}\n\n{RULES}\n"
              "- h, rho 는 null 로 둔다. 규칙 단계(CoolProp)가 채운다. phase 는 L, V, sat_L, sat_V 중 하나.\n"
              "- duty_kW 는 문서에 값이 있을 때만. 없으면 null (규칙 단계가 에너지수지로 산출하고 그 사실을 기록한다).\n"
              "- 노드 x, y 는 흐름이 왼쪽→오른쪽으로 읽히게 200 간격 격자로. 경계(boundary)도 노드로 둔다.\n"
              '답 형식: {"hmb": <hmb.json>, "assumptions": [문장], "questions": [문장]}')
    user = (f"[입력 문서]\n{docs_text(W)}\n\n[예시 hmb.json — 형식만 참고, 값은 쓰지 말 것]\n{rd(SK / 'hmb-diagram/examples/hmb.json')}\n\n"
            + task_view(meta, body, "hmb.json", rd(out / "hmb.json")))
    with step(W, A, "ai", "Gemini · hmb.json 초안 작성") as s:
        res = llm.generate("hmb_author", system, user)
        s["detail"] = f"노드 {len(res['hmb'].get('nodes', []))} · 스트림 {len(res['hmb'].get('streams', []))}"
    check, props = "", ""
    for i in range(FIX_TRIES):
        wj(out / "hmb.json", res["hmb"])
        with step(W, A, "rule", "CoolProp · h·ρ 채우기, duty 산출") as s:
            _, props = sh([PY, SK / "hmb-diagram/scripts/hmb_props.py", out / "hmb.json", "--derive-duty"])
            s["detail"] = f"물성 {props.count('[OK]')}개 · duty 산출 {props.count('[산출]')} · 미확인 {props.count('[미확인]')}"
        with step(W, A, "rule", "hmb_check · 질량·에너지 수지") as s:
            code, check = sh([PY, SK / "hmb-diagram/scripts/hmb_check.py", out / "hmb.json"])
            s["detail"], s["ok"] = last_line(check), code == 0
        if code == 0:
            break
        with step(W, A, "ai", f"Gemini · 검사 FAIL 수정 ({i + 1}/{FIX_TRIES})"):
            fix = llm.generate("hmb_fix", system, f"{user}\n\n[현재 hmb.json]\n{rd(out / 'hmb.json')}\n\n[규칙 검사 결과 — FAIL 을 고친다. 허용오차는 바꾸지 않는다]\n{check}")
        res = {**res, **fix}
    with step(W, A, "rule", "다이어그램 생성 · drawio 검증") as s:
        sh([PY, SK / "hmb-diagram/scripts/hmb_build.py", out / "hmb.json", "--out", out])
        code, check = sh([PY, SK / "hmb-diagram/scripts/hmb_check.py", out / "hmb.json", "--diagram", out / "hmb.drawio"])
        wr(out / "check.txt", check + "\n")
        extra = []
        if (SK / "drawio-skill/scripts/validate.py").is_file():
            _, v = sh([PY, SK / "drawio-skill/scripts/validate.py", out / "hmb.drawio", "--score"])
            extra.append(f"drawio validate: {last_line(v)}")
        s["detail"] = " · ".join([last_line(check)] + extra)
    drawio = shutil.which("drawio") or next((p for p in [Path.home() / "AppData/Local/Programs/draw.io/draw.io.exe"] if p.is_file()), None)
    if drawio:
        with step(W, A, "rule", "draw.io · PNG 내보내기") as s:
            sh([drawio, "-x", "-f", "png", "--width", "2000", "-o", out / "hmb.png", out / "hmb.drawio"], timeout=180)
            s["ok"] = (out / "hmb.png").is_file()
            extra.append("hmb.png 내보냄" if s["ok"] else "PNG 내보내기 실패")
    with step(W, A, "rule", "diagram-design · hmb.html (흐름도 + 에너지 Sankey)") as s:
        sh([PY, SK / "hmb-diagram/scripts/hmb_html.py", out / "hmb.json", "--out", out])
        c2, o2 = dd_check(out / "hmb.html")
        s["ok"], s["detail"] = c2 == 0, last_line(o2)
        extra.append(f"diagram-design self_check: {last_line(o2)}")
    report = (f"# HMB 완료 보고 (r{meta.get('round') or 1})\n\n- 검사 {last_line(check)}\n" + "".join(f"- {e}\n" for e in extra) +
              f"\n## 미확인\n{md_list(unknown_lines(check))}\n\n## 가정\n{md_list(res.get('assumptions'))}\n\n## 질문\n{md_list(res.get('questions'))}\n\n"
              f"## 물성 채우기\n```\n{props}\n```\n")
    wr(out / "report.md", report)
    return code, report, ["hmb/hmb.json", "hmb/hmb.drawio", "hmb/hmb.html", "hmb/check.txt"]


# ── SYSTEM ────────────────────────────────────────────────────────────
def run_system(work, meta, body):
    W, A = Path(work), "system"
    out = W / "system"
    hmb = W / "hmb/hmb.json"
    if not hmb.is_file():
        raise RuntimeError("hmb/hmb.json 이 없습니다. HMB 단계를 먼저 돌리세요.")
    system = (f"너는 '{SKILL_OF['system']}' 스킬의 블루팀이다. 아래 SKILL.md 의 계약을 따른다.\n\n{skill('system')}\n\n{RULES}\n"
              "- 계산은 하지 않는다. 계산 항목(type)과 스트림 연결, 파라미터(값+출처), footprint·clearance_mm·pull_space_mm 만 정한다.\n"
              "- type 은 vessel, pump, hx, line 만. 스트림 id 는 hmb.json 에 있는 것만. 기기 tag 는 hmb.json 노드 id 와 같게.\n"
              '답 형식: {"calc_spec": <calc_spec.json>, "assumptions": [문장], "questions": [문장]}')
    user = (f"[hmb.json]\n{rd(hmb)}\n\n[입력 문서]\n{docs_text(W)}\n\n[예시 calc_spec.json — 형식만 참고]\n{rd(SK / 'system-calc/examples/calc_spec.json')}\n\n"
            + task_view(meta, body, "calc_spec.json", rd(out / "calc_spec.json")))
    with step(W, A, "ai", "Gemini · 계산 항목·파라미터 선정 (calc_spec)") as s:
        res = llm.generate("system_author", system, user)
        s["detail"] = " · ".join(f"{it.get('tag')}({it.get('type')})" for it in res["calc_spec"].get("items", []))
    check, recalc = "", "LibreOffice 없음 → 재계산 미확인"
    soffice = shutil.which("soffice") or Path("C:/Program Files/LibreOffice/program/soffice.exe").is_file()
    for i in range(FIX_TRIES):
        wj(out / "calc_spec.json", res["calc_spec"])
        with step(W, A, "rule", "calc_build · 엑셀 수식 + Python 계산") as s:
            code, b = sh([PY, SK / "system-calc/scripts/calc_build.py", out / "calc_spec.json", hmb, "--out", out])
            s["ok"], s["detail"] = code == 0, last_line(b)
        if code:
            check = b
        else:
            if soffice:
                with step(W, A, "rule", "LibreOffice · 엑셀 재계산") as s:
                    _, recalc = sh([PY, SK / "system-calc/scripts/recalc_lo.py", out / "calc.xlsx"], timeout=300)
                    s["detail"] = (json.loads(recalc).get("status") if recalc.strip().startswith("{") else recalc)[:80]
            with step(W, A, "rule", "calc_check · 엑셀=Python 대조, 판정") as s:
                code, check = sh([PY, SK / "system-calc/scripts/calc_check.py", out / "calc_spec.json", hmb, out])
                s["ok"], s["detail"] = code == 0, last_line(check)
        if code == 0:
            break
        with step(W, A, "ai", f"Gemini · 검사 FAIL 수정 ({i + 1}/{FIX_TRIES})"):
            fix = llm.generate("system_fix", system, f"{user}\n\n[현재 calc_spec.json]\n{rd(out / 'calc_spec.json')}\n\n[규칙 검사 결과 — FAIL 을 고친다. 판정 기준은 바꾸지 않는다]\n{check}")
        res = {**res, **fix}
    wr(out / "check.txt", check + "\n")
    dd_line = "system.html 미생성 (계산서 생성 실패)"
    if (out / "equipment.json").is_file():
        with step(W, A, "rule", "diagram-design · system.html (기기 사이징 다이어그램)") as s:
            sh([PY, SK / "system-calc/scripts/system_html.py", out / "calc_spec.json", hmb, out])
            c2, o2 = dd_check(out / "system.html")
            s["ok"], s["detail"] = c2 == 0, last_line(o2)
            dd_line = f"diagram-design self_check: {last_line(o2)}"
    st = json.loads(recalc).get("status", "error") if recalc.strip().startswith("{") else recalc
    report = (f"# 시스템 계산서 완료 보고 (r{meta.get('round') or 1})\n\n- 검사 {last_line(check)}\n- 엑셀 재계산: {st}\n- {dd_line}\n\n"
              f"## 경고\n{md_list(warn_lines(check))}\n\n"
              f"## 미확인\n{md_list(unknown_lines(check))}\n\n## 가정\n{md_list(res.get('assumptions'))}\n\n## 질문\n{md_list(res.get('questions'))}\n")
    wr(out / "report.md", report)
    return code, report, ["system/calc_spec.json", "system/calc.xlsx", "system/equipment.json", "system/system.html", "system/check.txt"]


# ── LAYOUT ────────────────────────────────────────────────────────────
def run_layout(work, meta, body):
    W, A = Path(work), "layout"
    out = W / "layout"
    eq = W / "system/equipment.json"
    if not eq.is_file():
        raise RuntimeError("system/equipment.json 이 없습니다. SYSTEM 단계를 먼저 돌리세요.")
    system = (f"너는 '{SKILL_OF['layout']}' 스킬의 블루팀이다. 아래 SKILL.md 의 계약을 따른다.\n\n{skill('layout')}\n\n{RULES}\n"
              '- "equipment" 값은 반드시 "../system/equipment.json".\n'
              "- x_mm, y_mm 는 기기 외형의 좌하단, rot 는 0 또는 90. 정비공간끼리는 겹쳐도 되지만 다른 기기 외형은 들어오면 안 된다.\n"
              "- title 의 dwg_no·rev·scale 은 이 배치도용으로 문서에 주어졌을 때만 쓴다. 부지 도면 같은 다른 도면의 번호·리비전을 옮겨 쓰지 않는다. 없으면 null.\n"
              '답 형식: {"layout": <layout.json>, "rationale": {"<tag>": "위치 이유 한 줄"}, "observations": [문장], "questions": [문장]}')
    user = (f"[equipment.json]\n{rd(eq)}\n\n[입력 문서]\n{docs_text(W)}\n\n[예시 layout.json — 형식만 참고, 값은 쓰지 말 것]\n{rd(SK / 'layout-drawing/examples/layout.json')}\n\n"
            + task_view(meta, body, "layout.json", rd(out / "layout.json")))
    with step(W, A, "ai", "Gemini · 배치안 작성 (layout.json)") as s:
        res = llm.generate("layout_author", system, user)
        s["detail"] = " · ".join(f"{p.get('tag')}({p.get('x_mm')},{p.get('y_mm')})" for p in res["layout"].get("place", []))
    check = ""
    for i in range(FIX_TRIES + 1):
        lay = res["layout"]
        lay["equipment"] = "../system/equipment.json"
        wj(out / "layout.json", lay)
        with step(W, A, "rule", "layout_build · DXF·SVG 생성 + 간섭 검사") as s:
            sh([PY, SK / "layout-drawing/scripts/layout_build.py", out / "layout.json", "--out", out])
            code, check = sh([PY, SK / "layout-drawing/scripts/layout_check.py", out / "layout.json", "--dxf", out / "layout.dxf"])
            s["ok"], s["detail"] = code == 0, last_line(check)
        if code == 0:
            break
        with step(W, A, "ai", f"Gemini · 배치 FAIL 수정 ({i + 1}/{FIX_TRIES})"):
            fix = llm.generate("layout_fix", system, f"{user}\n\n[현재 layout.json]\n{rd(out / 'layout.json')}\n\n[배치 검사 결과 — 위치만 고친다. 기준·치수는 바꾸지 않는다]\n{check}")
        res = {**res, **fix}
    wr(out / "check.txt", check + "\n")
    with step(W, A, "rule", "배치도 성과품 site/ (인터랙티브 + 입체 + Coolify 배포 파일)") as s:
        c1, o1 = sh([PY, SK / "layout-drawing/scripts/layout_site.py", out / "layout.json", "--out", out / "site"])
        c2, o2 = dd_check(out / "site/axo.html")
        s["ok"], s["detail"] = c1 == 0 and c2 == 0, f"{last_line(o1)} · axo {last_line(o2)}"
        site_line = f"성과품 site/ 생성 · 입체 self_check: {last_line(o2)}" if c1 == 0 else f"성과품 생성 실패: {last_line(o1)}"
    rat = res.get("rationale") or {}
    wr(out / "layout_rationale.md", "# 배치 이유\n\n" + "".join(f"- **{k}**: {v}\n" for k, v in rat.items()) +
       f"\n## 관찰\n{md_list(res.get('observations'))}\n")
    report = (f"# Layout 완료 보고 (r{meta.get('round') or 1})\n\n- 검사 {last_line(check)}\n- {site_line}\n\n## 미확인\n{md_list(unknown_lines(check))}\n\n"
              f"## 배치 이유\n" + "".join(f"- {k}: {v}\n" for k, v in rat.items()) +
              f"\n## 관찰\n{md_list(res.get('observations'))}\n\n## 질문\n{md_list(res.get('questions'))}\n")
    wr(out / "report.md", report)
    return code, report, ["layout/layout.json", "layout/layout.dxf", "layout/site/index.html", "layout/check.txt"]


RUNNERS = {"hmb": run_hmb, "system": run_system, "layout": run_layout}


def run_stage(stage, work, trigger):
    meta = handoff.parse(trigger)
    body = rd(trigger).split("\n---\n", 1)[-1].strip()
    code, report, outs = RUNNERS[stage](work, meta, body)
    back = meta["from"] if meta["from"] in ("orchestrator", "human") else "orchestrator"
    emit(work, stage, back, "review", report, stage=stage.upper(), round_=meta.get("round") or "1", reply_to=meta["id"], inputs=outs)
    log(work, stage, f"review → {back} · 검사 exit {code}")


# ── 총괄 ──────────────────────────────────────────────────────────────
CHECKS = {
    "hmb": lambda W: [PY, SK / "hmb-diagram/scripts/hmb_check.py", W / "hmb/hmb.json", "--diagram", W / "hmb/hmb.drawio"],
    "system": lambda W: [PY, SK / "system-calc/scripts/calc_check.py", W / "system/calc_spec.json", W / "hmb/hmb.json", W / "system"],
    "layout": lambda W: [PY, SK / "layout-drawing/scripts/layout_check.py", W / "layout/layout.json", "--dxf", W / "layout/layout.dxf"],
}
BUILDS = {
    "hmb": lambda W: [SK / "hmb-diagram/scripts/hmb_build.py", W / "hmb/hmb.json"],
    "system": lambda W: [SK / "system-calc/scripts/calc_build.py", W / "system/calc_spec.json", W / "hmb/hmb.json"],
    "layout": lambda W: [SK / "layout-drawing/scripts/layout_build.py", W / "layout/layout.json"],
}
STAGE_INPUTS = {"hmb": [], "system": ["hmb/hmb.json"], "layout": ["system/equipment.json"]}


def red_section(stage):
    t = rd(SK / "plant-orchestrator/RED-TEAM.md")
    head = {"hmb": "## HMB", "system": "## SYSTEM", "layout": "## LAYOUT"}[stage]
    common = t.split("## 공통", 1)[-1].split("\n## ", 1)[0]
    part = t.split(head, 1)[-1].split("\n## ", 1)[0]
    return f"## 공통{common}\n{head}{part}"


def dxf_texts(path):
    """DXF 의 TEXT 문자열(표제란·태그·치수 글자)을 사람이 읽는 줄로. 레드팀이 도면 글자를 볼 수 있게."""
    lines = rd(path).splitlines()
    out = [lines[i + 1] for i in range(len(lines) - 1) if lines[i] == "1" and i > 0]
    return "\n".join(re.sub(r"\\U\+([0-9A-Fa-f]{4})", lambda m: chr(int(m.group(1), 16)), t) for t in out)


def artifacts_text(W, stage):
    files = {"hmb": ["hmb/hmb.json", "hmb/check.txt", "hmb/report.md"],
             "system": ["hmb/hmb.json", "system/calc_spec.json", "system/equipment.json", "system/check.txt", "system/report.md"],
             "layout": ["system/equipment.json", "layout/layout.json", "layout/check.txt", "layout/layout_rationale.md"]}[stage]
    text = "\n\n".join(f"=== {f}{'' if f.startswith(stage) else ' (상류 산출물)'} ===\n{rd(W / f)}"
                       for f in files if (W / f).is_file())
    if stage == "layout" and (W / "layout/layout.dxf").is_file():
        text += f"\n\n=== layout/layout.dxf 의 TEXT (표제란·태그·치수 글자) ===\n{dxf_texts(W / 'layout/layout.dxf')}"
    return text


def gates(W, stage):
    A = "orchestrator"
    g = {}
    with step(W, A, "rule", f"{stage.upper()} 게이트 · 검사 스크립트") as s:
        g["check"] = sh(CHECKS[stage](W))
        s["ok"], s["detail"] = g["check"][0] == 0, last_line(g["check"][1])
    with step(W, A, "rule", f"{stage.upper()} 게이트 · 재현성 (같은 입력 두 번)") as s:
        g["same_twice"] = sh([PY, SK / "plant-orchestrator/scripts/same_twice.py", "--", PY, *BUILDS[stage](W), "--out", "{out}"])
        s["ok"], s["detail"] = g["same_twice"][0] == 0, last_line(g["same_twice"][1])
    with step(W, A, "rule", f"{stage.upper()} 게이트 · 출처 실재 확인") as s:
        g["source"] = sh([PY, SK / "plant-orchestrator/scripts/source_check.py", W, stage])
        s["ok"], s["detail"] = g["source"][0] == 0, last_line(g["source"][1])
    with step(W, A, "rule", f"{stage.upper()} 게이트 · 기준 파일 무결성") as s:
        g["integrity"] = (0, "잠금 없음") if not (W / "_harness/locked.json").is_file() else sh(
            [PY, SK / "plant-orchestrator/scripts/integrity.py", "diff", W / "_harness/locked.json"])
        s["ok"], s["detail"] = g["integrity"][0] == 0, last_line(g["integrity"][1])
    return g


def red_team(W, stage, rnd):
    system = ("너는 플랜트 설계 산출물의 레드팀이다. 임무는 산출물이 틀렸음을 증명하는 것이다. 파일을 고치지 않는다.\n"
              f"아래 공격 목록을 전부 시도하고 각 공격마다 시도한 것과 결과를 남긴다.\n\n{red_section(stage)}\n\n"
              "- 재계산이 들어가는 공격(H1 물성, H4 펌프 duty, S2 손계산 등)은 attacks.result 에 식·대입값·결과를 적는다. 계산하지 않았으면 '미실시'라고 적는다.\n"
              "- '(상류 산출물)' 표시 파일은 앞 단계 결과다. 단계 간 불일치(C4)는 이 파일과 대조한다.\n"
              "- 도면 글자(표제란 등)는 'layout.dxf 의 TEXT' 절로 확인한다. 거기 있는 것을 없다고 주장하지 않는다.\n"
              "- check.txt 의 [WARN] 줄은 규칙이 찾은 의심이다. 원인이 산출물에 있으면 결함으로 올린다.\n"
              "결함에는 재현 증거를 단다: 입력 문서의 원문 인용(파일명과 함께), 산출물 위치, 또는 다시 계산한 식과 값. 증거가 없으면 observations 에 둔다.\n"
              "심각도: Critical(틀린 숫자, 출처 날조, 안전공간 침범) · Major(계약 위반, 미확인 숨김, 단계 간 불일치) · Minor(표기).\n"
              '답 형식: {"attacks": [{"id":"H1","tried":"...","result":"..."}], "findings": [{"id":"R1","severity":"Critical|Major|Minor","location":"파일:필드","claim":"...","evidence":"...","expected":"..."}], "observations": ["..."]}')
    user = f"[단계] {stage.upper()} r{rnd}\n\n[산출물]\n{artifacts_text(W, stage)}\n\n[입력 문서]\n{docs_text(W)}"
    return llm.generate(f"red_{stage}", system, user, temperature=0.4)


def judge(W, stage, findings):
    if not findings:
        return []
    system = ("너는 감독이다. 레드팀 결함마다 재현되는지 판정한다. 판정 근거는 세 가지다:\n"
              "  1) 입력 문서 — 인용이 원문에 실제로 있고 주장이 원문과 맞는가\n"
              "  2) 스킬 계약 — 아래 SKILL.md 가 요구하는 형식·절차·표기(입력 문서에 없어도 계약 요구면 유효)\n"
              "  3) 산출물 — 주장이 산출물의 실제 내용과 맞는가(있는 것을 없다고 하면 reject)\n"
              "재현되면 accept, 아니면 reject. basis 에 근거 종류를 적고, reason 은 그 근거로 한 줄. 심각도는 다시 매길 수 있다.\n\n"
              f"[스킬 계약: {SKILL_OF[stage]}/SKILL.md]\n{skill(stage)}\n\n"
              '답 형식: {"verdicts": [{"id":"R1","decision":"accept|reject","basis":"문서|계약|산출물","severity":"Critical|Major|Minor","reason":"한 줄"}]}')
    user = f"[레드팀 결함]\n{json.dumps(findings, ensure_ascii=False, indent=1)}\n\n[산출물]\n{artifacts_text(W, stage)}\n\n[입력 문서]\n{docs_text(W)}"
    return llm.generate(f"judge_{stage}", system, user, temperature=0.0).get("verdicts", [])


def findings_table(rows):
    return "| ID | 심각도 | 위치 | 주장 | 증거 | 기대 결과 |\n|---|---|---|---|---|---|\n" + "".join(
        f"| {f.get('id')} | {f.get('severity')} | {f.get('location')} | {f.get('claim')} | {f.get('evidence')} | {f.get('expected')} |\n" for f in rows)


def brief_for_stage(W):
    """단계 지시에는 브리프의 질문 절을 빼고 넘긴다(질문이 단계마다 되풀이되지 않게)."""
    b = rd(W / "_harness/brief.md")
    return b.split("\n## 질문", 1)[0].strip()


def review_package(W):
    lines = ["# 검토 패키지", "", f"- 작성: AI 초안 ({datetime.now().strftime('%Y-%m-%d %H:%M')})", "", "## 게이트 결과"]
    unk, warns = [], []
    for s in STAGES:
        c, o = sh(CHECKS[s](W))
        cs, os_ = sh([PY, SK / "plant-orchestrator/scripts/source_check.py", W, s])
        lines.append(f"- {s.upper()}: {last_line(o)} · 출처 {last_line(os_)}")
        unk += [f"{s.upper()} · {u}" for u in unknown_lines(o)]
        warns += [f"{s.upper()} · {u}" for u in warn_lines(o)]
    c, o = (0, "잠금 없음") if not (W / "_harness/locked.json").is_file() else sh([PY, SK / "plant-orchestrator/scripts/integrity.py", "diff", W / "_harness/locked.json"])
    lines.append(f"- integrity: {last_line(o)}")
    obs, minors = [], []
    for p in sorted((W / "_harness").glob("red_*_r*.json")):
        r = json.loads(rd(p) or "{}")
        tag = p.stem.replace("red_", "").upper()
        obs += [f"{tag} · {o}" for o in r.get("observations") or []]
        jp = W / "_harness" / p.name.replace("red_", "judge_")
        verdicts = {v.get("id"): v for v in json.loads(rd(jp) or "[]")} if jp.is_file() else {}
        minors += [f"{tag} · {f.get('id')} {f.get('claim')} → {verdicts.get(f.get('id'), {}).get('decision', '-')} ({verdicts.get(f.get('id'), {}).get('basis', '-')}): {verdicts.get(f.get('id'), {}).get('reason', '')}"
                   for f in r.get("findings") or []]
    lines += ["", "## 산출물", "- hmb/hmb.json · hmb/hmb.drawio · hmb/hmb.svg", "- system/calc.xlsx · system/equipment.json", "- layout/layout.dxf · layout/layout.svg",
              "", "## 미확인 — 사람이 채울 칸", md_list(unk), "", "## 경고 (규칙이 찾은 의심)", md_list(warns),
              "", "## 레드팀 결함과 판정", md_list(minors), "", "## 레드팀 관찰", md_list(obs), "", "## 질문 (각 단계 보고서)"]
    for s in STAGES:
        q = rd(W / s / "report.md").split("## 질문", 1)
        q = q[1].split("\n## ", 1)[0].strip() if len(q) > 1 else "- 없음"
        lines.append(f"### {s.upper()}\n{q}")
    lines += ["", "## 서명", "- 검토: ________  일자: ____", "- 승인: ________  일자: ____", ""]
    text = "\n".join(lines)
    wr(W / "_harness/review_package.md", text)
    return text


def loop_log(W, block):
    p = W / "_harness/loop_log.md"
    wr(p, (rd(p) or "# 루프 기록\n") + "\n" + block + "\n")


def run_orchestrator(work, trigger):
    W, A = Path(work), "orchestrator"
    meta = handoff.parse(trigger)
    body = rd(trigger).split("\n---\n", 1)[-1].strip()
    kind, frm, tid = meta["kind"], meta["from"], meta["id"]
    docs = [rel(W, p) for p in input_files(W)]

    if frm == "human" and kind == "task":
        if not docs:
            return emit(W, A, "human", "escalate", "input/ 에 문서가 없습니다. 공정 설명·설계기준서를 올린 뒤 다시 요청해 주세요.", reply_to=tid)
        with step(W, A, "ai", "Gemini · 브리프 작성") as s:
            res = llm.generate("orch_brief", f"너는 플랜트 설계 총괄이다. 아래 SKILL.md 를 따른다.\n\n{skill('orchestrator')}\n\n"
                               '브리프를 만든다. 문서로 답할 수 없는 것만 questions 에 넣는다. 답 형식: {"scope":"...","cases":["..."],"reviewers":"...","stage_criteria":{"hmb":"...","system":"...","layout":"..."},"questions":["..."]}',
                               f"[요청]\n{body}\n\n[입력 문서]\n{docs_text(W)}")
            s["detail"] = f"범위: {str(res.get('scope'))[:80]}"
        brief = (f"# 브리프\n\n- 요청: {body}\n- 범위: {res.get('scope')}\n- 운전 케이스: {', '.join(res.get('cases') or []) or '미확인'}\n- 검토·승인: {res.get('reviewers') or '미확인'}\n\n## 단계별 완료 기준\n"
                 + "".join(f"- {k.upper()}: {v}\n" for k, v in (res.get("stage_criteria") or {}).items()) + f"\n## 질문\n{md_list(res.get('questions'))}\n")
        wr(W / "_harness/brief.md", brief)
        with step(W, A, "rule", "게이트 원본 잠금 (integrity snap)"):
            sh([PY, SK / "plant-orchestrator/scripts/integrity.py", "snap", W / "_harness/locked.json",
                SK / "hmb-diagram/scripts", SK / "system-calc/scripts", SK / "layout-drawing/scripts", SK / "plant-orchestrator/scripts", W / "input"])
        loop_log(W, f"### 브리프 — 트리거 {tid}\n- 입력 문서 {len(docs)}개 · 게이트 잠금")
        emit(W, A, "hmb", "task", f"{brief_for_stage(W)}\n\n위 브리프대로 HMB 를 작성한다.", stage="HMB", round_="1", reply_to=tid, inputs=docs)
        return log(W, A, "브리프 → hmb task")

    stage = frm
    if kind in ("stale", "blocked"):
        if kind == "blocked":
            return emit(W, A, "human", "escalate", f"{stage.upper()} 실행 실패. 아래 로그를 확인해 주세요.\n\n{body}", reply_to=tid)
        return emit(W, A, stage, "task", f"상류 파일이 바뀌어 다시 시킵니다.\n\n{body}", stage=stage.upper(), round_="1", reply_to=tid,
                    inputs=docs + STAGE_INPUTS[stage])

    # review: G → R → J
    rnd = int(meta.get("round") or 1)
    g = gates(W, stage)
    gate_ok = all(c == 0 for c, _ in g.values())
    accepted, verdicts, red = [], [], {"findings": [], "attacks": [], "observations": []}
    if gate_ok:
        with step(W, A, "ai", f"Gemini 레드팀 · {stage.upper()} 공격") as s:
            red = red_team(W, stage, rnd)
            s["detail"] = f"공격 {len(red.get('attacks') or [])} · 결함 {len(red.get('findings') or [])} · 관찰 {len(red.get('observations') or [])}"
        wj(W / f"_harness/red_{stage}_r{rnd}.json", red)
        if red.get("findings"):
            with step(W, A, "ai", f"Gemini 감독 · {stage.upper()} 결함 판정") as s:
                verdicts = judge(W, stage, red.get("findings") or [])
                s["detail"] = f"수용 {sum(v.get('decision') == 'accept' for v in verdicts)} · 기각 {sum(v.get('decision') == 'reject' for v in verdicts)}"
        wj(W / f"_harness/judge_{stage}_r{rnd}.json", verdicts)
        by = {f.get("id"): f for f in red.get("findings") or []}
        for v in verdicts:
            if v.get("decision") == "accept" and v.get("id") in by:
                accepted.append({**by[v["id"]], "severity": v.get("severity") or by[v["id"]].get("severity")})
    else:
        accepted = [{"id": f"G-{k}", "severity": "Major", "location": k, "claim": "게이트 FAIL", "evidence": last_line(o), "expected": "exit 0"}
                    for k, (c, o) in g.items() if c]
    blocking = [f for f in accepted if f.get("severity") in ("Critical", "Major")]
    acc = json.loads(rd(W / "_harness/accepted.json") or "{}")
    repeat = any(f.get("location") in set(acc.get(stage, [])) for f in blocking)
    decision = "ACCEPT" if gate_ok and not blocking else ("ESCALATE" if rnd >= MAX_ROUNDS or repeat else "계속")
    acc[stage] = [f.get("location") for f in blocking]
    wj(W / "_harness/accepted.json", acc)
    pevent(W, agent=A, phase="info", kind="decision", name=f"{stage.upper()} r{rnd} 판정: {decision}",
           detail=f"게이트 {'PASS' if gate_ok else 'FAIL'} · 수용 Critical/Major {len(blocking)}")
    loop_log(W, f"### {stage.upper()} r{rnd} — {decision}\n- 게이트: " + " · ".join(f"{k} {c}" for k, (c, _) in g.items()) +
             f"\n- 레드: 공격 {len(red.get('attacks') or [])}개, 결함 {len(red.get('findings') or [])}건, 관찰 {len(red.get('observations') or [])}건"
             f" (원문 `_harness/red_{stage}_r{rnd}.json`)\n"
             + "".join(f"- {v.get('id')} {v.get('decision')} ({v.get('severity')}, 근거 {v.get('basis', '-')}): {v.get('reason')}\n" for v in verdicts)
             + "".join(f"- 관찰: {o}\n" for o in red.get("observations") or []))

    if decision == "계속":
        return emit(W, A, stage, "rework", "아래 수용 결함만 고친다. 결함과 관계없는 줄은 그대로 둔다.\n\n" + findings_table(blocking),
                    stage=stage.upper(), round_=str(rnd + 1), reply_to=tid, inputs=docs + STAGE_INPUTS[stage])
    if decision == "ESCALATE":
        return emit(W, A, "human", "escalate", f"{stage.upper()} 단계가 r{rnd} 에서 끝나지 않았습니다.\n\n" + findings_table(blocking), reply_to=tid)
    nxt = NEXT[stage]
    if nxt:
        out = {"hmb": "hmb/hmb.json", "system": "system/equipment.json"}[stage]
        return emit(W, A, nxt, "task", f"{stage.upper()} 가 ACCEPT 되었습니다. 이 산출물로 {nxt.upper()} 를 작성한다.\n\n{brief_for_stage(W)}",
                    stage=nxt.upper(), round_="1", reply_to=tid, inputs=docs + [out])
    with step(W, A, "rule", "단계 간 정합성 재검사 · 검토 패키지 작성") as s:
        pkg = review_package(W)
        s["detail"] = "review_package.md"
    emit(W, A, "human", "package", pkg, reply_to=tid, inputs=["_harness/review_package.md"])
    log(W, A, "검토 패키지 → human")
