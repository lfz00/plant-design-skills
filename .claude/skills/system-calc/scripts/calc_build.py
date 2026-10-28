"""calc_spec.json + hmb.json -> calc.xlsx (수식) + equipment.json (같은 식을 Python으로 계산)

usage: python calc_build.py <calc_spec.json> <hmb.json> --out <dir>
엑셀 수식과 Python 식은 서로 독립 구현이다. calc_check.py 가 재계산된 엑셀 값과 대조한다.
"""
import argparse, hashlib, io, json, math, re, sys, zipfile
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

G = 9.80665
BLUE, BOLD, HEAD = Font(color="0000FF"), Font(bold=True), PatternFill("solid", fgColor="DDDDDD")
SCOL = {"m": "B", "T": "C", "P": "D", "h": "E", "rho": "F"}

# 타입별 행: (key, 항목, 단위, 엑셀 수식 템플릿, Python 식)
# 템플릿의 {x} 는 입력(스트림 필드 'in.m' 형태, 파라미터 이름) 또는 앞 행 key 의 셀 주소로 치환된다.
ROWS = {
    "vessel": [
        ("Q_m3h", "체적유량", "m³/h", "={s.m}/{s.rho}*3600", lambda v: v["s.m"] / v["s.rho"] * 3600),
        ("V_m3", "필요 유효용량", "m³", "={Q_m3h}/60*{residence_min}", lambda v: v["Q_m3h"] / 60 * v["residence_min"]),
    ],
    "pump": [
        ("Q_m3h", "체적유량", "m³/h", "={in.m}/{in.rho}*3600", lambda v: v["in.m"] / v["in.rho"] * 3600),
        ("dP_bar", "차압", "bar", "={out.P}-{in.P}", lambda v: v["out.P"] - v["in.P"]),
        ("head_m", "양정", "m", f"={{dP_bar}}*100000/({{in.rho}}*{G})", lambda v: v["dP_bar"] * 1e5 / (v["in.rho"] * G)),
        ("hyd_kW", "수동력", "kW", "={in.m}/{in.rho}*{dP_bar}*100000/1000", lambda v: v["in.m"] / v["in.rho"] * v["dP_bar"] * 100),
        ("shaft_kW", "축동력", "kW", "={hyd_kW}/{eff}", lambda v: v["hyd_kW"] / v["eff"]),
    ],
    "hx": [
        ("Q_hot_kW", "고온측 열량", "kW", "={hot_in.m}*({hot_in.h}-{hot_out.h})", lambda v: v["hot_in.m"] * (v["hot_in.h"] - v["hot_out.h"])),
        ("Q_cold_kW", "저온측 열량", "kW", "={cold_in.m}*({cold_out.h}-{cold_in.h})", lambda v: v["cold_in.m"] * (v["cold_out.h"] - v["cold_in.h"])),
        ("imbal_pct", "열량 불일치", "%", "=ABS({Q_hot_kW}-{Q_cold_kW})/MAX({Q_hot_kW},{Q_cold_kW})*100",
         lambda v: abs(v["Q_hot_kW"] - v["Q_cold_kW"]) / max(v["Q_hot_kW"], v["Q_cold_kW"]) * 100),
        ("dT1", "ΔT1 (고온입-저온출)", "°C", "={hot_in.T}-{cold_out.T}", lambda v: v["hot_in.T"] - v["cold_out.T"]),
        ("dT2", "ΔT2 (고온출-저온입)", "°C", "={hot_out.T}-{cold_in.T}", lambda v: v["hot_out.T"] - v["cold_in.T"]),
        ("LMTD", "대수평균온도차(향류)", "°C", "=IF(ABS({dT1}-{dT2})<0.000001,{dT1},({dT1}-{dT2})/LN({dT1}/{dT2}))",
         lambda v: v["dT1"] if abs(v["dT1"] - v["dT2"]) < 1e-6 else (v["dT1"] - v["dT2"]) / math.log(v["dT1"] / v["dT2"])),
        ("area_m2", "소요 전열면적", "m²", "={Q_cold_kW}*1000/({U_W_m2K}*{LMTD})", lambda v: v["Q_cold_kW"] * 1000 / (v["U_W_m2K"] * v["LMTD"])),
    ],
    "line": [
        ("Q_m3s", "체적유량", "m³/s", "={s.m}/{s.rho}", lambda v: v["s.m"] / v["s.rho"]),
        ("A_m2", "단면적", "m²", "=PI()*({ID_mm}/1000)^2/4", lambda v: math.pi * (v["ID_mm"] / 1000) ** 2 / 4),
        ("v_m_s", "유속", "m/s", "={Q_m3s}/{A_m2}", lambda v: v["Q_m3s"] / v["A_m2"]),
        ("judge", "판정 (유속 ≤ 허용)", "-", '=IF({v_m_s}<={vmax_m_s},"OK","NG")', lambda v: "OK" if v["v_m_s"] <= v["vmax_m_s"] else "NG"),
    ],
}
STREAM_ROLES = {"vessel": ["s"], "pump": ["in", "out"], "hx": ["hot_in", "hot_out", "cold_in", "cold_out"], "line": ["s"]}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("hmb")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    spec = json.loads(Path(a.spec).read_text(encoding="utf-8"))
    hmb = json.loads(Path(a.hmb).read_text(encoding="utf-8"))
    streams = {s["id"]: s for s in hmb["streams"]}

    wb = Workbook()
    ws_s = wb.active
    ws_s.title = "STREAMS"
    ws_p, ws_c = wb.create_sheet("PARAMS"), wb.create_sheet("CALC")
    ws_s.append([f'HMB 입력 (원본: hmb.json, sha256 {sha(a.hmb)[:12]}) - 파란 글씨 = 입력값, 수정 금지'])
    ws_s.append([])
    ws_s.append(["Stream", "m [kg/s]", "T [°C]", "P [bar(a)]", "h [kJ/kg]", "rho [kg/m³]", "출처"])
    srow = {}
    for s in hmb["streams"]:
        ws_s.append([s["id"]] + [("미확인" if s.get(k) is None else s[k]) for k in SCOL] + [s.get("source") or "미확인"])
        srow[s["id"]] = ws_s.max_row
        for c in "BCDEF":
            ws_s[f"{c}{ws_s.max_row}"].font = BLUE

    ws_p.append(["설계 파라미터 - 출처 없는 값은 '미확인'"])
    ws_p.append([])
    ws_p.append(["Tag", "Param", "Value", "Unit/비고", "출처"])
    ws_c.append([f'{spec.get("project", hmb.get("project", ""))} - 계산서 (AI 초안, 검토 전)'])
    ws_c.append([])
    ws_c.append(["Tag", "항목", "값", "단위", "식"])
    for ws in (ws_s, ws_p, ws_c):
        ws["A1"].font = BOLD
        for cell in ws[3]:
            cell.font, cell.fill = BOLD, HEAD

    equipment = []
    for it in spec["items"]:
        tag, typ = it["tag"], it["type"]
        refs, vals, unknown = {}, {}, []
        for role in STREAM_ROLES[typ]:
            sid = it[role]
            s = streams.get(sid)
            if s is None:
                raise SystemExit(f"{tag}: 스트림 {sid} 가 hmb.json 에 없음")
            for k, col in SCOL.items():
                refs[f"{role}.{k}"] = f"STREAMS!${col}${srow[sid]}"
                vals[f"{role}.{k}"] = s.get(k)
        for pname, p in (it.get("params") or {}).items():
            src = p.get("source") or "미확인"
            ws_p.append([tag, pname, "미확인" if p.get("value") is None else p["value"], p.get("unit", ""), src])
            ws_p[f"C{ws_p.max_row}"].font = BLUE
            refs[pname] = f"PARAMS!$C${ws_p.max_row}"
            vals[pname] = p.get("value")
        results = {}
        for key, label, unit, tpl, fn in ROWS[typ]:
            ws_c.append([tag, label, fill(tpl, refs, tag), unit, tpl[1:]])
            row = ws_c.max_row  # 빈 행 append([]) 는 max_row 에 안 잡히므로 append 뒤에 읽는다
            refs[key] = f"CALC!$C${row}"
            try:
                vals[key] = fn(vals)
            except TypeError:  # None(미확인) 입력이 섞임
                vals[key] = None
                unknown.append(f"{key}: 입력 미확인 → 결과 미확인")
            except (ZeroDivisionError, ValueError) as e:
                vals[key] = None
                unknown.append(f"{key}: 계산 불가 ({e})")
            results[key] = {"value": float(f"{vals[key]:.8g}") if isinstance(vals[key], float) else vals[key], "unit": unit, "cell": f"CALC!C{row}"}
        ws_c.append([])
        equipment.append({"tag": tag, "type": typ, "label": it.get("label", ""), "results": results,
                          "footprint": it.get("footprint"), "clearance_mm": it.get("clearance_mm"), "pull_space_mm": it.get("pull_space_mm"),
                          "layout": typ != "line", "unknowns": unknown})

    ws_c.append(["작성", "AI 초안"])
    ws_c.append(["검토", "", "", "서명/일자"])
    ws_c.append(["승인", "", "", "서명/일자"])
    for ws, widths in ((ws_s, [10, 12, 10, 12, 12, 12, 40]), (ws_p, [10, 16, 12, 16, 40]), (ws_c, [10, 24, 16, 10, 60])):
        for i, w in enumerate(widths):
            ws.column_dimensions["ABCDEFG"[i]].width = w

    for ws in wb.worksheets:  # xlsx 레이어 관례: Arial, 색·굵기는 유지
        for row in ws.iter_rows():
            for c in row:
                c.font = Font(name="Arial", bold=c.font.b, color=c.font.color)

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    save_stable(wb, out / "calc.xlsx")
    meta = {"calc_spec_sha256": sha(a.spec), "hmb_sha256": sha(a.hmb), "items": equipment}
    (out / "equipment.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"OK  {out / 'calc.xlsx'}\nOK  {out / 'equipment.json'}")


def save_stable(wb, path):
    """같은 입력이면 같은 바이트: zip 시각과 문서 생성/수정 시각을 고정한다."""
    buf = io.BytesIO()
    wb.save(buf)
    with zipfile.ZipFile(buf) as src, zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as dst:
        for name in src.namelist():
            data = src.read(name)
            if name == "docProps/core.xml":
                data = re.sub(rb"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", b"2000-01-01T00:00:00Z", data)
            dst.writestr(zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0)), data, zipfile.ZIP_DEFLATED)


def fill(tpl, refs, tag):
    def sub(m):
        if m.group(1) not in refs:
            raise SystemExit(f"{tag}: 수식 참조 {m.group(1)} 없음 (calc_spec params 누락?)")
        return refs[m.group(1)]
    return re.sub(r"\{([\w.]+)\}", sub, tpl)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
