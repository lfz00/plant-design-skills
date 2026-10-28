"""layout.json (+ equipment.json) -> layout.dxf (R12, mm) + layout.svg (검토용 미리보기)

usage: python layout_build.py <layout.json> --out <dir>
레이어: SITE / EQUIP / CLEAR(정비공간, 점선) / PULL(튜브 인출공간, 점선) / TEXT / DIM / TITLE
같은 입력이면 같은 바이트. 비ASCII 글자는 DXF 에서 \\U+XXXX 로 쓴다(AutoCAD 호환).
"""
import argparse, hashlib, sys
from html import escape
from pathlib import Path
from layout_geom import load, boxes

LAYERS = [("SITE", 8, "CONTINUOUS"), ("EQUIP", 7, "CONTINUOUS"), ("CLEAR", 3, "DASHED"), ("PULL", 1, "DASHED"),
          ("TEXT", 7, "CONTINUOUS"), ("DIM", 4, "CONTINUOUS"), ("TITLE", 7, "CONTINUOUS")]


def u(s):
    return "".join(c if ord(c) < 128 else f"\\U+{ord(c):04X}" for c in str(s))


class Dxf:
    def __init__(self):
        self.e = []

    def line(self, layer, x1, y1, x2, y2):
        self.e += ["0", "LINE", "8", layer, "10", f"{x1:g}", "20", f"{y1:g}", "30", "0", "11", f"{x2:g}", "21", f"{y2:g}", "31", "0"]

    def rect(self, layer, b):
        x0, y0, x1, y1 = b
        for p, q in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
            self.line(layer, *p, *q)

    def circle(self, layer, cx, cy, r):
        self.e += ["0", "CIRCLE", "8", layer, "10", f"{cx:g}", "20", f"{cy:g}", "30", "0", "40", f"{r:g}"]

    def text(self, layer, x, y, h, s):
        self.e += ["0", "TEXT", "8", layer, "10", f"{x:g}", "20", f"{y:g}", "30", "0", "40", f"{h:g}", "1", u(s)]

    def dump(self):
        head = ["0", "SECTION", "2", "HEADER", "9", "$ACADVER", "1", "AC1009", "9", "$INSUNITS", "70", "4", "0", "ENDSEC",  # 4 = mm
                "0", "SECTION", "2", "TABLES",
                "0", "TABLE", "2", "LTYPE", "70", "2",
                "0", "LTYPE", "2", "CONTINUOUS", "70", "0", "3", "Solid", "72", "65", "73", "0", "40", "0",
                "0", "LTYPE", "2", "DASHED", "70", "0", "3", "Dashed", "72", "65", "73", "2", "40", "750", "49", "500", "49", "-250",
                "0", "ENDTAB", "0", "TABLE", "2", "LAYER", "70", str(len(LAYERS))]
        for name, color, lt in LAYERS:
            head += ["0", "LAYER", "2", name, "70", "0", "62", str(color), "6", lt]
        head += ["0", "ENDTAB", "0", "ENDSEC", "0", "SECTION", "2", "ENTITIES"]
        return "\n".join(head + self.e + ["0", "ENDSEC", "0", "EOF"]) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("layout")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    lay, eq, eq_path = load(a.layout)
    placed, unknown = boxes(lay, eq)
    site, t = lay["site"], lay.get("title", {})
    src = hashlib.sha256(Path(a.layout).read_bytes() + eq_path.read_bytes()).hexdigest()
    th = max(site["W_mm"], site["H_mm"]) / 80  # 글자 높이

    d = Dxf()
    d.rect("SITE", (0, 0, site["W_mm"], site["H_mm"]))
    d.line("DIM", 0, -th * 3, site["W_mm"], -th * 3)
    d.text("DIM", site["W_mm"] / 2, -th * 5, th, f'{site["W_mm"]:g}')
    d.line("DIM", -th * 3, 0, -th * 3, site["H_mm"])
    d.text("DIM", -th * 9, site["H_mm"] / 2, th, f'{site["H_mm"]:g}')
    for tag, b in placed.items():
        x0, y0, x1, y1 = b["fp"]
        if b["shape"] == "circle":
            d.circle("EQUIP", (x0 + x1) / 2, (y0 + y1) / 2, min(x1 - x0, y1 - y0) / 2)
        else:
            d.rect("EQUIP", b["fp"])
        if b["clr"]:
            d.rect("CLEAR", b["clr"])
        if b["pull"]:
            d.rect("PULL", b["pull"])
        d.text("TEXT", x0, y1 + th * 0.5, th, tag)
        d.text("DIM", x0, y0 - th * 1.5, th * 0.6, f"({x0:g}, {y0:g})  {x1 - x0:g}x{y1 - y0:g}")
    tx, ty = site["W_mm"] - th * 40, -th * 18
    d.rect("TITLE", (tx, ty, site["W_mm"], ty + th * 12))
    g = lambda k, d="-": t.get(k) or d  # null(미확인)은 '-' 로 찍는다
    rows = [g("project", ""), f'{g("title", "EQUIPMENT LAYOUT")}  DWG {g("dwg_no")}  REV {g("rev")}',
            f'UNIT mm  SCALE {g("scale")}  SRC {src[:12]}', "DRAWN: AI DRAFT (NOT REVIEWED)",
            "CHECKED: __________", "APPROVED: __________"]
    for i, r in enumerate(rows):
        d.text("TITLE", tx + th, ty + th * (10.3 - 1.9 * i), th * 0.8, r)

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "layout.dxf").write_text(d.dump(), encoding="ascii", newline="\n")

    # SVG 미리보기 (y 축 뒤집기)
    m = th * 20
    W, H = site["W_mm"] + 2 * m, site["H_mm"] + m + th * 22
    sc = 1200 / W
    X = lambda x: (x + m) * sc
    Y = lambda y: (site["H_mm"] + m * 0.5 - y) * sc
    def R(b, style):
        return f'<rect x="{X(b[0]):.1f}" y="{Y(b[3]):.1f}" width="{(b[2] - b[0]) * sc:.1f}" height="{(b[3] - b[1]) * sc:.1f}" {style}/>'
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="{H * sc:.0f}" font-family="sans-serif" font-size="12" data-src-sha256="{src}">',
         f'<rect width="1200" height="{H * sc:.0f}" fill="#fff"/>', R((0, 0, site["W_mm"], site["H_mm"]), 'fill="none" stroke="#888" stroke-width="2"')]
    for tag, b in placed.items():
        if b["clr"]:
            o.append(R(b["clr"], 'fill="none" stroke="#2a2" stroke-dasharray="6 4"'))
        if b["pull"]:
            o.append(R(b["pull"], 'fill="none" stroke="#c22" stroke-dasharray="6 4"'))
        fp = b["fp"]
        if b["shape"] == "circle":
            o.append(f'<circle cx="{X((fp[0] + fp[2]) / 2):.1f}" cy="{Y((fp[1] + fp[3]) / 2):.1f}" r="{min(fp[2] - fp[0], fp[3] - fp[1]) / 2 * sc:.1f}" fill="#dde8f5" stroke="#000"/>')
        else:
            o.append(R(fp, 'fill="#dde8f5" stroke="#000"'))
        o.append(f'<text x="{X(fp[0]):.1f}" y="{Y(fp[3]) - 4:.1f}" font-weight="bold">{escape(tag)} {escape(b["item"].get("label", ""))}</text>')
    o.append(f'<text x="{X(0):.1f}" y="{Y(0) + 20:.1f}">부지 {site["W_mm"]:g} × {site["H_mm"]:g} mm · 초록 점선 = 정비공간 · 빨강 점선 = 인출공간</text>')
    for i, r in enumerate(rows[:3] + ["작성: AI 초안 (검토 전)", "검토: __________", "승인: __________"]):
        o.append(f'<text x="{X(0):.1f}" y="{Y(0) + 44 + 18 * i:.1f}">{escape(r)}</text>')
    if unknown:
        o.append(f'<text x="{X(0):.1f}" y="{Y(0) + 44 + 18 * 6:.1f}" fill="#c00">미배치(미확인): {escape("; ".join(unknown))}</text>')
    o.append("</svg>\n")
    (out / "layout.svg").write_text("\n".join(o), encoding="utf-8", newline="\n")
    print(f"OK  {out / 'layout.dxf'}\nOK  {out / 'layout.svg'}")
    for x in unknown:
        print(f"[미확인] {x}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
