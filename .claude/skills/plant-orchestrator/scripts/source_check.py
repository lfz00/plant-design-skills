"""출처 실재 게이트 (레드팀 C1 을 규칙으로 승격). 산출물의 source 가 가리키는 문서·절이 input/ 에 실제로 있는지 본다.

usage: python source_check.py <work> <hmb|system|layout>
- source 안의 '<파일>.md §x.y' 마다: 파일이 input/ 에 있고, 그 파일 본문에 '§x.y' 가 있어야 한다.
- 파일 참조가 하나도 없는 source 는 FAIL (근거 위치 없음). 규칙 단계가 붙인 ' | h·rho: CoolProp ...' 부분은 보지 않는다.
- 값이 null(미확인)이고 source 도 없는 항목은 보지 않는다.
exit 0 = PASS, 1 = FAIL
"""
import json, re, sys
from pathlib import Path

REF = re.compile(r"(?:input/)?([\w\-가-힣]+\.(?:md|txt|csv|json))\s*(§[\d.]+(?:\s*,\s*§[\d.]+)*)?")


def collect(W, stage):
    out = []
    if stage == "hmb":
        h = json.loads((W / "hmb/hmb.json").read_text(encoding="utf-8"))
        out.append(("criteria", (h.get("criteria") or {}).get("source"), True))
        for s in h["streams"]:
            has = any(s.get(k) is not None for k in ("m", "T", "P"))
            out.append((f"{s['id']}", s.get("source"), has))
    elif stage == "system":
        c = json.loads((W / "system/calc_spec.json").read_text(encoding="utf-8"))
        for it in c["items"]:
            for k, p in (it.get("params") or {}).items():
                out.append((f"{it['tag']}.{k}", p.get("source"), p.get("value") is not None))
            fp = it.get("footprint")
            if fp:
                out.append((f"{it['tag']}.footprint", fp.get("source"), True))
    else:
        l = json.loads((W / "layout/layout.json").read_text(encoding="utf-8"))
        out.append(("site", (l.get("site") or {}).get("source"), True))
        out.append(("rules", (l.get("rules") or {}).get("source"), True))
    return out


def main():
    W, stage = Path(sys.argv[1]), sys.argv[2]
    docs = {p.name: p.read_text(encoding="utf-8") for p in (W / "input").glob("*") if p.is_file()}
    ok, err = [], []
    for who, src, has_value in collect(W, stage):
        if not has_value and not src:
            continue
        s = (src or "").split(" | h·rho:")[0]
        refs = REF.findall(s)
        if not refs:
            err.append(f"{who}: 근거 위치 없음 ('{s}') → '<파일>.md §절' 형식으로 기재")
            continue
        bad = []
        for f, secs in refs:
            if f not in docs:
                bad.append(f"{f} 가 input/ 에 없음")
                continue
            for sec in re.findall(r"§[\d.]+", secs or ""):
                if sec.rstrip(".") not in docs[f]:
                    bad.append(f"{f} 에 {sec} 없음")
        (err if bad else ok).append(f"{who}: {s}" + (f" → {'; '.join(bad)}" if bad else ""))
    print("# 출처 실재 검사")
    for x in err:
        print(f"[FAIL] {x}")
    for x in ok:
        print(f"[OK] {x}")
    print(f"\n결과: {'FAIL' if err else 'PASS'}  (FAIL {len(err)}, OK {len(ok)})")
    sys.exit(1 if err else 0)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
