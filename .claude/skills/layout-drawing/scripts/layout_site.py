"""layout.json (+ equipment.json, check.txt) -> 코드 기반 배치도 성과품 site/ (Coolify 로 바로 배포 가능한 정적 웹).

usage: python layout_site.py <layout.json> --out <dir>/site
만드는 것:
  index.html   인터랙티브 배치도: 평면(확대·이동·레이어·기기 상세·거리 측정·순간격 치수) + 입체 + 일람표 + 검사 + 다운로드
  axo.html     입체 배치도 한 장 (diagram-design axonometric-plan 규칙, 기본 스킨) — self_check 대상
  files/       layout.dxf · layout.svg · layout.json · equipment.json · check.txt 원본
  Dockerfile · nginx.conf · docker-compose.yml · .dockerignore · README.md   Coolify 배포용
숫자·위치는 layout.json / equipment.json 에서만 온다. 같은 입력이면 같은 바이트.
"""
import argparse, hashlib, json, math, shutil, sys
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent.parent / "hmb-diagram" / "scripts"))
from layout_geom import load, boxes  # noqa: E402
import dd  # noqa: E402  (diagram-design 기본 스킨)

RESULT_KEYS = {"vessel": ["V_m3", "Q_m3h"], "pump": ["shaft_kW", "head_m", "Q_m3h"], "hx": ["area_m2", "LMTD", "Q_cold_kW"]}


def focal_tag(placed):
    """강조 1개: 인출공간이 있는 기기 중 가장 큰 것, 없으면 평면적이 가장 큰 기기."""
    cand = [t for t, b in placed.items() if b["pull"]] or list(placed)
    area = lambda t: (placed[t]["fp"][2] - placed[t]["fp"][0]) * (placed[t]["fp"][3] - placed[t]["fp"][1])
    return max(cand, key=area) if cand else None


# ── 입체 (axonometric plan) ────────────────────────────────────────────
def axo_svg(lay, placed, focal, slug="layout-axo"):
    W, H = lay["site"]["W_mm"], lay["site"]["H_mm"]
    s = 920.0 / (W + H)
    zmax = max([(b["item"].get("footprint") or {}).get("H_mm") or 0 for b in placed.values()] + [0])
    ox, oy = 40 + H * s, 72 + zmax * s

    def iso(x, y, z):  # 평면 y(북쪽)가 화면 뒤쪽이 되도록 y_m = H - y
        ym = H - y
        return ox + (x - ym) * s, oy + (x + ym) / 2 * s - z * s

    def poly(pts, fill, stroke=None, sw=1.2, dash=None, op=None):
        d = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        st = f' stroke="{stroke}" stroke-width="{sw}"' if stroke else ""
        da = f' stroke-dasharray="{dash}"' if dash else ""
        fo = f' fill-opacity="{op}"' if op is not None else ""
        return f'<polygon points="{d}" fill="{fill}"{fo}{st}{da} stroke-linejoin="round"/>'

    ink = lambda a: f"rgba(45,49,66,{a})"
    acc = lambda a: f"rgba(191,69,32,{a})"
    out = []
    # 판(부지): 윗면 + 두께 8px 옆면
    T = 8 / s
    top = [iso(0, H, 0), iso(W, H, 0), iso(W, 0, 0), iso(0, 0, 0)]
    out.append(f'<g data-plate data-rect="0 0 {W} {H} 0" data-z="0" data-t="8">')
    out.append(poly([iso(0, 0, 0), iso(W, 0, 0), iso(W, 0, -T), iso(0, 0, -T)], "#ffffff"))
    out.append(poly([iso(0, 0, 0), iso(W, 0, 0), iso(W, 0, -T), iso(0, 0, -T)], ink(0.07), dd.c("ink"), 1.2))
    out.append(poly([iso(W, 0, 0), iso(W, H, 0), iso(W, H, -T), iso(W, 0, -T)], "#ffffff"))
    out.append(poly([iso(W, 0, 0), iso(W, H, 0), iso(W, H, -T), iso(W, 0, -T)], ink(0.15), dd.c("ink"), 1.2))
    out.append(poly(top, "#ffffff", dd.c("ink"), 1.2))
    for gx in range(5000, int(W), 5000):  # 5 m 격자 (평면 위 납작한 표시)
        (x1, y1), (x2, y2) = iso(gx, 0, 0), iso(gx, H, 0)
        out.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{ink(0.07)}" stroke-width="0.8"/>')
    for gy in range(5000, int(H), 5000):
        (x1, y1), (x2, y2) = iso(0, gy, 0), iso(W, gy, 0)
        out.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{ink(0.07)}" stroke-width="0.8"/>')
    out.append("</g>")
    # 납작한 표시: 정비공간, 인출공간
    for tag, b in placed.items():
        if b["clr"]:
            x0, y0, x1, y1 = b["clr"]
            out.append(poly([iso(x0, y1, 0), iso(x1, y1, 0), iso(x1, y0, 0), iso(x0, y0, 0)], ink(0.04), ink(0.30), 0.8, "4,3"))
        if b["pull"]:
            x0, y0, x1, y1 = b["pull"]
            out.append(poly([iso(x0, y1, 0), iso(x1, y1, 0), iso(x1, y0, 0), iso(x0, y0, 0)], acc(0.06), dd.c("accent"), 0.8, "4,3"))
    # 상자: 뒤에서 앞으로 (A 가 B 뒤 = A.x1 <= B.x0 또는 A 가 더 북쪽)
    order = sorted(placed, key=lambda t: (placed[t]["fp"][0] + placed[t]["fp"][2]) / 2 - (placed[t]["fp"][1] + placed[t]["fp"][3]) / 2)
    for _ in range(len(order)):
        for i in range(len(order) - 1):
            A, B = placed[order[i]]["fp"], placed[order[i + 1]]["fp"]
            if B[2] <= A[0] or B[1] >= A[3]:  # B 가 A 뒤면 앞당긴다
                order[i], order[i + 1] = order[i + 1], order[i]
    tags = []
    for tag in order:
        b = placed[tag]
        x0, y0, x1, y1 = b["fp"]
        h = (b["item"].get("footprint") or {}).get("H_mm") or 1000
        is_f = tag == focal
        ftop, fleft, fright = (acc(0.10), acc(0.20), acc(0.32)) if is_f else ("#ffffff", ink(0.07), ink(0.15))
        out.append(f'<g data-box data-rect="{x0:g} {y0:g} {x1:g} {y1:g}" data-z="0" data-h="{h:g}" data-kind="building" data-name="{escape(tag)}"{" data-focal" if is_f else ""}>')
        if b["shape"] == "circle":
            cx, cy, r = (x0 + x1) / 2, (y0 + y1) / 2, min(x1 - x0, y1 - y0) / 2
            (Xt, Yt), (Xb, Yb) = iso(cx, cy, h), iso(cx, cy, 0)
            rx, ry = r * math.sqrt(2) * s, r * math.sqrt(2) / 2 * s
            for half, fill in ((-1, fleft), (1, fright)):
                d = (f"M {Xt:.1f},{Yt:.1f} L {Xt + half * rx:.1f},{Yt:.1f} L {Xb + half * rx:.1f},{Yb:.1f} "
                     f"A {rx:.1f} {ry:.1f} 0 0 {0 if half < 0 else 1} {Xb:.1f},{Yb + ry:.1f} L {Xt:.1f},{Yt + ry:.1f} Z")  # 바깥 끝 → 아래 가운데: 짧은 호(왼쪽 반은 반시계)
                out.append(f'<path d="{d}" fill="#ffffff"/><path d="{d}" fill="{fill}"/>')
            out.append(f'<path data-role="silhouette" d="M {Xt - rx:.1f},{Yt:.1f} L {Xb - rx:.1f},{Yb:.1f} A {rx:.1f} {ry:.1f} 0 0 0 {Xb + rx:.1f},{Yb:.1f} L {Xt + rx:.1f},{Yt:.1f}" fill="none" stroke="{dd.c("ink")}" stroke-width="1.2"/>')
            out.append(f'<ellipse cx="{Xt:.1f}" cy="{Yt:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" fill="{ftop if is_f else "#ffffff"}" stroke="{dd.c("ink")}" stroke-width="1.2"/>')
        else:
            topf = [iso(x0, y1, h), iso(x1, y1, h), iso(x1, y0, h), iso(x0, y0, h)]
            left = [iso(x0, y0, h), iso(x1, y0, h), iso(x1, y0, 0), iso(x0, y0, 0)]   # 남쪽 면 = 화면 왼쪽 앞(밝은 면)
            right = [iso(x1, y0, h), iso(x1, y1, h), iso(x1, y1, 0), iso(x1, y0, 0)]  # 동쪽 면 = 화면 오른쪽 앞(그늘 면)
            out.append(poly(left, "#ffffff") + poly(left, fleft))
            out.append(poly(right, "#ffffff") + poly(right, fright))
            out.append(poly(topf, "#ffffff") + (poly(topf, ftop) if is_f else ""))
            sil = [iso(x0, y1, h), iso(x1, y1, h), iso(x1, y1, 0), iso(x1, y0, 0), iso(x0, y0, 0), iso(x0, y0, h)]
            out.append(f'<path data-role="silhouette" d="M ' + " L ".join(f"{x:.1f},{y:.1f}" for x, y in sil) + f' Z" fill="none" stroke="{dd.c("ink")}" stroke-width="1.2" stroke-linejoin="round"/>')
            (ax, ay), (bx, by), (cx_, cy_) = iso(x0, y0, h), iso(x1, y0, h), iso(x1, y1, h)
            out.append(f'<polyline points="{ax:.1f},{ay:.1f} {bx:.1f},{by:.1f} {cx_:.1f},{cy_:.1f}" fill="none" stroke="{ink(0.55)}" stroke-width="0.8"/>')
            (fx, fy), (gx, gy) = iso(x1, y0, h), iso(x1, y0, 0)
            out.append(f'<line x1="{fx:.1f}" y1="{fy:.1f}" x2="{gx:.1f}" y2="{gy:.1f}" stroke="{ink(0.55)}" stroke-width="0.8"/>')
        out.append("</g>")
        name = b["item"].get("label") or tag
        sub = f'{tag} · H {h / 1000:g} m'
        tw = dd.g4(max(dd.text_w(name, 12), dd.text_w(sub, 8, mono=True)) + 16)
        X, Y = iso((x0 + x1) / 2, (y0 + y1) / 2, h)
        tx, ty = X - tw / 2, Y - 16
        stroke = dd.c("accent") if is_f else dd.c("rule")
        tags.append(f'<g data-role="tag" data-name="{escape(name)}" data-at="{(x0 + x1) / 2:g} {(y0 + y1) / 2:g} {h:g}">'
                    f'<rect x="{tx:.1f}" y="{ty:.1f}" width="{tw}" height="32" rx="2" fill="{dd.c("paper")}" stroke="{stroke}" stroke-width="0.8"/>'
                    + dd.t(X, ty + 15, name, 12, "name", "accent" if is_f else "ink", weight=600).replace("<text ", '<text data-role="name" ')
                    + dd.t(X, ty + 26, sub, 8, "mono", "muted") + "</g>")
    out += tags
    ymax = max(iso(W, H, -T)[1], iso(W, 0, -T)[1], iso(0, 0, -T)[1]) + 24
    w, hgt = 1000, dd.g4(ymax + 76)
    head = dd.svg_open(slug, w, hgt, f'{(lay.get("title") or {}).get("project") or ""} 입체 배치도'.strip(),
                       f'부지 {W / 1000:g} × {H / 1000:g} m 위에 기기 {len(placed)}대를 높이와 함께 비스듬히 위에서 본 배치도입니다.')
    leg = dd.legend([("node:backend", "기기 (높이 비례)"), ("node:focal", "인출공간이 큰 기기"), ("ribbon", "정비공간"), ("ribbon-accent", "튜브 인출공간")], hgt - 44, w,
                    aside=f"격자 5 m · 축척 1:{round(1 / s / 3.78):,} (화면 기준)")
    return f'{head}<g data-axo-plan data-origin="{ox:.1f} {oy:.1f}">\n' + "\n".join(out) + "\n</g>\n" + leg + "\n</svg>"


# ── 인터랙티브 페이지 ──────────────────────────────────────────────────
APP_CSS = """
:root { --paper:#f5f5f5; --paper2:#ececec; --ink:#2d3142; --muted:#4f5d75; --soft:#5a6580; --rule:rgba(45,49,66,.12); --rule2:#bfc0c0;
  --accent:#bf4520; --tint:rgba(191,69,32,.08); --ok:#2f7448; --sans:%(SANS)s; --mono:%(MONO)s; --serif:%(SERIF)s; }
*{box-sizing:border-box;margin:0;padding:0} [hidden]{display:none!important} html,body{height:100%%}
body{font-family:var(--sans);background:var(--paper);color:var(--ink);font-size:14px}
header.top{display:flex;justify-content:space-between;align-items:flex-end;gap:16px;flex-wrap:wrap;padding:24px 28px 16px;border-bottom:1px solid var(--rule)}
.eyebrow{font-family:var(--mono);font-size:.66rem;font-weight:500;letter-spacing:.18em;text-transform:uppercase;color:var(--muted);margin-bottom:6px}
h1{font-family:var(--serif);font-weight:400;font-size:clamp(1.5rem,2.2vw + .8rem,2.1rem);letter-spacing:-.02em;line-height:1.1}
h2{font-family:var(--serif);font-weight:400;font-size:1.3rem;margin-bottom:10px}
.chips{display:flex;gap:6px;flex-wrap:wrap}
.chip{font-family:var(--mono);font-size:11px;padding:3px 8px;border:1px solid var(--rule);border-radius:4px;background:#fff;color:var(--muted)}
.chip.ok{color:var(--ok);border-color:rgba(47,116,72,.35)} .chip.bad{color:var(--accent);border-color:rgba(191,69,32,.4)}
.app{display:grid;grid-template-columns:minmax(0,1fr) 320px;min-height:calc(100vh - 110px)}
.stage{display:flex;flex-direction:column;min-width:0;border-right:1px solid var(--rule)}
.bar{display:flex;align-items:center;gap:6px;flex-wrap:wrap;padding:10px 16px;border-bottom:1px solid var(--rule);background:var(--paper)}
.bar .sep{width:1px;height:20px;background:var(--rule);margin:0 4px}
button,label.tg{font:inherit;font-size:12.5px;border:1px solid var(--rule);background:#fff;color:var(--ink);border-radius:4px;padding:5px 10px;cursor:pointer;display:inline-flex;gap:6px;align-items:center}
button:hover,label.tg:hover{border-color:var(--ink)} button[aria-pressed=true]{background:var(--ink);color:var(--paper);border-color:var(--ink)}
button:focus-visible,label.tg:focus-within{outline:2px solid var(--accent);outline-offset:2px}
label.tg input{accent-color:var(--ink)} .kbd{font-family:var(--mono);font-size:10px;color:var(--soft)}
.view{position:relative;flex:1;min-height:520px;background:var(--paper)}
#plan{position:absolute;inset:0;width:100%%;height:100%%;cursor:grab;touch-action:none} #plan.drag{cursor:grabbing} #plan.measure{cursor:crosshair}
#axo{position:absolute;inset:0;overflow:auto;padding:12px 20px} #axo svg{width:100%%;height:auto;min-width:900px}
.hud{position:absolute;left:12px;bottom:12px;display:flex;gap:10px;align-items:center;font-family:var(--mono);font-size:11px;color:var(--muted);background:rgba(245,245,245,.92);border:1px solid var(--rule);border-radius:4px;padding:6px 10px;pointer-events:none}
.hint{position:absolute;right:12px;bottom:12px;font-size:12px;color:var(--soft);background:rgba(245,245,245,.92);border:1px solid var(--rule);border-radius:4px;padding:6px 10px;pointer-events:none}
aside.side{padding:18px 18px 28px;display:grid;gap:18px;align-content:start;overflow:auto}
.sec h3{font-family:var(--mono);font-size:.62rem;font-weight:500;letter-spacing:.16em;text-transform:uppercase;color:var(--muted);margin-bottom:8px}
dl.kv{display:grid;grid-template-columns:auto 1fr;gap:5px 12px;font-size:13px} dl.kv dt{color:var(--muted)} dl.kv dd{font-family:var(--mono);font-size:12px;text-align:right;font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
.insp-empty{color:var(--soft);font-size:13px;line-height:1.6}
.name{font-weight:600;font-size:16px} .src{font-family:var(--mono);font-size:11px;color:var(--soft);overflow-wrap:anywhere}
.swatch{display:inline-block;width:16px;height:8px;margin-right:6px;vertical-align:middle}
.lower{padding:28px;display:grid;gap:28px;border-top:1px solid var(--rule)}
.tbl{overflow-x:auto;border-top:1px solid var(--ink)} table{border-collapse:collapse;width:100%%;font-size:13px}
th{font-size:12px;font-weight:500;color:var(--muted);text-align:left;padding:10px 10px 8px;border-bottom:1px solid var(--rule);white-space:nowrap}
td{padding:8px 10px;border-bottom:1px solid var(--rule);vertical-align:top} td.n{font-family:var(--mono);text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap} td.m{font-family:var(--mono);font-size:12px;color:var(--muted)}
tr.sel td{background:var(--tint)} tbody tr{cursor:pointer}
.checks{list-style:none;display:grid;gap:4px;font-family:var(--mono);font-size:12px} .checks .FAIL{color:var(--accent)} .checks .OK{color:var(--ok)} .checks .WARN,.checks .미확인{color:#8a5a00}
.dl{display:flex;gap:8px;flex-wrap:wrap} .dl a{font-family:var(--mono);font-size:12px;color:var(--ink);text-decoration:none;border:1px solid var(--rule);background:#fff;border-radius:4px;padding:6px 10px} .dl a:hover{border-color:var(--ink)}
footer{border-top:1px solid var(--rule);padding:14px 28px 28px;color:var(--muted);font-family:var(--mono);font-size:11px;display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap}
.sign{font-family:var(--sans)}
@media (max-width:900px){.app{grid-template-columns:1fr}.stage{border-right:0}.view{min-height:460px}}
@media print{.bar,.hud,.hint{display:none}.app{grid-template-columns:1fr}.view{min-height:0;height:640px}}
""" % {"SANS": dd.SANS, "MONO": dd.MONO, "SERIF": dd.SERIF}

APP_JS = r"""
(() => {
  const D = JSON.parse(document.getElementById("data").textContent);
  const $ = (s) => document.querySelector(s), $$ = (s) => [...document.querySelectorAll(s)];
  const svg = $("#plan"), NS = "http://www.w3.org/2000/svg";
  const W = D.site.W_mm, H = D.site.H_mm;
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const fmt = (v, d = 0) => (v === null || v === undefined ? "미확인" : Number(v).toLocaleString("ko-KR", { maximumFractionDigits: d, minimumFractionDigits: d }));
  const V = { x: -W * 0.06, y: -H * 1.12, w: W * 1.12, h: H * 1.24 };  // viewBox (mm, 화면 y = -평면 y)
  const S = { sel: null, hover: null, measure: false, pts: [], cursor: null, layers: { GRID: true, SITE: true, CLEAR: true, PULL: true, EQUIP: true, TEXT: true, DIM: true, GAP: true } };
  const items = D.items;
  const byTag = Object.fromEntries(items.map((i) => [i.tag, i]));
  const px = () => svg.clientWidth / V.w;  // 화면 px / mm
  const fs = (p) => p / px();               // 화면 px → mm
  function fit() {
    const r = svg.clientWidth / Math.max(1, svg.clientHeight), pad = 0.08;
    let w = W * (1 + 2 * pad) + 2000, h = H * (1 + 2 * pad) + 2500;
    if (w / h > r) h = w / r; else w = h * r;
    V.w = w; V.h = h; V.x = W / 2 - w / 2; V.y = -H / 2 - h / 2 + 500; render();
  }
  function el(tag, a, txt) { const e = document.createElementNS(NS, tag); for (const k in a) e.setAttribute(k, a[k]); if (txt !== undefined) e.textContent = txt; return e; }
  function gaps() {  // 겹치는 투영이 있는 이웃 사이 순간격 (x 방향, y 방향)
    const out = [];
    for (const a of items) for (const b of items) {
      if (a === b) continue;
      const [ax0, ay0, ax1, ay1] = a.fp, [bx0, by0, bx1, by1] = b.fp;
      if (bx0 >= ax1 && Math.min(ay1, by1) > Math.max(ay0, by0)) {
        const between = items.some((c) => c !== a && c !== b && c.fp[0] < bx0 && c.fp[2] > ax1 && Math.min(c.fp[3], Math.min(ay1, by1)) > Math.max(c.fp[1], Math.max(ay0, by0)));
        if (!between) out.push({ a: a.tag, b: b.tag, axis: "x", x0: ax1, x1: bx0, y: (Math.max(ay0, by0) + Math.min(ay1, by1)) / 2, d: bx0 - ax1 });
      }
      if (by0 >= ay1 && Math.min(ax1, bx1) > Math.max(ax0, bx0)) {
        const between = items.some((c) => c !== a && c !== b && c.fp[1] < by0 && c.fp[3] > ay1 && Math.min(c.fp[2], Math.min(ax1, bx1)) > Math.max(c.fp[0], Math.max(ax0, bx0)));
        if (!between) out.push({ a: a.tag, b: b.tag, axis: "y", y0: ay1, y1: by0, x: (Math.max(ax0, bx0) + Math.min(ax1, bx1)) / 2, d: by0 - ay1 });
      }
    }
    return out;
  }
  const GAPS = gaps();
  function snap(p) {  // 기기 모서리·부지 모서리에 붙인다 (화면 10px 이내)
    const cands = [[0, 0], [W, 0], [W, H], [0, H]];
    for (const i of items) { const [x0, y0, x1, y1] = i.fp; cands.push([x0, y0], [x1, y0], [x1, y1], [x0, y1], [(x0 + x1) / 2, (y0 + y1) / 2]); }
    let best = null, bd = fs(10);
    for (const c of cands) { const d = Math.hypot(c[0] - p[0], c[1] - p[1]); if (d < bd) { bd = d; best = c; } }
    return best ? [best[0], best[1]] : [Math.round(p[0] / 50) * 50, Math.round(p[1] / 50) * 50];
  }
  function dimLine(g, x0, y0, x1, y1, text, off, cls) {  // 평면 좌표 mm. off: 화면 px 수직 오프셋
    const sw = { "vector-effect": "non-scaling-stroke" };
    const horiz = Math.abs(y1 - y0) < 1e-6, o = fs(off);
    const ax0 = horiz ? x0 : x0 + o, ay0 = horiz ? y0 + o : y0, ax1 = horiz ? x1 : x1 + o, ay1 = horiz ? y1 + o : y1;
    g.append(el("line", { x1: ax0, y1: -ay0, x2: ax1, y2: -ay1, stroke: cls === "acc" ? "#bf4520" : "#4f5d75", "stroke-width": 1, ...sw }));
    for (const [x, y] of [[ax0, ay0], [ax1, ay1]]) g.append(el("line", { x1: x - fs(4), y1: -(y - fs(4)), x2: x + fs(4), y2: -(y + fs(4)), stroke: cls === "acc" ? "#bf4520" : "#4f5d75", "stroke-width": 1, ...sw }));
    const mx = (ax0 + ax1) / 2, my = (ay0 + ay1) / 2, f = fs(10.5);
    const tw = text.length * f * 0.62 + fs(8);
    const tx = horiz ? mx : mx + fs(6), ty = horiz ? my + fs(6) : my;
    g.append(el("rect", { x: horiz ? tx - tw / 2 : tx, y: -(ty + f * 1.1), width: tw, height: f * 1.5, fill: "#f5f5f5" }));
    g.append(el("text", { x: horiz ? tx : tx + fs(4), y: -(ty + f * 0.1), "font-size": f, "font-family": "Geist Mono, monospace", fill: cls === "acc" ? "#bf4520" : "#4f5d75", "text-anchor": horiz ? "middle" : "start" }, text));
  }
  function render() {
    svg.setAttribute("viewBox", `${V.x} ${V.y} ${V.w} ${V.h}`);
    svg.replaceChildren();
    const L = S.layers, sw = { "vector-effect": "non-scaling-stroke" };
    const g = (name) => { const e = el("g", { "data-layer": name }); svg.append(e); return e; };
    if (L.GRID) {
      const G = g("GRID"), step = px() * 1000 > 18 ? 1000 : 5000;
      for (let x = 0; x <= W; x += step) G.append(el("line", { x1: x, y1: 0, x2: x, y2: -H, stroke: x % 5000 === 0 ? "rgba(45,49,66,.12)" : "rgba(45,49,66,.05)", "stroke-width": 1, ...sw }));
      for (let y = 0; y <= H; y += step) G.append(el("line", { x1: 0, y1: -y, x2: W, y2: -y, stroke: y % 5000 === 0 ? "rgba(45,49,66,.12)" : "rgba(45,49,66,.05)", "stroke-width": 1, ...sw }));
      for (let x = 0; x <= W; x += 5000) G.append(el("text", { x, y: fs(14), "font-size": fs(10), "font-family": "Geist Mono, monospace", fill: "#5a6580", "text-anchor": "middle" }, `${x / 1000}`));
      for (let y = 5000; y <= H; y += 5000) G.append(el("text", { x: -fs(8), y: -y + fs(3.5), "font-size": fs(10), "font-family": "Geist Mono, monospace", fill: "#5a6580", "text-anchor": "end" }, `${y / 1000}`));
    }
    if (L.SITE) g("SITE").append(el("rect", { x: 0, y: -H, width: W, height: H, fill: "none", stroke: "#2d3142", "stroke-width": 1.6, ...sw }));
    if (L.CLEAR) { const G = g("CLEAR"); for (const i of items) if (i.clr) { const [x0, y0, x1, y1] = i.clr; G.append(el("rect", { x: x0, y: -y1, width: x1 - x0, height: y1 - y0, fill: "rgba(45,49,66,.035)", stroke: "rgba(45,49,66,.45)", "stroke-width": 1, "stroke-dasharray": "6 4", ...sw })); } }
    if (L.PULL) { const G = g("PULL"); for (const i of items) if (i.pull) { const [x0, y0, x1, y1] = i.pull; G.append(el("rect", { x: x0, y: -y1, width: x1 - x0, height: y1 - y0, fill: "rgba(191,69,32,.06)", stroke: "#bf4520", "stroke-width": 1, "stroke-dasharray": "6 4", ...sw })); } }
    if (L.EQUIP) {
      const G = g("EQUIP");
      for (const i of items) {
        const [x0, y0, x1, y1] = i.fp, on = S.sel === i.tag, hv = S.hover === i.tag, foc = i.tag === D.focal;
        const a = { fill: on ? "rgba(191,69,32,.14)" : foc ? "rgba(191,69,32,.08)" : "#ffffff", stroke: on || foc ? "#bf4520" : "#2d3142", "stroke-width": on ? 2.4 : hv ? 2 : 1.2, ...sw, "data-tag": i.tag, style: "cursor:pointer" };
        G.append(i.shape === "circle" ? el("circle", { cx: (x0 + x1) / 2, cy: -(y0 + y1) / 2, r: Math.min(x1 - x0, y1 - y0) / 2, ...a })
          : el("rect", { x: x0, y: -y1, width: x1 - x0, height: y1 - y0, ...a }));
      }
    }
    if (L.DIM) {
      const G = g("DIM"), xs = [...new Set([0, W, ...items.flatMap((i) => [i.fp[0], i.fp[2]])])].sort((a, b) => a - b);
      for (let k = 0; k < xs.length - 1; k++) if (xs[k + 1] - xs[k] > 0) dimLine(G, xs[k], 0, xs[k + 1], 0, fmt(xs[k + 1] - xs[k]), -26);
      dimLine(G, 0, 0, W, 0, fmt(W), -52);
      const ys = [...new Set([0, H, ...items.flatMap((i) => [i.fp[1], i.fp[3]])])].sort((a, b) => a - b);
      for (let k = 0; k < ys.length - 1; k++) if (ys[k + 1] - ys[k] > 0) dimLine(G, 0, ys[k], 0, ys[k + 1], fmt(ys[k + 1] - ys[k]), -64);
    }
    if (L.GAP) { const G = g("GAP"); for (const q of GAPS) q.axis === "x" ? dimLine(G, q.x0, q.y, q.x1, q.y, `${fmt(q.d)}`, 0, "acc") : dimLine(G, q.x, q.y0, q.x, q.y1, `${fmt(q.d)}`, 0, "acc"); }
    if (L.TEXT) {
      const G = g("TEXT");
      for (const i of items) {
        const [x0, y0, x1, y1] = i.fp, cx = (x0 + x1) / 2;
        G.append(el("text", { x: cx, y: -(y1) - fs(18), "font-size": fs(12.5), "font-weight": 600, "font-family": "Geist, Noto Sans KR, sans-serif", fill: i.tag === D.focal ? "#bf4520" : "#2d3142", "text-anchor": "middle", style: "pointer-events:none" }, i.label || i.tag));
        G.append(el("text", { x: cx, y: -(y1) - fs(6), "font-size": fs(9.5), "font-family": "Geist Mono, monospace", fill: "#4f5d75", "text-anchor": "middle", style: "pointer-events:none" }, `${i.tag} · ${fmt(i.fp[2] - i.fp[0])}×${fmt(i.fp[3] - i.fp[1])}`));
      }
    }
    // 측정
    const M = g("MEASURE");
    const pts = S.pts.concat(S.measure && S.pts.length === 1 && S.cursor ? [snap(S.cursor)] : []);
    for (const p of pts) M.append(el("circle", { cx: p[0], cy: -p[1], r: fs(4), fill: "#bf4520" }));
    if (pts.length === 2) {
      const [a, b] = pts, d = Math.hypot(b[0] - a[0], b[1] - a[1]);
      M.append(el("line", { x1: a[0], y1: -a[1], x2: b[0], y2: -b[1], stroke: "#bf4520", "stroke-width": 1.6, "stroke-dasharray": "5 4", ...sw }));
      const t = `${fmt(d)} mm  (Δx ${fmt(Math.abs(b[0] - a[0]))} · Δy ${fmt(Math.abs(b[1] - a[1]))})`, f = fs(11.5), mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2;
      M.append(el("rect", { x: mx - t.length * f * 0.31 - fs(6), y: -my - f * 2.2, width: t.length * f * 0.62 + fs(12), height: f * 1.6, fill: "#2d3142", rx: fs(3) }));
      M.append(el("text", { x: mx, y: -my - f * 1.05, "font-size": f, "font-family": "Geist Mono, monospace", fill: "#f5f5f5", "text-anchor": "middle" }, t));
    }
    scale();
  }
  function scale() {
    const target = 120 / px(), nice = [100, 200, 500, 1000, 2000, 5000, 10000].find((n) => n >= target * 0.5) || 10000;
    $("#scalebar").style.width = `${nice * px()}px`; $("#scaletext").textContent = `${nice >= 1000 ? nice / 1000 + " m" : nice + " mm"}`;
  }
  function toModel(evt) { const r = svg.getBoundingClientRect(); return [V.x + (evt.clientX - r.left) / px(), -(V.y + (evt.clientY - r.top) / px())]; }
  let drag = null;
  svg.addEventListener("pointerdown", (e) => {
    if (S.measure) { const p = snap(toModel(e)); S.pts = S.pts.length >= 2 ? [p] : S.pts.concat([p]); render(); return; }
    const t = e.target.getAttribute("data-tag");
    if (t) { select(t); return; }
    drag = { x: e.clientX, y: e.clientY, vx: V.x, vy: V.y }; svg.classList.add("drag"); svg.setPointerCapture(e.pointerId);
  });
  svg.addEventListener("pointermove", (e) => {
    const m = toModel(e); S.cursor = m;
    $("#coord").textContent = `x ${fmt(m[0])} · y ${fmt(m[1])} mm`;
    if (drag) { V.x = drag.vx - (e.clientX - drag.x) / px(); V.y = drag.vy - (e.clientY - drag.y) / px(); render(); return; }
    const t = e.target.getAttribute && e.target.getAttribute("data-tag");
    if (t !== S.hover) { S.hover = t; render(); } else if (S.measure && S.pts.length === 1) render();
  });
  svg.addEventListener("pointerup", () => { drag = null; svg.classList.remove("drag"); });
  svg.addEventListener("wheel", (e) => {
    e.preventDefault();
    const m = toModel(e), k = Math.exp(e.deltaY * 0.0012), nw = Math.min(Math.max(V.w * k, 2000), W * 6);
    const r = svg.getBoundingClientRect(), fx = (e.clientX - r.left) / svg.clientWidth, fy = (e.clientY - r.top) / svg.clientHeight;
    V.h *= nw / V.w; V.w = nw; V.x = m[0] - fx * V.w; V.y = -m[1] - fy * V.h; render();
  }, { passive: false });
  function zoom(k) { const cx = V.x + V.w / 2, cy = V.y + V.h / 2; V.w *= k; V.h *= k; V.x = cx - V.w / 2; V.y = cy - V.h / 2; render(); }
  function setMeasure(on) { S.measure = on; S.pts = []; $("#b-measure").setAttribute("aria-pressed", on); svg.classList.toggle("measure", on); $("#hint").textContent = on ? "두 점을 누르면 거리를 잽니다 · 모서리에 붙음 · Esc 로 끝" : "끌어서 이동 · 휠로 확대 · 기기를 누르면 상세"; render(); }
  function select(tag) {
    S.sel = tag; render();
    $$("#sched tbody tr").forEach((r) => r.classList.toggle("sel", r.dataset.tag === tag));
    const i = byTag[tag]; if (!i) return;
    const near = GAPS.filter((q) => q.a === tag || q.b === tag).map((q) => `${q.a === tag ? q.b : q.a} ${fmt(q.d)} mm`).join(" · ") || "-";
    $("#insp").innerHTML = `<div><div class="name">${esc(i.label || i.tag)}</div><div class="src">${esc(i.tag)} · ${esc(i.type)}${i.tag === D.focal ? " · 강조" : ""}</div></div>
      <dl class="kv"><dt>위치 (좌하단)</dt><dd>${fmt(i.fp[0])}, ${fmt(i.fp[1])}</dd><dt>평면 L×W</dt><dd>${fmt(i.fp[2] - i.fp[0])} × ${fmt(i.fp[3] - i.fp[1])}</dd>
      <dt>높이 H</dt><dd>${fmt(i.H)}</dd><dt>회전</dt><dd>${i.rot}°</dd><dt>정비공간</dt><dd>${i.clr_mm === null ? "미확인" : fmt(i.clr_mm)}</dd><dt>튜브 인출</dt><dd>${i.pull_mm ? fmt(i.pull_mm) : "-"}</dd>
      <dt>이웃 순간격</dt><dd>${esc(near)}</dd>${i.results.map((r) => `<dt>${esc(r.k)}</dt><dd>${r.v === null ? "미확인" : esc(typeof r.v === "number" ? fmt(r.v, 2) : r.v)} ${esc(r.u)}</dd>`).join("")}</dl>
      <div class="src">외형 출처: ${esc(i.src || "미확인")}</div>${i.unknowns.length ? `<div class="src" style="color:#8a5a00">미확인: ${esc(i.unknowns.join(" · "))}</div>` : ""}`;
  }
  $("#b-fit").onclick = fit; $("#b-in").onclick = () => zoom(0.8); $("#b-out").onclick = () => zoom(1.25); $("#b-measure").onclick = () => setMeasure(!S.measure);
  $$("[data-l]").forEach((c) => c.addEventListener("change", () => { S.layers[c.dataset.l] = c.checked; render(); }));
  $$("[data-tab]").forEach((b) => b.addEventListener("click", () => {
    $$("[data-tab]").forEach((x) => x.setAttribute("aria-pressed", x === b));
    const plan = b.dataset.tab === "plan"; $("#plan").hidden = !plan; $(".hud").hidden = !plan; $("#hint").hidden = !plan; $("#axo").hidden = plan;
    $$(".plan-only").forEach((x) => (x.hidden = !plan)); if (plan) fit();
  }));
  $$("#sched tbody tr").forEach((r) => r.addEventListener("click", () => { select(r.dataset.tag); }));
  document.addEventListener("keydown", (e) => {
    if (e.target.closest("input")) return;
    if (e.key === "Escape") setMeasure(false); else if (e.key === "f" || e.key === "F") fit(); else if (e.key === "m" || e.key === "M") setMeasure(!S.measure);
    else if (e.key === "+" || e.key === "=") zoom(0.8); else if (e.key === "-") zoom(1.25);
  });
  new ResizeObserver(() => fit()).observe(svg);
  fit();
  if (D.focal) select(D.focal);
})();
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("layout")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    lay, eq, eq_path = load(a.layout)
    placed, unknown = boxes(lay, eq)
    lay_dir = Path(a.layout).resolve().parent
    src = hashlib.sha256(Path(a.layout).read_bytes() + eq_path.read_bytes()).hexdigest()
    focal = focal_tag(placed)
    t = lay.get("title") or {}
    site = lay["site"]
    check = (lay_dir / "check.txt").read_text(encoding="utf-8") if (lay_dir / "check.txt").is_file() else ""
    check_lines = [l for l in check.splitlines() if l.startswith("[")]
    verdict = next((l for l in reversed(check.splitlines()) if l.startswith("결과:")), "검사 결과 없음")
    items = []
    for tag, b in placed.items():
        it, fp = b["item"], b["item"].get("footprint") or {}
        res = [{"k": k, "v": (it["results"].get(k) or {}).get("value"), "u": (it["results"].get(k) or {}).get("unit", "")} for k in RESULT_KEYS.get(it["type"], []) if k in it["results"]]
        rot = next((p.get("rot", 0) for p in lay["place"] if p["tag"] == tag), 0)
        items.append({"tag": tag, "label": it.get("label", ""), "type": it["type"], "fp": list(b["fp"]), "clr": list(b["clr"]) if b["clr"] else None,
                      "pull": list(b["pull"]) if b["pull"] else None, "shape": b["shape"], "H": fp.get("H_mm"), "rot": rot, "clr_mm": b["clr_mm"],
                      "pull_mm": it.get("pull_space_mm"), "src": fp.get("source"), "results": res, "unknowns": it.get("unknowns") or []})
    data = {"site": site, "rules": lay.get("rules"), "title": t, "focal": focal, "items": items, "unplaced": unknown}
    data_js = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    axo = axo_svg(lay, placed, focal)
    title = f'{t.get("project") or ""} 기기 배치도'.strip()  # null(미확인) 프로젝트명은 비워 둔다
    chips = [f'DWG {t.get("dwg_no") or "-"}', f'REV {t.get("rev") or "-"}', f'부지 {site["W_mm"] / 1000:g} × {site["H_mm"] / 1000:g} m', f'기기 {len(placed)}대']
    ok = verdict.startswith("결과: PASS")
    sched = "".join(
        f'<tr data-tag="{escape(i["tag"])}"><td class="m">{escape(i["tag"])}</td><td>{escape(i["label"])}</td><td class="n">{i["fp"][2] - i["fp"][0]:,.0f} × {i["fp"][3] - i["fp"][1]:,.0f} × {(i["H"] or 0):,.0f}</td>'
        f'<td class="n">{i["fp"][0]:,.0f}, {i["fp"][1]:,.0f}</td><td class="n">{i["rot"]}°</td><td class="n">{"미확인" if i["clr_mm"] is None else f"{i["clr_mm"]:,.0f}"}</td>'
        f'<td class="n">{f"{i["pull_mm"]:,.0f}" if i["pull_mm"] else "-"}</td><td class="m">{escape(i["src"] or "미확인")}</td></tr>' for i in items)
    files = ["layout.dxf", "layout.svg", "layout.json", "check.txt"]
    page = f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{escape(title)}</title>
{dd.FONT_LINK}
<style>{APP_CSS}</style>
</head>
<body>
<header class="top">
  <div><p class="eyebrow">Equipment layout · interactive deliverable</p><h1>{escape(title)}</h1></div>
  <div class="chips">{"".join(f'<span class="chip">{escape(c)}</span>' for c in chips)}<span class="chip {"ok" if ok else "bad"}">{escape(verdict.replace("결과: ", "검사 "))}</span></div>
</header>
<div class="app">
  <section class="stage">
    <div class="bar" role="toolbar" aria-label="배치도 도구">
      <button type="button" data-tab="plan" aria-pressed="true">평면</button><button type="button" data-tab="axo" aria-pressed="false">입체</button>
      <span class="sep"></span>
      <span class="plan-only" style="display:contents"><button type="button" id="b-fit" title="맞춤 (F)">맞춤 <span class="kbd">F</span></button><button type="button" id="b-in" aria-label="확대">＋</button><button type="button" id="b-out" aria-label="축소">－</button>
      <button type="button" id="b-measure" aria-pressed="false" title="거리 측정 (M)">거리 측정 <span class="kbd">M</span></button></span>
    </div>
    <div class="view">
      <svg id="plan" role="img" aria-label="기기 배치 평면도 (확대·이동 가능)"></svg>
      <div id="axo" hidden>{axo}</div>
      <div class="hud"><span id="coord">x – · y – mm</span><span style="display:inline-flex;align-items:center;gap:6px"><span id="scalebar" style="display:inline-block;height:4px;border:1px solid #2d3142;border-top:0"></span><span id="scaletext"></span></span></div>
      <div class="hint" id="hint">끌어서 이동 · 휠로 확대 · 기기를 누르면 상세</div>
    </div>
  </section>
  <aside class="side">
    <div class="sec"><h3>선택한 기기</h3><div id="insp" class="insp-empty">평면에서 기기를 누르거나 아래 일람표의 행을 누르세요.</div></div>
    <div class="sec plan-only"><h3>레이어 (DXF 와 같음)</h3><div style="display:flex;flex-wrap:wrap;gap:6px">
      {"".join(f'<label class="tg"><input type="checkbox" data-l="{k}" checked>{v}</label>' for k, v in (("EQUIP", "기기"), ("CLEAR", "정비공간"), ("PULL", "인출공간"), ("TEXT", "태그"), ("DIM", "치수"), ("GAP", "순간격"), ("GRID", "격자"), ("SITE", "부지")))}</div></div>
    <div class="sec"><h3>범례</h3><div style="display:grid;gap:6px;font-size:13px">
      <span><span class="swatch" style="background:#fff;border:1.2px solid #2d3142"></span>기기 외형 (equipment.json)</span>
      <span><span class="swatch" style="background:rgba(45,49,66,.035);border:1px dashed rgba(45,49,66,.45)"></span>정비공간 {lay.get("rules", {}).get("default_clearance_mm", "-")} mm</span>
      <span><span class="swatch" style="background:rgba(191,69,32,.06);border:1px dashed #bf4520"></span>튜브 인출공간</span>
      <span><span class="swatch" style="background:#bf4520;height:2px"></span>이웃 기기 순간격 (mm)</span></div>
      <p class="src" style="margin-top:8px">부지 출처: {escape(site.get("source") or "미확인")}<br>기준 출처: {escape((lay.get("rules") or {}).get("source") or "미확인")}</p></div>
  </aside>
</div>
<section class="lower">
  <div><h2>기기 일람표</h2><div class="tbl"><table id="sched"><thead><tr><th>Tag</th><th>기기</th><th>L × W × H (mm)</th><th>위치 x, y (mm)</th><th>회전</th><th>정비공간</th><th>인출공간</th><th>외형 출처</th></tr></thead><tbody>{sched}</tbody></table></div>
  {f'<p class="src" style="margin-top:8px;color:#8a5a00">미배치(미확인): {escape(" · ".join(unknown))}</p>' if unknown else ""}</div>
  <div style="display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,1fr);gap:28px">
    <div><h2>배치 검사 (layout_check.py)</h2><ul class="checks">{"".join(f'<li class="{escape(l[1:l.index("]")])}">{escape(l)}</li>' for l in check_lines) or "<li>검사 결과 없음</li>"}</ul></div>
    <div><h2>원본 내려받기</h2><div class="dl">{"".join(f'<a href="files/{f}" download>{f}</a>' for f in files)}<a href="files/equipment.json" download>equipment.json</a><a href="axo.html">입체 배치도 (한 장)</a></div>
    <p class="src" style="margin-top:10px">DXF R12 · 단위 mm · 레이어 SITE/EQUIP/CLEAR/PULL/TEXT/DIM/TITLE</p></div>
  </div>
</section>
<footer><span>layout+equipment sha256 {src[:12]} · diagram-design default skin</span><span class="sign">작성: AI 초안(검토 전) · 검토: ________ · 승인: ________</span></footer>
<script type="application/json" id="data">{data_js}</script>
<script>{APP_JS}</script>
</body>
</html>
"""
    out = Path(a.out)
    (out / "files").mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(page, encoding="utf-8", newline="\n")
    axo_body = (f'    <p class="lede">부지 {site["W_mm"] / 1000:g} × {site["H_mm"] / 1000:g} m · 기기 높이는 equipment.json 외형 H 에 비례. 점선은 정비공간, 주황 점선은 튜브 인출공간.</p>\n'
                f'    <section class="diagram-container">\n{axo}\n    </section>\n'
                f'    <footer><span>layout+equipment sha256 {src[:12]} · diagram-design axonometric plan</span><span class="sign">작성: AI 초안(검토 전) · 검토: ________ · 승인: ________</span></footer>')
    (out / "axo.html").write_text(dd.page(f"{title} (입체)", "Axonometric plan · Diagram Design", axo_body), encoding="utf-8", newline="\n")
    for f in ("layout.dxf", "layout.svg", "layout.json", "check.txt"):
        if (lay_dir / f).is_file():
            shutil.copyfile(lay_dir / f, out / "files" / f)
    shutil.copyfile(eq_path, out / "files" / "equipment.json")
    for name, text in DEPLOY.items():
        (out / name).write_text(text, encoding="utf-8", newline="\n")
    print(f"OK  {out / 'index.html'}\nOK  {out / 'axo.html'}\nOK  Coolify 배포 파일 {len(DEPLOY)}개")


DEPLOY = {
    "Dockerfile": """# 배치도 성과품 정적 사이트. Coolify: Build Pack = Dockerfile, Base Directory = 이 폴더, Ports Exposes = 80
FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY index.html axo.html /usr/share/nginx/html/
COPY files/ /usr/share/nginx/html/files/
EXPOSE 80
HEALTHCHECK --interval=30s --timeout=3s --retries=3 CMD wget -qO- http://127.0.0.1/healthz || exit 1
""",
    "nginx.conf": """server {
    listen 80;
    server_name _;
    root /usr/share/nginx/html;
    index index.html;
    charset utf-8;

    gzip on;
    gzip_types text/html text/css application/javascript application/json image/svg+xml application/dxf text/plain;

    add_header X-Content-Type-Options nosniff always;
    add_header Referrer-Policy same-origin always;
    add_header Content-Security-Policy "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src 'self' data:" always;

    location = /healthz { access_log off; return 200 "ok\\n"; }
    location /files/ {
        types { application/dxf dxf; image/svg+xml svg; application/json json; text/plain txt; }
        add_header Content-Disposition attachment always;
        add_header X-Content-Type-Options nosniff always;
    }
    location / { try_files $uri $uri/ =404; }
}
""",
    "docker-compose.yml": """# Coolify: Build Pack = Docker Compose 로 쓸 때. SERVICE_FQDN_LAYOUT_80 은 Coolify 가 도메인을 만들어 80 포트로 연결하는 매직 변수.
services:
  layout:
    build: .
    environment:
      - SERVICE_FQDN_LAYOUT_80
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "wget", "-qO-", "http://127.0.0.1/healthz"]
      interval: 30s
      timeout: 3s
      retries: 3
""",
    ".dockerignore": "README.md\n.git\n",
    "README.md": """# 기기 배치도 — 코드 기반 성과품

`layout_site.py` 가 layout.json · equipment.json 으로 만든 정적 웹 성과품이다. 다시 만들 때는 이 폴더를 손으로 고치지 말고 스크립트를 다시 돌린다.

- `index.html` — 인터랙티브 배치도: 평면(확대·이동·레이어·기기 상세·거리 측정·순간격 치수), 입체, 일람표, 검사, 원본 다운로드
- `axo.html` — 입체 배치도 한 장 (diagram-design axonometric plan)
- `files/` — layout.dxf · layout.svg · layout.json · equipment.json · check.txt

## Coolify 로 배포

1. 이 `site/` 폴더를 Git 저장소(GitHub·GitLab·Gitea 등)에 올린다. 프로젝트 저장소 안에 둘 거면 경로를 기억해 둔다.
2. Coolify → Projects → 프로젝트 → **+ New → Resource → Private/Public Repository**.
3. **Build Pack: Dockerfile**, **Base Directory**: `site/` 폴더 경로, **Ports Exposes: 80**.
4. Domains 에 도메인을 넣고 **Deploy**. 상태 확인 주소는 `/healthz`.
5. Docker Compose 로 올리려면 Build Pack 을 **Docker Compose** 로 고르고 `docker-compose.yml` 을 쓴다.
6. 성과품을 다시 만들면 커밋·푸시 → Coolify 자동 배포(웹훅) 또는 Redeploy.

로컬 확인: `docker build -t layout-site . && docker run --rm -p 8080:80 layout-site` → http://localhost:8080
""",
}

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
