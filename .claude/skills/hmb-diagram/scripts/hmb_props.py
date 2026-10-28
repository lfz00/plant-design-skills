"""물성 채우기 (규칙 단계): 물/증기 스트림의 h, rho 를 CoolProp IF97 로 계산해 hmb.json 에 쓴다.

usage: python hmb_props.py <hmb.json> [--derive-duty]
- fluid == "water" 인 스트림만. phase: L / V 는 (T, P), sat_L / sat_V 는 (P, 건도 0/1) 로 계산하고 sat 이면 T 도 채운다.
- T 또는 P 가 null 이면 h, rho 도 null (미확인) 로 둔다.
- --derive-duty: duty_kW 가 null 인 비경계 노드를 에너지수지(Σout m·h − Σin m·h)로 채우고 duty_source 에 그 사실을 적는다.
  type 이 hx 인 노드는 내부 교환이므로 0. 산출한 노드는 수지 검사가 정의상 맞으므로 근거는 질량수지·스트림 값에 있다.
"""
import argparse, json, sys
from pathlib import Path

try:
    import CoolProp
    from CoolProp.CoolProp import PropsSI
except ImportError:
    sys.exit("CoolProp 이 없습니다: python -m pip install CoolProp")

TAG = f"CoolProp {CoolProp.__version__} IF97"


def fill(s):
    if s.get("fluid") != "water":
        return None
    ph, T, P = s.get("phase"), s.get("T"), s.get("P")
    if P is None:
        return "P 미확인"
    Pa = P * 1e5
    if ph in ("sat_L", "sat_V"):
        q = 0 if ph == "sat_L" else 1
        s["T"] = round(PropsSI("T", "P", Pa, "Q", q, "IF97::Water") - 273.15, 2)
        s["h"] = round(PropsSI("H", "P", Pa, "Q", q, "IF97::Water") / 1e3, 2)
        s["rho"] = round(PropsSI("D", "P", Pa, "Q", q, "IF97::Water"), 3)
        basis = f"P={P} bar(a), 건도 {q}"
    elif ph in ("L", "V"):
        if T is None:
            return "T 미확인"
        s["h"] = round(PropsSI("H", "T", T + 273.15, "P", Pa, "IF97::Water") / 1e3, 2)
        s["rho"] = round(PropsSI("D", "T", T + 273.15, "P", Pa, "IF97::Water"), 3)
        basis = f"T={T} °C, P={P} bar(a)"
    else:
        return f"phase '{ph}' 는 L/V/sat_L/sat_V 가 아님"
    src = (s.get("source") or "").split(" | h·rho:")[0]
    s["source"] = f"{src} | h·rho: {TAG} ({basis})".strip(" |")
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("hmb")
    ap.add_argument("--derive-duty", action="store_true")
    a = ap.parse_args()
    p = Path(a.hmb)
    h = json.loads(p.read_text(encoding="utf-8"))
    for s in h["streams"]:
        why = fill(s)
        if why:
            s["h"], s["rho"] = None, None
            print(f"[미확인] {s['id']}: {why}")
        elif s.get("fluid") == "water":
            print(f"[OK] {s['id']}: h={s['h']} kJ/kg, rho={s['rho']} kg/m³")
    if a.derive_duty:
        for n in h["nodes"]:
            if n.get("type") == "boundary" or n.get("duty_kW") is not None:
                continue
            if n.get("type") == "hx":
                n["duty_kW"], n["duty_source"] = 0, "열교환기 내부 교환(정의)"
                continue
            ins = [s for s in h["streams"] if s["to"] == n["id"]]
            outs = [s for s in h["streams"] if s["from"] == n["id"]]
            vals = [(s.get("m"), s.get("h")) for s in ins + outs]
            if any(v is None for pair in vals for v in pair):
                print(f"[미확인] {n['id']}: duty 산출 불가(m 또는 h 미확인)")
                continue
            n["duty_kW"] = round(sum(s["m"] * s["h"] for s in outs) - sum(s["m"] * s["h"] for s in ins), 2)
            n["duty_source"] = "에너지수지로 산출 (hmb_props.py --derive-duty)"
            print(f"[산출] {n['id']}: duty={n['duty_kW']} kW")
    p.write_text(json.dumps(h, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
