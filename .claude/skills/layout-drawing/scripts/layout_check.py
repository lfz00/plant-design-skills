"""배치 규칙 검사. exit 0 = PASS, 1 = FAIL.

usage: python layout_check.py <layout.json> [--dxf <layout.dxf>]
검사: 배치 누락·중복 / 부지 경계 / 기기 간 겹침 / 정비공간·인출공간 침범 / 규칙 출처 / DXF 가 현재 입력으로 생성됐는지
"""
import argparse, hashlib, re, sys
from collections import Counter
from pathlib import Path
from layout_geom import load, boxes, overlap, inside


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("layout")
    ap.add_argument("--dxf")
    a = ap.parse_args()
    lay, eq, eq_path = load(a.layout)
    placed, unk = boxes(lay, eq)
    err, warn, ok = [], [], []
    site, rules = lay["site"], lay.get("rules") or {}

    if not site.get("source"):
        err.append("site 치수 출처 없음 → 부지 도면/설계기준서 근거 기재")
    if not rules.get("source"):
        warn.append("rules.source 없음 → 정비공간 기준 근거 확인 필요")
    for tag, n in Counter(p["tag"] for p in lay["place"]).items():
        if n > 1:
            err.append(f"{tag}: {n}번 배치됨")
    for i in eq["items"]:
        if i.get("layout") and i["tag"] not in {p["tag"] for p in lay["place"]}:
            err.append(f'{i["tag"]}: 배치 누락')
        fp = i.get("footprint") or {}
        if i.get("layout") and fp and not fp.get("source"):
            err.append(f'{i["tag"]}: footprint 출처 없음')

    for tag, b in placed.items():
        if b["clr"] is None:
            unk.append(f"{tag}: 정비공간 기준 미확인(clearance_mm, rules.default_clearance_mm 모두 없음)")
        for zone, name in ((b["fp"], "기기"), (b["clr"], "정비공간"), (b["pull"], "인출공간")):
            if zone and not inside(zone, site):
                err.append(f"{tag}: {name}이 부지 경계 밖 {tuple(round(v) for v in zone)}")
        for other, ob in placed.items():
            if other == tag:
                continue
            if tag < other and overlap(b["fp"], ob["fp"]):
                err.append(f"{tag} ↔ {other}: 기기 겹침")
            if b["clr"] and overlap(b["clr"], ob["fp"]):
                err.append(f'{tag}: 정비공간({b["clr_mm"]} mm)에 {other} 침범')
            if b["pull"] and overlap(b["pull"], ob["fp"]):
                err.append(f"{tag}: 인출공간에 {other} 침범")
        if not any(e.startswith(tag) or f" {tag}" in e for e in err):
            ok.append(f'{tag}: 위치 ({b["fp"][0]:g}, {b["fp"][1]:g}) 크기 {b["fp"][2] - b["fp"][0]:g}×{b["fp"][3] - b["fp"][1]:g} mm')

    if a.dxf:
        txt = Path(a.dxf).read_text(encoding="ascii")
        src = hashlib.sha256(Path(a.layout).read_bytes() + eq_path.read_bytes()).hexdigest()
        if f"SRC {src[:12]}" not in txt:
            err.append("DXF 가 현재 layout/equipment 로 생성되지 않음 → layout_build.py 재실행")
        for tag in placed:
            if not re.search(rf"\n1\n{re.escape(tag)}\n", txt):
                err.append(f"DXF 에 {tag} 태그 없음")

    print("# 배치 규칙 검사")
    for title, items in (("FAIL", err), ("WARN", warn), ("미확인", unk), ("OK", ok)):
        for i in items:
            print(f"[{title}] {i}")
    print(f"\n결과: {'FAIL' if err else 'PASS'}  (FAIL {len(err)}, WARN {len(warn)}, 미확인 {len(unk)})")
    sys.exit(1 if err else 0)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
