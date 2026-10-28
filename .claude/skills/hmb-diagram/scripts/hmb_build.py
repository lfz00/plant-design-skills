"""hmb.json -> hmb.drawio + hmb.svg  (규칙 단계: 같은 입력이면 같은 바이트)

usage: python hmb_build.py <hmb.json> --out <dir>
"""
import argparse, hashlib, json, sys
from html import escape
from pathlib import Path

FIELDS = [("m", "kg/s", 3), ("T", "°C", 1), ("P", "bar(a)", 3), ("h", "kJ/kg", 1), ("rho", "kg/m³", 1)]
STYLE = {
    "boundary": "rounded=1;dashed=1;whiteSpace=wrap;html=1;fillColor=#f5f5f5;",
    "pump": "ellipse;whiteSpace=wrap;html=1;fillColor=#dae8fc;",
    "tank": "shape=cylinder3;whiteSpace=wrap;html=1;boundedLbl=1;size=8;fillColor=#dae8fc;",
}
DEFAULT_STYLE = "rounded=0;whiteSpace=wrap;html=1;fillColor=#dae8fc;"
W, H = 120, 76  # 세 줄 라벨(태그·이름·Q)이 원통 윗면에 가리지 않는 높이


def fmt(v, nd):
    return "미확인" if v is None else f"{v:.{nd}f}"


def auto_positions(nodes, streams):
    """x,y 가 없는 노드만 단순 깊이 배치 (입력 스트림 없는 노드 = 깊이 0)."""
    preds = {n["id"]: [s["from"] for s in streams if s["to"] == n["id"]] for n in nodes}
    depth = {}

    def d(nid, seen=()):
        if nid in depth:
            return depth[nid]
        if nid in seen:
            return 0
        ps = preds.get(nid, [])
        depth[nid] = 0 if not ps else 1 + max(d(p, seen + (nid,)) for p in ps)
        return depth[nid]

    rows = {}
    for n in nodes:
        if n.get("x") is None or n.get("y") is None:
            k = d(n["id"])
            r = rows.get(k, 0)
            rows[k] = r + 1
            n["x"], n["y"] = 40 + k * 200, 80 + r * 120
    return nodes


def route(nodes, streams):
    """스트림마다 경로 하나. drawio 와 svg 가 같은 경로를 쓴다.
    좌우로 떨어진 노드: 오른쪽 변 → 왼쪽 변, 중간 x 에서 한 번 꺾임. 같은 변에 붙는 스트림은 높이를 나눈다.
    위아래로 놓인 노드(x 차이 < W): 윗변·아랫변 가운데를 세로로 잇는다."""
    pos = {n["id"]: n for n in nodes}
    horiz = [s for s in streams if abs(pos[s["from"]]["x"] - pos[s["to"]]["x"]) >= W]

    def frac(nid, s, key):
        same = [t["id"] for t in horiz if t[key] == nid]
        return (same.index(s["id"]) + 1) / (len(same) + 1) if s["id"] in same else 0.5

    out = {}
    for s in streams:
        a, b = pos[s["from"]], pos[s["to"]]
        if s in horiz:
            ey, ny = frac(a["id"], s, "from"), frac(b["id"], s, "to")
            x1, y1, x2, y2 = a["x"] + W, a["y"] + H * ey, b["x"], b["y"] + H * ny
            xm = (x1 + x2) / 2
            out[s["id"]] = {"exit": (1, ey), "entry": (0, ny), "path": [(x1, y1), (xm, y1), (xm, y2), (x2, y2)],
                            "label": (xm + 4, (y1 + y2) / 2 - 4)}
        else:
            x = (max(a["x"], b["x"]) + min(a["x"], b["x"]) + W) / 2
            up = b["y"] < a["y"]
            y1, y2 = (a["y"], b["y"] + H) if up else (a["y"] + H, b["y"])
            out[s["id"]] = {"exit": (0.5, 0 if up else 1), "entry": (0.5, 1 if up else 0), "path": [(x, y1), (x, y2)],
                            "label": (x + 4, (y1 + y2) / 2)}
    return out


def stream_table_rows(streams):
    head = ["Stream", "From→To"] + [f"{k} [{u}]" for k, u, _ in FIELDS] + ["출처"]
    rows = [head]
    for s in streams:
        rows.append([s["id"], f'{s["from"]}→{s["to"]}'] + [fmt(s.get(k), nd) for k, _, nd in FIELDS]
                    + [s.get("source") or "미확인"])
    return rows


def build_drawio(hmb, sha, nodes, streams, table_y):
    cells = ['<mxCell id="0"/>', '<mxCell id="1" parent="0"/>']
    for n in nodes:
        label = escape(f'{n["id"]}<br>{n.get("label", n["type"])}')
        duty = n.get("duty_kW")
        if n["type"] != "boundary":
            label += escape(f"<br>Q={fmt(duty, 1)} kW")
        cells.append(f'<mxCell id="n-{escape(n["id"])}" value="{label}" style="{STYLE.get(n["type"], DEFAULT_STYLE)}" '
                     f'vertex="1" parent="1"><mxGeometry x="{n["x"]}" y="{n["y"]}" width="{W}" height="{H}" as="geometry"/></mxCell>')
    routes = route(nodes, streams)
    for s in streams:  # draw.io 자동 경로 대신 SVG 와 같은 경로를 꺾임점으로 고정한다
        r = routes[s["id"]]
        (ex, ey), (nx, ny) = r["exit"], r["entry"]
        pts = "".join(f'<mxPoint x="{x:g}" y="{y:g}"/>' for x, y in r["path"][1:-1])
        cells.append(f'<mxCell id="s-{escape(s["id"])}" value="{escape(s["id"])}" '
                     'style="edgeStyle=orthogonalEdgeStyle;endArrow=block;html=1;labelBackgroundColor=#ffffff;'
                     f'exitX={ex:g};exitY={ey:g};exitDx=0;exitDy=0;entryX={nx:g};entryY={ny:g};entryDx=0;entryDy=0;" '
                     f'edge="1" parent="1" source="n-{escape(s["from"])}" target="n-{escape(s["to"])}">'
                     f'<mxGeometry relative="1" as="geometry">{f"<Array as={chr(34)}points{chr(34)}>{pts}</Array>" if pts else ""}</mxGeometry></mxCell>')
    rows = stream_table_rows(streams)
    html = "<table border='1' cellpadding='3' style='border-collapse:collapse;font-size:11px'>" + "".join(
        "<tr>" + "".join(f"<td>{escape(c)}</td>" for c in r) + "</tr>" for r in rows) + "</table>"
    cells.append(f'<mxCell id="stream-table" value="{escape(html)}" style="text;html=1;align=left;verticalAlign=top;" '
                 f'vertex="1" parent="1"><mxGeometry x="40" y="{table_y}" width="900" height="{24 * len(rows)}" as="geometry"/></mxCell>')
    sign = escape(f'{hmb.get("project", "")} / {hmb.get("case", "")}<br>작성: AI 초안 (검토 전)<br>검토: ________<br>승인: ________')
    cells.append(f'<mxCell id="sign" value="{sign}" style="rounded=0;whiteSpace=wrap;html=1;align=left;" vertex="1" parent="1">'
                 f'<mxGeometry x="960" y="{table_y}" width="240" height="90" as="geometry"/></mxCell>')
    return (f'<mxfile host="hmb_build.py" hmb_sha256="{sha}"><diagram id="hmb" name="HMB"><mxGraphModel grid="1" gridSize="10" '
            'page="1" pageWidth="1654" pageHeight="1169"><root>' + "".join(cells) + "</root></mxGraphModel></diagram></mxfile>\n")


def build_svg(hmb, sha, nodes, streams, table_y):
    pos = {n["id"]: n for n in nodes}
    rows = stream_table_rows(streams)
    width = max(1240, max(n["x"] for n in nodes) + W + 40)
    height = table_y + 22 * len(rows) + 120
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" font-family="sans-serif" font-size="12" data-hmb-sha256="{sha}">',
         '<defs><marker id="a" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z"/></marker></defs>',
         f'<rect width="{width}" height="{height}" fill="#fff"/>']
    routes = route(nodes, streams)
    for s in streams:
        r = routes[s["id"]]
        pts = " ".join(f"{x:g},{y:g}" for x, y in r["path"])
        o.append(f'<polyline points="{pts}" fill="none" stroke="#333" marker-end="url(#a)"/>')
        o.append(f'<text x="{r["label"][0]:g}" y="{r["label"][1]:g}" fill="#b00">{escape(s["id"])}</text>')
    for n in nodes:
        dash = ' stroke-dasharray="4 3"' if n["type"] == "boundary" else ""
        o.append(f'<rect x="{n["x"]}" y="{n["y"]}" width="{W}" height="{H}" fill="#eef4fb" stroke="#333"{dash}/>')
        o.append(f'<text x="{n["x"] + W / 2}" y="{n["y"] + 22}" text-anchor="middle" font-weight="bold">{escape(n["id"])}</text>')
        sub = n.get("label", n["type"]) if n["type"] == "boundary" else f'Q={fmt(n.get("duty_kW"), 1)} kW'
        o.append(f'<text x="{n["x"] + W / 2}" y="{n["y"] + 42}" text-anchor="middle">{escape(sub)}</text>')
    colw = [60, 120, 80, 70, 80, 80, 80, 260]
    for r, row in enumerate(rows):
        x = 40
        for c, cell in enumerate(row):
            o.append(f'<rect x="{x}" y="{table_y + 22 * r}" width="{colw[c]}" height="22" fill="{"#eee" if r == 0 else "#fff"}" stroke="#999"/>')
            o.append(f'<text x="{x + 4}" y="{table_y + 22 * r + 15}">{escape(cell)}</text>')
            x += colw[c]
    sy = table_y + 22 * len(rows) + 20
    for i, line in enumerate([f'{hmb.get("project", "")} / {hmb.get("case", "")}', "작성: AI 초안 (검토 전)", "검토: ________", "승인: ________"]):
        o.append(f'<text x="40" y="{sy + 18 * i}">{escape(line)}</text>')
    o.append("</svg>\n")
    return "\n".join(o)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("hmb")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    raw = Path(a.hmb).read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    hmb = json.loads(raw)
    streams = hmb["streams"]
    nodes = auto_positions([dict(n) for n in hmb["nodes"]], streams)
    table_y = max(n["y"] for n in nodes) + H + 60
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "hmb.drawio").write_text(build_drawio(hmb, sha, nodes, streams, table_y), encoding="utf-8", newline="\n")
    (out / "hmb.svg").write_text(build_svg(hmb, sha, nodes, streams, table_y), encoding="utf-8", newline="\n")
    print(f"OK  {out / 'hmb.drawio'}\nOK  {out / 'hmb.svg'}\nsource sha256 {sha}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
