"""프로젝트 점검: manifest.json 의 스킬·에이전트·라이브러리·앱이 제자리에 있는지, 예시로 게이트 체인이 도는지.

usage: python tools/doctor.py            # 설치 상태
       python tools/doctor.py --gates    # + 예시 입력으로 HMB → 계산서 → 배치도 게이트 체인과 재현성
종료 코드: 0 = 필수 항목 모두 OK (선택 항목이 없으면 WARN 으로만 보고)
"""
import argparse, filecmp, importlib, json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SK = ROOT / ".claude" / "skills"
PY = sys.executable
rows, fails = [], 0


def add(group, name, ok, detail, need="required"):
    global fails
    state = "OK" if ok else ("FAIL" if need == "required" else "WARN")
    fails += state == "FAIL"
    rows.append((group, name, state, detail))


def run(args, cwd=ROOT, timeout=300):
    r = subprocess.run(args, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    return r.returncode, (r.stdout + r.stderr).strip()


def last(text):
    lines = [l for l in text.splitlines() if l.strip()]
    return lines[-1] if lines else ""


def find_app(spec):
    for p in spec.get("paths", []):
        p = Path(os.path.expanduser(os.path.expandvars(p.replace("%LOCALAPPDATA%", os.environ.get("LOCALAPPDATA", "%LOCALAPPDATA%")))))
        if p.is_file():
            return str(p)
    for w in spec.get("which", []):
        if shutil.which(w):
            return shutil.which(w)
    return None


def check_install(m):
    lock = json.loads((ROOT / "skills-lock.json").read_text(encoding="utf-8")).get("skills", {}) if (ROOT / "skills-lock.json").is_file() else {}
    for name, s in m["skills"]["own"].items():
        d = SK / name
        md = (d / "SKILL.md").read_text(encoding="utf-8") if (d / "SKILL.md").is_file() else ""
        fm = re.search(r"^name:\s*(\S+)", md, re.M)
        missing = [x for x in s["scripts"] if not list(d.rglob(x))]
        ok = bool(md) and fm and fm.group(1) == name and not missing and (d / "기획서.md").is_file()
        add("스킬", name, ok, "SKILL.md·기획서·스크립트" + (f" 누락 {missing}" if missing else "") + (f" · 레이어 {s['layer']}" if s["layer"] else ""))
    for name, s in m["skills"]["base"].items():
        ok = (SK / name / "SKILL.md").is_file()
        src = lock.get(name, {}).get("source")
        add("기반 레이어", name, ok and src == s["source"], f"{s['source']}" + ("" if ok else f" 없음 → {s['install']}") + ("" if src == s["source"] else " · skills-lock.json 기록 불일치"))
    for name, src in m["agents"].items():
        dst = ROOT / ".claude" / "agents" / f"{name}.md"
        ok = dst.is_file() and filecmp.cmp(dst, ROOT / src, shallow=False)
        add("에이전트", name, ok, ".claude/agents 사본 = 원본" if ok else f"없거나 원본과 다름 → {src} 를 .claude/agents/ 로 복사")
    for name, p in m["python"].items():
        try:
            v = getattr(importlib.import_module(p["import"]), "__version__", "?")
            ok = [int(x) for x in re.findall(r"\d+", v)[:2]] >= [int(x) for x in p["min"].split(".")]
            add("파이썬", name, ok, f"{v} (≥{p['min']}) · {p['for']}", p["need"])
        except ImportError:
            add("파이썬", name, False, f"없음 → {p['install']}", p["need"])
    for name, a in m["apps"].items():
        path = find_app(a)
        ver = ""
        if path and a.get("version"):
            try:
                ver = last(run([path] + a["version"], timeout=60)[1])
            except (OSError, subprocess.TimeoutExpired):
                ver = "버전 확인 실패"
        add("앱", name, bool(path), (f"{ver} · " if ver else "") + (path or f"없음 → {a['install']}") + f" · {a['for']}", a["need"])
    rt = m.get("runtime", {})
    for f in rt.get("files", []):
        add("런타임", f, (ROOT / f).is_file(), "있음" if (ROOT / f).is_file() else "없음")
    env = ROOT / ".env"
    names = {}
    if env.is_file():  # 이름과 '값이 비었는지'만 본다. 값은 읽어 두지도 출력하지도 않는다
        for line in env.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                names[k.strip()] = bool(v.strip().strip('"').strip("'"))
    for k, need in rt.get("env", {}).items():
        if need == "required":
            add("런타임", f".env {k}", names.get(k, False), "설정됨" if names.get(k) else ("비어 있음" if k in names else "없음") + " → .env.example 참고")
        else:
            add("런타임", f".env {k}", True, "설정됨" if names.get(k) else "기본값 사용")
    page = ROOT / "platform/index.html"  # 화면 파일을 통째로 다시 쓰면 Vercel 연결(호스팅 판별)이 조용히 사라진다. vercel.json 과 한 쌍
    if page.is_file():
        src = page.read_text(encoding="utf-8")
        for mark, what in (("DATUM_HOSTED_PROBE", "화면 호스팅 판별"), ("DATUM_HOSTED_HOME", "호스팅 시작 화면(타이틀)")):
            ok = mark in src
            add("런타임", what, ok, f"있음({mark})" if ok else f"없음 → platform/index.html 에서 {mark} 부분을 되살린다. CLAUDE.md 프론트 호스팅 참고")
    return {n: find_app(a) for n, a in m["apps"].items()}


def check_gates(apps):
    w = Path(tempfile.mkdtemp(prefix="doctor_"))
    ex = {"hmb": SK / "hmb-diagram/examples/hmb.json", "spec": SK / "system-calc/examples/calc_spec.json", "lay": SK / "layout-drawing/examples/layout.json"}
    steps = [
        ("HMB build", [PY, SK / "hmb-diagram/scripts/hmb_build.py", ex["hmb"], "--out", w / "hmb"]),
        ("HMB check", [PY, SK / "hmb-diagram/scripts/hmb_check.py", ex["hmb"], "--diagram", w / "hmb/hmb.drawio"]),
        ("SYSTEM build", [PY, SK / "system-calc/scripts/calc_build.py", ex["spec"], ex["hmb"], "--out", w / "sys"]),
    ]
    if apps.get("LibreOffice"):
        steps.append(("SYSTEM recalc", [PY, SK / "system-calc/scripts/recalc_lo.py", w / "sys/calc.xlsx"]))
    steps.append(("SYSTEM check", [PY, SK / "system-calc/scripts/calc_check.py", ex["spec"], ex["hmb"], w / "sys"]))
    steps += [
        ("LAYOUT build", [PY, SK / "layout-drawing/scripts/layout_build.py", ex["lay"], "--out", w / "lay"]),
        ("LAYOUT check", [PY, SK / "layout-drawing/scripts/layout_check.py", ex["lay"], "--dxf", w / "lay/layout.dxf"]),
    ]
    if (SK / "drawio-skill/scripts/validate.py").is_file():
        steps.append(("drawio validate", [PY, SK / "drawio-skill/scripts/validate.py", w / "hmb/hmb.drawio", "--score"]))
    # diagram-design 성과품: HMB 흐름도+Sankey · 시스템 사이징 · 배치도 사이트(입체)
    steps += [
        ("HMB diagram (dd)", [PY, SK / "hmb-diagram/scripts/hmb_html.py", ex["hmb"], "--out", w / "hmb"]),
        ("SYSTEM diagram (dd)", [PY, SK / "system-calc/scripts/system_html.py", ex["spec"], ex["hmb"], w / "sys"]),
        ("LAYOUT site", [PY, SK / "layout-drawing/scripts/layout_site.py", ex["lay"], "--out", w / "site"]),
    ]
    sc = SK / "diagram-design/scripts/self_check.py"
    if sc.is_file():
        steps += [(f"self_check {n}", [PY, sc, f]) for n, f in (("hmb.html", w / "hmb/hmb.html"), ("system.html", w / "sys/system.html"), ("axo.html", w / "site/axo.html"))]
    for build in ([SK / "hmb-diagram/scripts/hmb_build.py", ex["hmb"]], [SK / "system-calc/scripts/calc_build.py", ex["spec"], ex["hmb"]],
                  [SK / "layout-drawing/scripts/layout_build.py", ex["lay"]], [SK / "hmb-diagram/scripts/hmb_html.py", ex["hmb"]],
                  [SK / "layout-drawing/scripts/layout_site.py", ex["lay"]]):
        steps.append((f"재현성 {Path(build[0]).stem}", [PY, SK / "plant-orchestrator/scripts/same_twice.py", "--", PY, *build, "--out", "{out}"]))
    for name, args in steps:
        code, out = run([str(a) for a in args])
        if name == "SYSTEM recalc":
            st = (re.search(r'"status":\s*"(\w+)"', out) or [None, "error"])[1]
            add("게이트", name, st == "success", f"status {st}", "optional")
        else:
            add("게이트", name, code == 0, last(out)[:110])
    # 예시 equipment.json 이 계산서 산출과 같은지 (layout 예시가 낡지 않았는지)
    try:
        a = json.loads((SK / "layout-drawing/examples/equipment.json").read_text(encoding="utf-8"))["items"]
        b = json.loads((w / "sys/equipment.json").read_text(encoding="utf-8"))["items"]
        add("게이트", "예시 equipment.json 최신", a == b, "layout 예시 = calc_build 산출" if a == b else "다름 → sys/equipment.json 을 layout-drawing/examples/ 로 복사")
    except (OSError, KeyError, ValueError) as e:
        add("게이트", "예시 equipment.json 최신", False, str(e))
    shutil.rmtree(w, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gates", action="store_true")
    a = ap.parse_args()
    m = json.loads((ROOT / "tools/manifest.json").read_text(encoding="utf-8"))
    apps = check_install(m)
    if a.gates:
        check_gates(apps)
    w = max(len(r[1]) for r in rows) + 2
    group = None
    for g, n, s, d in rows:
        if g != group:
            print(f"\n[{g}]")
            group = g
        print(f"  {s:<4} {n:<{w}} {d}")
    warn = sum(r[2] == "WARN" for r in rows)
    print(f"\n결과: {'FAIL' if fails else 'PASS'}  (OK {sum(r[2] == 'OK' for r in rows)}, WARN {warn}, FAIL {fails})")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
