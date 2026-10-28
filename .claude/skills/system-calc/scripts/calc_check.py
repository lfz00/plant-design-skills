"""시스템 계산서 규칙 검사. exit 0 = PASS, 1 = FAIL.

usage: python calc_check.py <calc_spec.json> <hmb.json> <out_dir>
검사: 출처 없는 파라미터·풋프린트 / 산출물이 현재 입력으로 생성됐는지 / STREAMS 시트 = hmb.json /
      CALC 값 셀이 수식인지 / 설계 판정(NG·온도교차·열량 불일치) / 재계산된 엑셀 값 = Python 값
"""
import argparse, hashlib, json, sys
from pathlib import Path
from openpyxl import load_workbook

SCOL = {"m": "B", "T": "C", "P": "D", "h": "E", "rho": "F"}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("hmb")
    ap.add_argument("out")
    a = ap.parse_args()
    spec = json.loads(Path(a.spec).read_text(encoding="utf-8"))
    hmb = json.loads(Path(a.hmb).read_text(encoding="utf-8"))
    out = Path(a.out)
    eq = json.loads((out / "equipment.json").read_text(encoding="utf-8"))
    err, warn, unk, ok = [], [], [], []
    etol = (hmb.get("criteria") or {}).get("energy_tol_pct", 0.5)

    if eq["calc_spec_sha256"] != sha(a.spec) or eq["hmb_sha256"] != sha(a.hmb):
        err.append("산출물이 현재 calc_spec/hmb 로 생성되지 않음 → calc_build.py 재실행")

    for it in spec["items"]:
        for pname, p in (it.get("params") or {}).items():
            if p.get("value") is not None and not p.get("source"):
                err.append(f'{it["tag"]}.{pname}: 출처 없는 수치 → value 를 null(미확인)로 두거나 source 기재')
            if p.get("value") is None:
                unk.append(f'{it["tag"]}.{pname}')
        if it["type"] != "line":
            fp = it.get("footprint")
            if not fp:
                unk.append(f'{it["tag"]}: footprint 미확인 → 배치 불가')
            elif not fp.get("source"):
                err.append(f'{it["tag"]}: footprint 출처 없음')

    wb_f = load_workbook(out / "calc.xlsx")
    wb_v = load_workbook(out / "calc.xlsx", data_only=True)
    ws = wb_f["STREAMS"]
    rows = {ws[f"A{r}"].value: r for r in range(4, ws.max_row + 1)}
    for s in hmb["streams"]:
        r = rows.get(s["id"])
        if r is None:
            err.append(f'STREAMS 시트에 {s["id"]} 없음')
            continue
        for k, c in SCOL.items():
            want = "미확인" if s.get(k) is None else s[k]
            if ws[f"{c}{r}"].value != want:
                err.append(f'STREAMS!{c}{r} ({s["id"]}.{k}) = {ws[f"{c}{r}"].value} ≠ hmb.json {want}')

    recalculated = False
    for item in eq["items"]:
        res = item["results"]
        for key, r in res.items():
            sheet, cell = r["cell"].split("!")
            f = wb_f[sheet][cell].value
            if not (isinstance(f, str) and f.startswith("=")):
                err.append(f'{item["tag"]}.{key}: {r["cell"]} 가 수식이 아님 (하드코딩 값 {f!r})')
            xv = wb_v[sheet][cell].value
            if xv is not None:
                recalculated = True
                pv = r["value"]
                if pv is None and str(xv).startswith("#"):
                    pass  # 미확인 입력 → 엑셀도 오류값. 둘이 일치하므로 미확인으로만 보고된다
                elif isinstance(xv, (int, float)) and isinstance(pv, (int, float)):
                    if abs(xv - pv) > 1e-3 * max(abs(pv), 1e-9):
                        err.append(f'{item["tag"]}.{key}: 엑셀 {xv} ≠ Python {pv}')
                elif str(xv) != str(pv):
                    err.append(f'{item["tag"]}.{key}: 엑셀 {xv!r} ≠ Python {pv!r}')
        for u in item["unknowns"]:
            unk.append(f'{item["tag"]}: {u}')
        v = {k: r["value"] for k, r in res.items()}
        if v.get("judge") == "NG":
            err.append(f'{item["tag"]}: 유속 {v["v_m_s"]:.2f} m/s 허용치 초과 → 관경 재선정')
        if item["type"] == "hx" and None not in (v.get("dT1"), v.get("dT2")):
            if v["dT1"] <= 0 or v["dT2"] <= 0:
                err.append(f'{item["tag"]}: 온도 교차 (ΔT1 {v["dT1"]}, ΔT2 {v["dT2"]})')
            if (v.get("imbal_pct") or 0) > etol:
                err.append(f'{item["tag"]}: 고온/저온측 열량 불일치 {v["imbal_pct"]:.2f}% > {etol}% → HMB 재확인')
        if item["type"] == "pump" and v.get("shaft_kW") is not None:  # 단계 간 대조: 축동력 ↔ HMB 펌프 duty
            node = next((n for n in hmb["nodes"] if n["id"] == item["tag"]), None)
            duty = node.get("duty_kW") if node else None
            if duty is None:
                unk.append(f'{item["tag"]}: HMB 에 같은 태그의 duty_kW 없음 → 축동력 대조 불가')
            elif abs(v["shaft_kW"] - duty) / max(abs(v["shaft_kW"]), 1e-9) * 100 > etol:
                warn.append(f'{item["tag"]}: 축동력 {v["shaft_kW"]:.2f} kW ↔ HMB duty {duty} kW, 차이 '
                            f'{abs(v["shaft_kW"] - duty) / v["shaft_kW"] * 100:.2f}% > {etol}% → HMB 토출 상태(T·h) 확인')
        if not any(e.startswith(item["tag"]) for e in err):
            ok.append(f'{item["tag"]}: ' + ", ".join(f"{k}={r['value']}{'' if r['unit'] == '-' else ' ' + r['unit']}"
                                                     for k, r in res.items() if r["value"] is not None))
    if not recalculated:
        unk.append("엑셀 캐시값 없음(재계산 미실행) → xlsx 스킬의 recalc 로 재계산 후 재검사해야 엑셀=Python 대조가 확인됨")

    print("# 시스템 계산서 규칙 검사")
    for title, items in (("FAIL", err), ("WARN", warn), ("미확인", unk), ("OK", ok)):
        for i in items:
            print(f"[{title}] {i}")
    print(f"\n결과: {'FAIL' if err else 'PASS'}  (FAIL {len(err)}, WARN {len(warn)}, 미확인 {len(unk)})")
    sys.exit(1 if err else 0)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
