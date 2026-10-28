"""diagram-design 레이어(기본 스킨)의 토큰·기본 요소를 코드로 옮긴 것. hmb_html.py · system_html.py 가 같이 쓴다.

원본 규칙: .claude/skills/diagram-design/{SKILL.md, references/style-guide.md, references/primitives-core.md}
- 4px 격자, 노드 rx=6, 직교 꺾임 r=8, 라벨 마스크 + 선과 6~10px 간격, 같은 변의 접점 분산, 강조색은 1~2개.
- 한글 이름은 12px Geist→Noto Sans KR, 수치·태그·화살표 라벨은 라틴 Geist Mono.
같은 입력이면 같은 바이트(시각·난수 없음).
"""
import unicodedata
from html import escape

SKIN = {"paper": "#f5f5f5", "paper2": "#ececec", "ink": "#2d3142", "muted": "#4f5d75", "soft": "#5a6580",
        "rule": "rgba(45,49,66,0.12)", "rule_solid": "#bfc0c0", "accent": "#bf4520", "accent_tint": "rgba(191,69,32,0.08)",
        "link": "#2e5aa8", "white": "#ffffff"}
FONT_LINK = ('<link href="https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&family=Geist:wght@400;500;600'
             '&family=Geist+Mono:wght@400;500;600&family=Noto+Serif:ital@0;1&family=Noto+Sans+KR:wght@400;500;600'
             '&family=Noto+Serif+KR:wght@400&display=swap" rel="stylesheet">')
SANS = "'Geist', 'Noto Sans KR', 'Apple SD Gothic Neo', 'Malgun Gothic', system-ui, sans-serif"
MONO = "'Geist Mono', ui-monospace, monospace"
SERIF = "'Instrument Serif', 'Noto Serif', 'Noto Serif KR', serif"
NODE_TREATMENT = {  # style-guide.md § Node type → treatment
    "focal": ("accent_tint", "accent"), "backend": ("white", "ink"), "store": ("rgba(45,49,66,0.05)", "muted"),
    "external": ("rgba(45,49,66,0.03)", "rgba(45,49,66,0.30)"), "input": ("rgba(79,93,117,0.10)", "soft"),
}


def c(role):
    return SKIN.get(role, role)


def g4(v):
    return int(round(v / 4.0)) * 4


def text_w(s, size, mono=False):
    """style-guide.md 폭 계산: 전각 1em, 나머지 0.60em(sans)/0.62em(mono), 결합 문자 0."""
    em = 0.0
    for ch in str(s):
        if unicodedata.combining(ch):
            continue
        em += 1.0 if unicodedata.east_asian_width(ch) in ("W", "F") else (0.62 if mono else 0.60)
    return em * size


def has_wide(s):
    return any(unicodedata.east_asian_width(ch) in ("W", "F") for ch in str(s))


def num(v, nd=1):
    return "미확인" if v is None else f"{v:,.{nd}f}"


def page(title, eyebrow, body, lang="ko"):
    """diagram-design template.html 의 문서 틀(기본 스킨). body 는 이미 만든 HTML 조각."""
    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{escape(title)}</title>
  {FONT_LINK}
  <style>
    *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
    :root {{ --paper: {SKIN['paper']}; --paper2: {SKIN['paper2']}; --ink: {SKIN['ink']}; --muted: {SKIN['muted']}; --soft: {SKIN['soft']};
      --rule: {SKIN['rule']}; --accent: {SKIN['accent']}; --sans: {SANS}; --mono: {MONO}; --serif: {SERIF}; }}
    body {{ font-family: var(--sans); background: var(--paper); color: var(--ink); padding: 3rem 2rem; }}
    .frame {{ max-width: 1280px; margin: 0 auto; display: grid; gap: 1.75rem; }}
    .eyebrow {{ font-family: var(--mono); font-size: .66rem; font-weight: 500; letter-spacing: .18em; text-transform: uppercase; color: var(--muted); margin-bottom: .5rem; }}
    h1 {{ font-family: var(--serif); font-size: clamp(1.5rem, 2.4vw + .75rem, 2rem); font-weight: 400; letter-spacing: -.02em; line-height: 1.15; }}
    h2 {{ font-family: var(--serif); font-size: 1.35rem; font-weight: 400; letter-spacing: -.01em; margin-bottom: .75rem; }}
    .lede {{ color: var(--muted); font-size: .9rem; max-width: 70ch; margin-top: .5rem; line-height: 1.6; }}
    .diagram-container {{ width: 100%; overflow-x: auto; }}
    svg.dd {{ width: 100%; display: block; }}
    .cards {{ display: grid; gap: 12px; }}
    .card {{ background: #fff; border: 1px solid var(--rule); border-radius: 6px; padding: 14px 16px; display: grid; gap: 6px; min-width: 0; }}
    .card .k {{ font-family: var(--sans); font-size: .78rem; font-weight: 500; color: var(--muted); }}  /* 한글 라벨: mono 슬롯 대신 12px sans 500 (style-guide Korean labels) */
    .card .v {{ font-family: var(--mono); font-size: 1.35rem; font-variant-numeric: tabular-nums; }}
    .card .v small {{ font-size: .75rem; color: var(--muted); margin-left: 4px; }}
    .card p {{ color: var(--muted); font-size: .8rem; line-height: 1.5; }}
    .dot {{ display: inline-block; width: 7px; height: 7px; border-radius: 50%; background: var(--ink); margin-right: 6px; vertical-align: middle; }}
    .dot.a {{ background: var(--accent); }}
    .tbl {{ overflow-x: auto; border-top: 1px solid var(--ink); }}
    table {{ border-collapse: collapse; width: 100%; font-size: .8rem; }}
    th {{ font-family: var(--sans); font-size: .75rem; color: var(--muted); font-weight: 500; text-align: left; padding: 10px 10px 8px; border-bottom: 1px solid var(--rule); white-space: nowrap; }}
    td {{ padding: 8px 10px; border-bottom: 1px solid var(--rule); vertical-align: top; }}
    td.n {{ font-family: var(--mono); font-variant-numeric: tabular-nums; text-align: right; white-space: nowrap; }}
    td.m {{ font-family: var(--mono); font-size: .75rem; color: var(--muted); }}
    td.u {{ color: #8a5a00; }}
    footer {{ border-top: 1px solid var(--rule); padding-top: 12px; color: var(--muted); font-family: var(--mono); font-size: .66rem; letter-spacing: .06em; display: flex; justify-content: space-between; gap: 12px; flex-wrap: wrap; }}
    .sign {{ font-family: var(--sans); letter-spacing: 0; }}
    @media print {{ .diagram-container {{ overflow-x: visible; }} svg.dd {{ min-width: 0 !important; }} }}
  </style>
</head>
<body>
  <div class="frame">
    <header><p class="eyebrow">{escape(eyebrow)}</p><h1>{escape(title)}</h1></header>
{body}
  </div>
</body>
</html>
"""


def svg_open(slug, w, h, title, desc):
    return (f'<svg class="dd" viewBox="0 0 {w} {h}" style="min-width:{w}px" xmlns="http://www.w3.org/2000/svg" role="img" '
            f'aria-labelledby="{slug}-title {slug}-desc">\n<title id="{slug}-title">{escape(title)}</title>\n'
            f'<desc id="{slug}-desc">{escape(desc)}</desc>\n<defs>\n'
            f'<marker id="{slug}-arrow" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto"><polygon points="0 0, 8 3, 0 6" fill="{c("muted")}"/></marker>\n'
            f'<marker id="{slug}-arrow-accent" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto"><polygon points="0 0, 8 3, 0 6" fill="{c("accent")}"/></marker>\n'
            f'</defs>\n<rect width="100%" height="100%" fill="{c("paper")}"/>\n')


def t(x, y, s, size=12, role="name", fill="ink", anchor="middle", weight=None, spacing=None):
    """role: name(sans) · mono · serif. 한글이 섞인 mono 슬롯은 12px sans 500 으로 바꾼다(style-guide Korean labels)."""
    fam = {"name": SANS, "mono": MONO, "serif": SERIF}[role]
    if role == "mono" and has_wide(s):
        fam, size, weight, spacing = SANS, 12, 500, None
    w = f' font-weight="{weight}"' if weight else ""
    sp = f' letter-spacing="{spacing}"' if spacing else ""
    return (f'<text x="{x:g}" y="{y:g}" fill="{c(fill)}" font-size="{size}" font-family="{escape(fam)}"{w}{sp} '
            f'text-anchor="{anchor}">{escape(str(s))}</text>')


def node(x, y, w, h, kind, tag, name, subs=()):
    fill, stroke = NODE_TREATMENT[kind]
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{c("paper")}"/>',
           f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{c(fill)}" stroke="{c(stroke)}" stroke-width="{1.2 if kind == "focal" else 1}"/>']
    tw = g4(text_w(tag, 7, mono=True) + 10)
    out.append(f'<rect x="{x + 8}" y="{y + 6}" width="{tw}" height="12" rx="2" fill="none" stroke="{c(stroke)}" stroke-opacity="0.4" stroke-width="0.8"/>')
    out.append(t(x + 8 + tw / 2, y + 15, tag, 7, "mono", stroke if kind != "external" else "soft", spacing="0.08em"))
    cx = x + w / 2
    out.append(t(cx, y + 34, name, 12, "name", "ink", weight=600))
    for i, s in enumerate(subs):
        out.append(t(cx, y + 48 + 12 * i, s, 9, "mono", "muted"))
    return "\n".join(out)


def label(cx, cy, s, side="above"):
    """화살표 라벨: 불투명 마스크 + 선과 8px 간격. cx,cy 는 선 위의 기준점. side: above(수평선) · right/left(수직선)."""
    tw = g4(text_w(s, 8, mono=True) + 12)
    if side == "above":
        x, y = cx - tw / 2, cy - 8 - 12
    elif side == "right":
        x, y = cx + 8, cy - 6
    else:
        x, y = cx - 8 - tw, cy - 6
    return (f'<rect x="{x:g}" y="{y:g}" width="{tw}" height="12" rx="2" fill="{c("paper")}"/>\n'
            + t(x + tw / 2, y + 9, s, 8, "mono", "soft", spacing="0.06em"))


def legend(items, y, w, aside=None):
    """하단 가로 범례 띠. items: [(kind, 설명)] kind: node:<treatment> · arrow · arrow-accent · ribbon · ribbon-accent"""
    out = [f'<line x1="32" y1="{y - 8}" x2="{w - 32}" y2="{y - 8}" stroke="rgba(45,49,66,0.10)" stroke-width="0.8"/>',
           t(32, y + 10, "LEGEND", 8, "mono", "muted", anchor="start", spacing="0.14em")]
    x = 112
    for kind, text in items:
        if kind.startswith("node:"):
            f, s = NODE_TREATMENT[kind[5:]]
            out.append(f'<rect x="{x}" y="{y + 2}" width="16" height="10" rx="2" fill="{c(f)}" stroke="{c(s)}" stroke-width="1"/>')
        elif kind.startswith("arrow"):
            col = c("accent") if kind == "arrow-accent" else c("muted")
            out.append(f'<line x1="{x}" y1="{y + 7}" x2="{x + 16}" y2="{y + 7}" stroke="{col}" stroke-width="1.2"/>')
        else:
            col = c("accent") if kind == "ribbon-accent" else c("muted")
            op = 0.28 if kind == "ribbon-accent" else 0.18
            out.append(f'<rect x="{x}" y="{y + 3}" width="16" height="8" fill="{col}" fill-opacity="{op}"/>')
        out.append(t(x + 24, y + 11, text, 12 if has_wide(text) else 9, "name" if has_wide(text) else "mono", "muted", anchor="start", weight=500 if has_wide(text) else None))
        x += 24 + g4(text_w(text, 12 if has_wide(text) else 9, mono=not has_wide(text))) + 28
    if aside:
        out.append(f'<text x="{w - 32}" y="{y + 11}" fill="{c("muted")}" font-size="13" font-style="italic" font-family="{escape(SERIF)}" text-anchor="end">{escape(aside)}</text>')
    return "\n".join(out)


# ── 공정 흐름 그림 (HMB · 시스템 공용) ─────────────────────────────────────
W_NODE, X_SCALE, Y_SCALE, PAD = 152, 1.2, 1.2, 40


def flow_layout(nodes, h_node):
    xs = [n["x"] for n in nodes]
    ys = [n["y"] for n in nodes]
    box = {}
    for n in nodes:
        box[n["id"]] = {"x": PAD + g4((n["x"] - min(xs)) * X_SCALE), "y": 56 + g4((n["y"] - min(ys)) * Y_SCALE), "w": W_NODE, "h": h_node}
    return box


def _ports(edge_len, k, n):
    return g4(edge_len * k / (n + 1))


def flow_svg(slug, title, desc, nodes, streams, h_node, node_fn, label_fn, accent_streams=(), legend_items=(), aside=None):
    """nodes/streams 는 hmb.json 형식. node_fn(n) -> (kind, tag, name, subs). label_fn(s) -> 라벨 문자열."""
    box = flow_layout(nodes, h_node)
    # 연결선 분류: 같은 열(가로 차이 < 노드 폭)은 세로, 나머지는 가로·L자
    def blocked(x0, x1, y0, y1, skip):
        """축정렬 선분(또는 띠)이 끝점이 아닌 박스를 지나가는가 (primitives-core 규칙 5)."""
        lo_x, hi_x, lo_y, hi_y = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
        return any(bx["x"] < hi_x and lo_x < bx["x"] + bx["w"] and bx["y"] < hi_y + 1 and lo_y - 1 < bx["y"] + bx["h"]
                   for nid, bx in box.items() if nid not in skip)

    plan = []
    for s in streams:
        a, b = box[s["from"]], box[s["to"]]
        if abs(a["x"] - b["x"]) < W_NODE:
            plan.append((s, "v"))
        elif abs(a["y"] - b["y"]) > h_node:
            right = b["x"] > a["x"]
            xa, cy, cxb = a["x"] + (a["w"] if right else 0), a["y"] + a["h"] / 2, b["x"] + b["w"] / 2
            skip = {s["from"], s["to"]}
            if blocked(xa, cxb, cy, cy, skip) or blocked(cxb, cxb, cy, b["y"], skip):
                plan.append((s, "h"))  # L자가 다른 박스를 지나면 열 사이 빈 칸으로 두 번 꺾는다
            else:
                plan.append((s, "L"))
        else:
            plan.append((s, "h"))
    # 같은 변 접점 분산 (primitives-core 규칙 4)
    edge_users = {}
    for s, kind in plan:
        a, b = box[s["from"]], box[s["to"]]
        right = b["x"] > a["x"]
        if kind == "v":
            down = b["y"] > a["y"]
            edge_users.setdefault((s["from"], "b" if down else "t"), []).append(s["id"])
            edge_users.setdefault((s["to"], "t" if down else "b"), []).append(s["id"])
        else:
            edge_users.setdefault((s["from"], "r" if right else "l"), []).append(s["id"])
            edge_users.setdefault((s["to"], ("l" if right else "r") if kind == "h" else ("t" if b["y"] > a["y"] else "b")), []).append(s["id"])

    def port(nid, side, sid):
        users = edge_users[(nid, side)]
        bx = box[nid]
        k = users.index(sid) + 1
        if side in ("r", "l"):
            return (bx["x"] + (bx["w"] if side == "r" else 0), bx["y"] + _ports(bx["h"], k, len(users)))
        return (bx["x"] + _ports(bx["w"], k, len(users)), bx["y"] + (bx["h"] if side == "b" else 0))

    arrows, labels = [], []
    for s, kind in plan:
        a, b = box[s["from"]], box[s["to"]]
        acc = s["id"] in accent_streams
        col, mk = (c("accent"), f"url(#{slug}-arrow-accent)") if acc else (c("muted"), f"url(#{slug}-arrow)")
        right = b["x"] > a["x"]
        lab = label_fn(s)
        if kind == "v":
            down = b["y"] > a["y"]
            x1, y1 = port(s["from"], "b" if down else "t", s["id"])
            x2, y2 = port(s["to"], "t" if down else "b", s["id"])
            x2 = x1  # 같은 열이면 같은 x 로 곧게
            d = f"M {x1},{y1} V {y2 - 2 if down else y2 + 2}"
            labels.append(label(x1, (y1 + y2) / 2, lab, "right"))
        elif kind == "h":
            x1, y1 = port(s["from"], "r" if right else "l", s["id"])
            x2, y2 = port(s["to"], "l" if right else "r", s["id"])
            if abs(y1 - y2) <= 0 or (b["y"] + 8 <= y1 <= b["y"] + b["h"] - 8 and len(edge_users[(s["to"], "l" if right else "r")]) == 1):
                y2 = y1
                d = f"M {x1},{y1} H {x2 - 2 if right else x2 + 2}"
                labels.append(label((x1 + x2) / 2, y1, lab, "above"))
            else:
                mid = g4((x1 + x2) / 2)
                sy = 1 if y2 > y1 else -1
                d = (f"M {x1},{y1} H {mid - 8} Q {mid},{y1} {mid},{y1 + 8 * sy} V {y2 - 8 * sy} Q {mid},{y2} {mid + 8},{y2} H {x2 - 2}")
                labels.append(label(mid, (y1 + y2) / 2, lab, "right"))
        else:  # L: 옆 변에서 나가 목적지 위/아래 변으로
            x1, y1 = port(s["from"], "r" if right else "l", s["id"])
            down = b["y"] > a["y"]
            x2, y2 = port(s["to"], "t" if down else "b", s["id"])
            sx, sy = (1 if right else -1), (1 if down else -1)
            d = f"M {x1},{y1} H {x2 - 8 * sx} Q {x2},{y1} {x2},{y1 + 8 * sy} V {y2 - 2 * sy}"
            labels.append(label(x2, (y1 + y2) / 2, lab, "right"))
        arrows.append(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="1.2" marker-end="{mk}"/>')

    w = g4(max(bx["x"] + bx["w"] for bx in box.values()) + PAD + 64)
    h = g4(max(bx["y"] + bx["h"] for bx in box.values()) + 40)
    body = [svg_open(slug, w, h + 64, title, desc), "<!-- 화살표 먼저, 라벨, 그다음 노드 -->", *arrows, *labels]
    for n in nodes:
        kind, tag, name, subs = node_fn(n)
        bx = box[n["id"]]
        body.append(node(bx["x"], bx["y"], bx["w"], bx["h"], kind, tag, name, subs))
    body.append(legend(list(legend_items), h + 20, w, aside))
    body.append("</svg>")
    return "\n".join(body)
