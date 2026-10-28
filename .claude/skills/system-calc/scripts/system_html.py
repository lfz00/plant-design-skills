"""equipment.json + calc_spec.json + hmb.json -> system.html (diagram-design 기본 스킨: 기기 사이징 다이어그램 + 결과 표).

usage: python system_html.py <calc_spec.json> <hmb.json> <system_dir>
- 공정 배치는 HMB 와 같은 자리(hmb.json 노드 x,y). 기기 노드에 계산 결과 2줄, 배관 유속 판정은 연결선 라벨.
- 강조(accent) 2개 이하: 유속 NG 배관이 있으면 그것(최대 2), 없으면 전열면적이 가장 큰 열교환기 1개.
- 결과 표의 '엑셀 셀' 은 calc.xlsx 의 수식 위치(추적용).
숫자는 equipment.json(= calc_build.py 의 Python 계산, calc_check 가 엑셀 값과 대조)에서만. 같은 입력이면 같은 바이트.
"""
import argparse, hashlib, json, sys
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "hmb-diagram" / "scripts"))
import dd  # noqa: E402  (diagram-design 스킨 공용 모듈)

TAG = {"boundary": "BOUNDARY", "tank": "VESSEL", "pump": "PUMP", "hx": "HX"}
LINE = {"vessel": [("V_m3", "V", "m³", 2), ("Q_m3h", "Q", "m³/h", 1)],
        "pump": [("head_m", "HEAD", "m", 1), ("shaft_kW", "SHAFT", "kW", 1)],
        "hx": [("area_m2", "AREA", "m²", 1), ("LMTD", "LMTD", "°C", 1)]}


def val(r, k):
    v = (r.get(k) or {}).get("value")
    return v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("hmb")
    ap.add_argument("out")
    a = ap.parse_args()
    out = Path(a.out)
    spec = json.loads(Path(a.spec).read_text(encoding="utf-8"))
    hmb = json.loads(Path(a.hmb).read_text(encoding="utf-8"))
    eq_raw = (out / "equipment.json").read_bytes()
    eq = json.loads(eq_raw)
    items = {i["tag"]: i for i in eq["items"]}
    lines = {it["s"]: items.get(it["tag"]) for it in spec["items"] if it["type"] == "line"}
    ng = [s for s, it in lines.items() if it and val(it["results"], "judge") == "NG"][:2]
    hxs = [i for i in eq["items"] if i["type"] == "hx" and val(i["results"], "area_m2") is not None]
    focal = None if ng else (max(hxs, key=lambda i: val(i["results"], "area_m2"))["tag"] if hxs else None)

    def node_fn(n):
        if n.get("type") == "boundary":
            return "external", "BOUNDARY", n.get("label", n["id"]), (n["id"],)
        it = items.get(n["id"])
        if not it:
            return "backend", TAG.get(n.get("type"), "UNIT"), n.get("label", n["id"]), (f'{n["id"]} · 계산 항목 없음',)
        subs = []
        for k, name, unit, nd in LINE.get(it["type"], []):
            v = val(it["results"], k)
            subs.append(f'{name} {dd.num(v, nd)} {unit}')
        kind = "focal" if n["id"] == focal else ("store" if it["type"] == "vessel" else "backend")
        return kind, TAG.get(n.get("type"), it["type"].upper()), it.get("label") or n.get("label", n["id"]), subs

    def label_fn(s):
        it = lines.get(s["id"])
        if it:
            v = val(it["results"], "v_m_s")
            return f'{s["id"]} {dd.num(v, 2)}M/S {val(it["results"], "judge") or "?"}'
        return s["id"]

    slug = "system-sizing"
    legend = [("node:backend", "기기"), ("node:store", "용기"), ("node:external", "계통 경계"),
              ("node:focal", "최대 전열면적") if focal else ("arrow-accent", "유속 NG 배관"), ("arrow", "스트림 · 배관 판정")]
    fig = dd.flow_svg(slug, f'{spec.get("project", hmb.get("project", ""))} 기기 사이징', "HMB 스트림으로 계산한 기기별 사이징 결과와 배관 유속 판정을 공정 배치 위에 보여 줍니다.",
                      hmb["nodes"], hmb["streams"], 76, node_fn, label_fn, set(ng), legend, aside="calc.xlsx 재계산 값 = Python 값")
    shaft = sum(val(i["results"], "shaft_kW") or 0 for i in eq["items"] if i["type"] == "pump")
    area = sum(val(i["results"], "area_m2") or 0 for i in eq["items"] if i["type"] == "hx")
    judged = [val(it["results"], "judge") for it in lines.values() if it]
    unk = sum(len(i.get("unknowns") or []) for i in eq["items"])
    cards = (f'<section class="cards" style="grid-template-columns: 1fr 1.1fr 0.9fr">'
             f'<div class="card"><span class="k"><span class="dot"></span>펌프 축동력 합계</span><span class="v">{shaft:,.2f}<small>kW</small></span><p>효율 반영. 펌프 {sum(1 for i in eq["items"] if i["type"] == "pump")}대</p></div>'
             f'<div class="card"><span class="k"><span class="dot{" a" if focal else ""}"></span>소요 전열면적 합계</span><span class="v">{area:,.2f}<small>m²</small></span><p>향류 LMTD · 설계기준서 U 값</p></div>'
             f'<div class="card"><span class="k"><span class="dot{" a" if ng else ""}"></span>배관 유속 판정 · 미확인</span><span class="v">{judged.count("OK")}/{len(judged)}<small>OK</small></span><p>NG {len(ng)} · 미확인 {unk}</p></div></section>')
    rows = []
    for it in eq["items"]:
        for k, r in it["results"].items():
            v = r.get("value")
            rows.append(f'<tr><td class="m">{escape(it["tag"])}</td><td>{escape(it.get("label") or it["type"])}</td><td class="m">{escape(k)}</td>'
                        f'<td class="n{" u" if v is None else ""}">{escape(dd.num(v, 4) if isinstance(v, (int, float)) or v is None else str(v))}</td>'
                        f'<td class="m">{escape(r.get("unit", ""))}</td><td class="m">{escape(r.get("cell", ""))}</td></tr>')
    params = "".join(f'<tr><td class="m">{escape(it["tag"])}</td><td class="m">{escape(k)}</td><td class="n{" u" if p.get("value") is None else ""}">{escape(dd.num(p.get("value"), 3) if p.get("value") is not None else "미확인")}</td>'
                     f'<td class="m">{escape(p.get("unit", ""))}</td><td class="m">{escape(p.get("source") or "미확인")}</td></tr>'
                     for it in spec["items"] for k, p in (it.get("params") or {}).items())
    body = (f'    <p class="lede">calc_spec 의 계산 항목을 calc_build.py 가 엑셀 수식과 Python 으로 따로 계산했고, calc_check.py 가 두 값을 대조했습니다. 아래 숫자는 그 결과(equipment.json)입니다.</p>\n'
            f'    <section class="diagram-container">\n{fig}\n    </section>\n    {cards}\n'
            f'    <section><h2>계산 결과</h2><div class="tbl"><table><thead><tr><th>Tag</th><th>기기</th><th>항목</th><th>값</th><th>단위</th><th>엑셀 셀</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div></section>\n'
            f'    <section><h2>설계 파라미터와 출처</h2><div class="tbl"><table><thead><tr><th>Tag</th><th>파라미터</th><th>값</th><th>단위</th><th>출처</th></tr></thead><tbody>{params}</tbody></table></div></section>\n'
            f'    <footer><span>equipment.json sha256 {hashlib.sha256(eq_raw).hexdigest()[:12]} · diagram-design default skin</span><span class="sign">작성: AI 초안(검토 전) · 검토: ________ · 승인: ________</span></footer>')
    (out / "system.html").write_text(dd.page(f'{spec.get("project", hmb.get("project", ""))} 시스템 설계', "System sizing · Architecture", body), encoding="utf-8", newline="\n")
    print(f"OK  {out / 'system.html'}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
