"""HMB 규칙 검사. exit 0 = PASS, 1 = FAIL. 미확인 항목은 FAIL이 아니라 목록으로 보고.

usage: python hmb_check.py <hmb.json> [--diagram <hmb.drawio>]
검사: 스키마 / 출처 없는 수치 / 노드별 질량·에너지 수지 / 액상 물 h-T 상식 / 다이어그램-원본 일치
"""
import argparse, hashlib, json, re, sys
from pathlib import Path

NUM = ["m", "T", "P", "h", "rho"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("hmb")
    ap.add_argument("--diagram")
    a = ap.parse_args()
    raw = Path(a.hmb).read_bytes()
    hmb = json.loads(raw)
    err, warn, unk, ok = [], [], [], []

    crit = hmb.get("criteria") or {}
    if not crit.get("source"):
        warn.append("criteria.source 없음 → 기본 허용오차(질량 0.1%, 에너지 0.5%) 사용. 설계기준서 근거 확인 필요")
    mtol = crit.get("mass_tol_pct", 0.1)
    etol = crit.get("energy_tol_pct", 0.5)

    nodes = {n["id"]: n for n in hmb.get("nodes", [])}
    if len(nodes) != len(hmb.get("nodes", [])):
        err.append("노드 id 중복")
    ids = [s["id"] for s in hmb.get("streams", [])]
    if len(set(ids)) != len(ids):
        err.append("스트림 id 중복")

    for s in hmb.get("streams", []):
        for end in ("from", "to"):
            if s.get(end) not in nodes:
                err.append(f'{s["id"]}: {end}={s.get(end)} 노드 없음')
        has_num = any(s.get(k) is not None for k in NUM)
        if has_num and not s.get("source"):
            err.append(f'{s["id"]}: 출처 없는 수치 → 값을 null(미확인)로 두거나 source 기재')
        for k in NUM:
            if s.get(k) is None:
                unk.append(f'{s["id"]}.{k}')
        if s.get("fluid") == "water" and s.get("phase") == "L" and None not in (s.get("h"), s.get("T")) and s["T"] > 5:
            dev = abs(s["h"] - 4.186 * s["T"]) / (4.186 * s["T"])
            if dev > 0.05:
                warn.append(f'{s["id"]}: 액상 물인데 h={s["h"]} 가 4.186·T={4.186 * s["T"]:.1f} 와 {dev:.0%} 차이 (단위·상 확인)')

    for nid, n in nodes.items():
        if n.get("type") == "boundary":
            continue
        ins = [s for s in hmb["streams"] if s["to"] == nid]
        outs = [s for s in hmb["streams"] if s["from"] == nid]
        if not ins or not outs:
            err.append(f"{nid}: 입력 또는 출력 스트림 없음")
            continue
        ms = [s.get("m") for s in ins + outs]
        if None in ms:
            unk.append(f"{nid}: 질량수지 계산 불가(m 미확인)")
            continue
        mi, mo = sum(s["m"] for s in ins), sum(s["m"] for s in outs)
        r = abs(mi - mo) / max(mi, mo, 1e-12) * 100
        line = f"{nid}: 질량 in {mi:.4f} / out {mo:.4f} kg/s, 차이 {r:.3f}% (허용 {mtol}%)"
        (err if r > mtol else ok).append(line)
        duty = n.get("duty_kW")
        if duty is None:
            unk.append(f"{nid}: duty_kW 미확인 → 에너지수지 계산 불가")
            continue
        if None in [s.get("h") for s in ins + outs]:
            unk.append(f"{nid}: 에너지수지 계산 불가(h 미확인)")
            continue
        ei = sum(s["m"] * s["h"] for s in ins) + duty
        eo = sum(s["m"] * s["h"] for s in outs)
        r = abs(ei - eo) / max(abs(ei), abs(eo), 1e-12) * 100
        line = f"{nid}: 에너지 in+Q {ei:.1f} / out {eo:.1f} kW, 차이 {r:.3f}% (허용 {etol}%)"
        (err if r > etol else ok).append(line)

    if a.diagram:
        txt = Path(a.diagram).read_text(encoding="utf-8")
        m = re.search(r'hmb_sha256="([0-9a-f]+)"', txt)
        if not m or m.group(1) != hashlib.sha256(raw).hexdigest():
            err.append("다이어그램이 현재 hmb.json 으로 생성되지 않음 → hmb_build.py 재실행")
        for sid in ids:
            if f'id="s-{sid}"' not in txt:
                err.append(f"다이어그램에 스트림 {sid} 없음")

    print("# HMB 규칙 검사")
    for title, items in (("FAIL", err), ("WARN", warn), ("미확인", unk), ("OK", ok)):
        for i in items:
            print(f"[{title}] {i}")
    print(f"\n결과: {'FAIL' if err else 'PASS'}  (FAIL {len(err)}, WARN {len(warn)}, 미확인 {len(unk)})")
    sys.exit(1 if err else 0)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
