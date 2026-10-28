"""layout.json + equipment.json -> 배치 사각형. build 와 check 가 같은 기하를 쓰도록 한 곳에 둔다."""
import json
from pathlib import Path


def load(layout_path):
    lp = Path(layout_path)
    lay = json.loads(lp.read_text(encoding="utf-8"))
    eq_path = (lp.parent / lay["equipment"]).resolve()
    eq = json.loads(eq_path.read_text(encoding="utf-8"))
    return lay, eq, eq_path


def boxes(lay, eq):
    """반환: (placed, unknown). placed = tag -> dict(fp, clr, pull, shape, item). 사각형은 (x0, y0, x1, y1) mm."""
    items = {i["tag"]: i for i in eq["items"] if i.get("layout")}
    default_clr = (lay.get("rules") or {}).get("default_clearance_mm")
    placed, unknown = {}, []
    for p in lay["place"]:
        it = items.get(p["tag"])
        if it is None:
            unknown.append(f'{p["tag"]}: equipment.json 에 없는 태그')
            continue
        fp = it.get("footprint")
        if not fp or fp.get("L_mm") is None or fp.get("W_mm") is None:
            unknown.append(f'{p["tag"]}: footprint 미확인 → 배치하지 않음')
            continue
        L, W = (fp["L_mm"], fp["W_mm"]) if p.get("rot", 0) in (0, 180) else (fp["W_mm"], fp["L_mm"])
        x0, y0 = p["x_mm"], p["y_mm"]
        box = (x0, y0, x0 + L, y0 + W)
        c = it.get("clearance_mm", default_clr)
        clr = None if c is None else (x0 - c, y0 - c, x0 + L + c, y0 + W + c)
        pull = None
        if it.get("pull_space_mm"):
            ps = it["pull_space_mm"]
            pull = (x0 + L, y0, x0 + L + ps, y0 + W) if p.get("rot", 0) in (0, 180) else (x0, y0 + W, x0 + L, y0 + W + ps)
        placed[p["tag"]] = {"fp": box, "clr": clr, "clr_mm": c, "pull": pull, "shape": fp.get("shape", "rect"), "item": it}
    return placed, unknown


def overlap(a, b):
    """면적이 있는 겹침만 True (변이 닿는 것은 허용)."""
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def inside(a, site):
    return a[0] >= 0 and a[1] >= 0 and a[2] <= site["W_mm"] and a[3] <= site["H_mm"]
