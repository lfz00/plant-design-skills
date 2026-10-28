"""hmb.json -> hmb.html (diagram-design 기본 스킨: 공정 흐름도 + 에너지 Sankey + 스트림 표). 규칙 단계: 숫자는 hmb.json 에서만.

usage: python hmb_html.py <hmb.json> --out <dir>
- 그림 1 (data flow 유형): 노드·스트림. 강조(accent)는 2개 이하: 가장 큰 열교환 노드 1개 + 그 노드로 들어가는 가장 큰 경계 열원 스트림 1개.
- 그림 2 (Sankey 유형): 경계 입구(m·h) + 외부 동력 → 계통 → 경계 출구(m·h), kW. 4px 미만 띠는 '기타'로 합친다(type-sankey.md).
같은 입력이면 같은 바이트. 검사: python ../../diagram-design/scripts/self_check.py <dir>/hmb.html
"""
import argparse, hashlib, json, sys
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dd  # noqa: E402

KIND_TAG = {"boundary": "BOUNDARY", "tank": "TANK", "pump": "PUMP", "hx": "HX", "mixer": "MIX", "splitter": "SPLIT"}


def mh(s):
    return None if s.get("m") is None or s.get("h") is None else s["m"] * s["h"]


def fmt_q(v):
    return "미확인" if v is None else f"{v:,.1f} kW"


def focal_node(hmb):
    """가장 큰 열이 오가는 비경계 노드: 노드를 지나는 m·h 변화량 합이 가장 큰 hx. 없으면 None."""
    best, val = None, -1.0
    for n in hmb["nodes"]:
        if n.get("type") != "hx":
            continue
        ins = [mh(s) for s in hmb["streams"] if s["to"] == n["id"]]
        if None in ins:
            continue
        v = sum(ins)
        if v > val:
            best, val = n["id"], v
    return best


def sankey(hmb, slug):
    nodes = {n["id"]: n for n in hmb["nodes"]}
    ins = [(nodes[s["from"]].get("label", s["from"]), s["id"], mh(s)) for s in hmb["streams"] if nodes[s["from"]].get("type") == "boundary"]
    outs = [(nodes[s["to"]].get("label", s["to"]), s["id"], mh(s)) for s in hmb["streams"] if nodes[s["to"]].get("type") == "boundary"]
    work = sum(n.get("duty_kW") or 0 for n in hmb["nodes"] if n.get("type") != "boundary" and (n.get("duty_kW") or 0) > 0)
    if work:
        ins.append(("외부 동력", "WORK", work))
    if any(v is None for _, _, v in ins + outs) or not ins or not outs:
        return None, "경계 스트림의 m·h 가 미확인이라 에너지 Sankey 를 그리지 않았습니다."
    tin, tout = sum(v for _, _, v in ins), sum(v for _, _, v in outs)
    H = 288.0
    k = H / tin

    def fold(items):
        big = [i for i in items if i[2] * k >= 4]
        small = [i for i in items if i[2] * k < 4]
        if small:
            big.append((f"기타 · {', '.join(i[0] for i in small)}", "+".join(i[1] for i in small), sum(i[2] for i in small)))
        big.sort(key=lambda i: -i[2])
        return big

    def heights(items, total_px):
        """4px 단위 최대 잉여법. 모든 띠는 최소 4px(1칸), 합은 total_px 그대로 — 오차는 한 칸(4px) 이내."""
        units = int(total_px / 4)
        raw = [i[2] / sum(j[2] for j in items) * units for i in items]
        base = [max(1, int(r)) for r in raw]
        while sum(base) > units:  # 최소 1칸을 보장하느라 넘친 만큼 가장 큰 띠에서 뺀다
            base[base.index(max(base))] -= 1
        for idx in sorted(range(len(raw)), key=lambda i: -(raw[i] - base[i]))[: units - sum(base)]:
            base[idx] += 1
        return [b * 4 for b in base]

    L, R = fold(ins), fold(outs)
    hl, hr = heights(L, H), heights(R, H)
    acc = max(range(len(L)), key=lambda i: L[i][2])  # 가장 큰 열원 = 강조 띠 1개
    X1, X2, X3, GAP, TOP = 220, 472, 724, 24, 72
    w, total_h = 960, TOP + H + GAP * (max(len(L), len(R)) - 1) + 120
    body = [dd.svg_open(slug, w, int(total_h), "급수가열 계통 에너지 흐름", f"경계 입구 에너지 {tin:,.1f} kW 가 계통을 지나 경계 출구 {tout:,.1f} kW 로 나가는 흐름을 띠 두께로 보여 줍니다.")]
    body += [dd.t(X1 + 6, 48, "INLET  m·h", 8, "mono", "muted", spacing="0.18em"), dd.t(X2 + 6, 48, "SYSTEM", 8, "mono", "muted", spacing="0.18em"),
             dd.t(X3 + 6, 48, "OUTLET  m·h", 8, "mono", "muted", spacing="0.18em")]
    left_pos, y = [], TOP
    for (name, sid, v), h in zip(L, hl):
        left_pos.append((y, h))
        y += h + GAP
    right_pos, y = [], TOP
    for (name, sid, v), h in zip(R, hr):
        right_pos.append((y, h))
        y += h + GAP
    mid_top = TOP + max(0, (max(left_pos[-1][0] + left_pos[-1][1], right_pos[-1][0] + right_pos[-1][1]) - TOP - H) / 2)
    mid_top = dd.g4(mid_top)
    ribbons, acc_rib = [], []

    def ribbon(xa, ya, xb, yb, h, accent):
        mid = (xa + xb) / 2
        d = (f"M {xa},{ya} C {mid},{ya} {mid},{yb} {xb},{yb} L {xb},{yb + h} C {mid},{yb + h} {mid},{ya + h} {xa},{ya + h} Z")
        col, op = ("accent", 0.28) if accent else ("muted", 0.18)
        return f'<path d="{d}" fill="{dd.c(col)}" fill-opacity="{op}"/>'

    off = mid_top
    for i, ((name, sid, v), (y0, h)) in enumerate(zip(L, left_pos)):
        (acc_rib if i == acc else ribbons).append(ribbon(X1 + 12, y0, X2, off, h, i == acc))
        off += h
    off = mid_top
    for (name, sid, v), (y0, h) in zip(R, right_pos):
        ribbons.append(ribbon(X2 + 12, off, X3, y0, h, False))
        off += h
    body += ribbons + acc_rib
    for (name, sid, v), (y0, h) in zip(L, left_pos):
        body.append(f'<rect x="{X1}" y="{y0}" width="12" height="{h}" fill="{dd.c("ink")}"/>')
        body.append(dd.t(X1 - 8, y0 + h / 2 + 2, name, 12, "name", "ink", "end", 600))
        body.append(dd.t(X1 - 8, y0 + h / 2 + 15, f"{v:,.1f} kW", 9, "mono", "muted", "end"))
    body.append(f'<rect x="{X2}" y="{mid_top}" width="12" height="{int(H)}" fill="{dd.c("ink")}"/>')
    body.append(dd.t(X2 + 6, mid_top - 22, hmb.get("project", "계통"), 12, "name", "ink", "middle", 600))
    body.append(dd.t(X2 + 6, mid_top - 9, f"{tin:,.1f} kW", 9, "mono", "muted"))
    for (name, sid, v), (y0, h) in zip(R, right_pos):
        body.append(f'<rect x="{X3}" y="{y0}" width="12" height="{h}" fill="{dd.c("ink")}"/>')
        body.append(dd.t(X3 + 20, y0 + h / 2 + 2, name, 12, "name", "ink", "start", 600))
        body.append(dd.t(X3 + 20, y0 + h / 2 + 15, f"{v:,.1f} kW", 9, "mono", "muted", "start"))
    bottom = max(left_pos[-1][0] + left_pos[-1][1], right_pos[-1][0] + right_pos[-1][1], mid_top + H)
    gap = tin - tout
    aside = f"불일치 {gap:+,.1f} kW ({gap / tin * 100:+.3f}%) — 막대에 나타나지 않는 크기"
    body.append(dd.legend([("ribbon", "에너지 흐름 m·h (kW)"), ("ribbon-accent", "가장 큰 열원")], dd.g4(bottom + 44), w, aside))
    body.append("</svg>")
    svg = "\n".join(body).replace(f'viewBox="0 0 {w} {int(total_h)}"', f'viewBox="0 0 {w} {dd.g4(bottom + 80)}"')
    return svg, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("hmb")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    raw = Path(a.hmb).read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    hmb = json.loads(raw)
    nodes, streams = hmb["nodes"], hmb["streams"]
    byid = {n["id"]: n for n in nodes}
    focal = focal_node(hmb)
    heat_in = [s for s in streams if s["to"] == focal and byid[s["from"]].get("type") == "boundary" and mh(s) is not None]
    accent = {max(heat_in, key=mh)["id"]} if heat_in else set()

    def node_fn(n):
        typ = n.get("type", "")
        if typ == "boundary":
            return "external", KIND_TAG["boundary"], n.get("label", n["id"]), (n["id"],)
        kind = "focal" if n["id"] == focal else ("store" if typ == "tank" else "backend")
        duty = n.get("duty_kW")
        return kind, KIND_TAG.get(typ, typ.upper()[:8] or "UNIT"), n.get("label", n["id"]), (f'{n["id"]} · Q {dd.num(duty)} kW',)

    def label_fn(s):
        return f'{s["id"]} {s["m"]:.3g} KG/S' if s.get("m") is not None else f'{s["id"]} M ?'

    slug = "hmb-flow"
    flow = dd.flow_svg(slug, f'{hmb.get("project", "")} 열평형도', f'{len(nodes)}개 노드와 {len(streams)}개 스트림의 질량·에너지 흐름을 보여 주는 열평형도입니다.',
                       nodes, streams, 64, node_fn, label_fn, accent,
                       [("node:backend", "공정 기기"), ("node:store", "저장"), ("node:external", "계통 경계"), ("node:focal", "주 열교환"), ("arrow", "스트림"), ("arrow-accent", "주 열원")],
                       aside=f'{hmb.get("case", "")}')
    sk, why = sankey(hmb, "hmb-sankey")
    tin = sum(mh(s) or 0 for s in streams if byid[s["from"]].get("type") == "boundary") + sum(
        n.get("duty_kW") or 0 for n in nodes if n.get("type") != "boundary" and (n.get("duty_kW") or 0) > 0)
    tout = sum(mh(s) or 0 for s in streams if byid[s["to"]].get("type") == "boundary")
    unk = sum(1 for s in streams for k in ("m", "T", "P", "h", "rho") if s.get(k) is None)
    cards = (f'<section class="cards" style="grid-template-columns: 1.1fr 1fr 0.9fr">'
             f'<div class="card"><span class="k"><span class="dot"></span>경계 입구 에너지</span><span class="v">{tin:,.1f}<small>kW</small></span><p>경계에서 들어오는 m·h 합 + 외부 동력(펌프 등 duty &gt; 0)</p></div>'
             f'<div class="card"><span class="k"><span class="dot"></span>경계 출구 에너지</span><span class="v">{tout:,.1f}<small>kW</small></span><p>경계로 나가는 m·h 합</p></div>'
             f'<div class="card"><span class="k"><span class="dot a"></span>불일치 · 미확인</span><span class="v">{tin - tout:+,.1f}<small>kW</small></span><p>{(tin - tout) / tin * 100 if tin else 0:+.3f}% · 미확인 값 {unk}개</p></div></section>')
    rows = "".join(
        f'<tr><td class="m">{escape(s["id"])}</td><td>{escape(byid[s["from"]].get("label", s["from"]))} → {escape(byid[s["to"]].get("label", s["to"]))}</td>'
        + "".join(f'<td class="n{" u" if s.get(k) is None else ""}">{dd.num(s.get(k), nd)}</td>' for k, nd in (("m", 3), ("T", 2), ("P", 3), ("h", 2), ("rho", 2)))
        + f'<td class="m">{escape(s.get("source") or "미확인")}</td></tr>' for s in streams)
    table = (f'<section><h2>스트림 표</h2><div class="tbl"><table><thead><tr><th>Stream</th><th>From → To</th><th>m kg/s</th><th>T °C</th><th>P bar(a)</th>'
             f'<th>h kJ/kg</th><th>ρ kg/m³</th><th>출처</th></tr></thead><tbody>{rows}</tbody></table></div></section>')
    body = (f'    <p class="lede">{escape(hmb.get("case", ""))} · 질량·에너지 수지 허용오차 {hmb.get("criteria", {}).get("mass_tol_pct", 0.1)}% / '
            f'{hmb.get("criteria", {}).get("energy_tol_pct", 0.5)}% ({escape(hmb.get("criteria", {}).get("source") or "출처 미확인")}). 숫자는 hmb.json 에서만 옵니다.</p>\n'
            f'    <section class="diagram-container">\n{flow}\n    </section>\n    {cards}\n'
            f'    <section><h2>에너지 흐름</h2><div class="diagram-container">\n{sk or ""}\n</div>{f"<p class=lede>{escape(why)}</p>" if why else ""}</section>\n'
            f'    {table}\n'
            f'    <footer><span>hmb.json sha256 {sha[:12]} · diagram-design default skin</span><span class="sign">작성: AI 초안(검토 전) · 검토: ________ · 승인: ________</span></footer>')
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "hmb.html").write_text(dd.page(f'{hmb.get("project", "")} 열평형도', "Heat & Mass Balance · Data flow + Sankey", body), encoding="utf-8", newline="\n")
    print(f"OK  {out / 'hmb.html'}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
