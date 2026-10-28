"""md 트리거 인계 (규칙 단계). 에이전트끼리는 서로를 부르지 않고 W/_handoff/ 의 md 파일만 주고받는다.

usage:
  handoff.py emit   --work W --from hmb --to orchestrator --kind review [--stage HMB] [--round 1]
                    [--reply-to 0002] [--input hmb/hmb.json ...] [--body report.md]
  handoff.py poll   --work W --agent system     # exit 0 트리거 경로 출력 | 3 없음 | 5 잠금 중
  handoff.py ack    --work W --agent system --id 0003 --result done|failed
  handoff.py status --work W                    # 인계 타임라인

트리거 파일: W/_handoff/<id>_<from>__<to>__<kind>.md  (머리말 key: value, 입력은 'input: <경로> <sha256>')
원장:       W/_handoff/ledger.jsonl   (claimed / done / failed / stale / lock_expired)
잠금:       W/_handoff/.lock-<agent>  (같은 에이전트 크론이 겹쳐 돌지 않게)
"""
import argparse, datetime, hashlib, json, re, sys
from pathlib import Path

AGENTS = ["human", "orchestrator", "hmb", "system", "layout"]
STAGES = ["hmb", "system", "layout"]
# 허용 경로. 단계 에이전트끼리는 직접 보내지 않는다(라우팅은 총괄만).
ROUTES = {("human", "orchestrator"): {"task"}, ("orchestrator", "human"): {"package", "escalate"}}
for s in STAGES:
    ROUTES[("orchestrator", s)] = {"task", "rework"}
    ROUTES[(s, "orchestrator")] = {"review", "stale", "blocked"}
    ROUTES[("human", s)] = {"task"}                       # 단일 에이전트 실행: 사람이 단계 하나만 시킴
    ROUTES[(s, "human")] = {"review", "stale", "blocked"}  # 그 결과는 사람에게 바로 돌아감
ROUTES[("orchestrator", "orchestrator")] = {"stale"}  # 총괄이 받은 트리거가 낡았을 때 자기 기록용
TERMINAL = {"done", "failed", "stale"}
NAME = re.compile(r"^(\d{4})_([a-z]+)__([a-z]+)__([a-z]+)\.md$")
LOCK_TTL_MIN = 90


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def hdir(work):
    d = Path(work) / "_handoff"
    d.mkdir(parents=True, exist_ok=True)
    return d


def ledger(work):
    p = hdir(work) / "ledger.jsonl"
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p.exists() else []


def log(work, **rec):
    with open(hdir(work) / "ledger.jsonl", "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps({"time": now(), **rec}, ensure_ascii=False) + "\n")


def parse(path):
    """머리말(--- ... ---)만 읽는다. 본문은 사람이 읽는 부분."""
    meta, inputs = {}, []
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    if not lines or lines[0] != "---":
        raise ValueError(f"{path}: 머리말 없음")
    for line in lines[1:]:
        if line == "---":
            break
        k, _, v = line.partition(":")
        k, v = k.strip(), v.strip()
        if k == "input":
            p, _, h = v.rpartition(" ")
            inputs.append((p, h))
        elif k:
            meta[k] = v
    meta["inputs"] = inputs
    return meta


def triggers(work):
    out = []
    for p in sorted(hdir(work).glob("*.md")):
        m = NAME.match(p.name)
        if m:
            out.append((m.group(1), m.group(2), m.group(3), m.group(4), p))
    return out


def emit(a):
    if (a.frm, a.to) not in ROUTES or a.kind not in ROUTES[(a.frm, a.to)]:
        sys.exit(f"허용되지 않은 인계: {a.frm} → {a.to} ({a.kind}). 허용: {sorted(ROUTES.get((a.frm, a.to), []))}")
    work = Path(a.work)
    nid = f"{max([int(t[0]) for t in triggers(work)] or [0]) + 1:04d}"
    head = ["---", f"id: {nid}", f"from: {a.frm}", f"to: {a.to}", f"kind: {a.kind}", f"created: {now()}"]
    for k in ("stage", "round", "reply_to"):
        if getattr(a, k):
            head.append(f"{k}: {getattr(a, k)}")
    for rel in a.input or []:
        p = work / rel
        if not p.is_file():
            sys.exit(f"입력 파일 없음: {p}")
        head.append(f"input: {Path(rel).as_posix()} {sha(p)}")
    body = Path(a.body).read_text(encoding="utf-8") if a.body else ""
    path = hdir(work) / f"{nid}_{a.frm}__{a.to}__{a.kind}.md"
    path.write_text("\n".join(head + ["---", "", body.strip(), ""]), encoding="utf-8", newline="\n")
    return path  # 출력은 CLI 에서만: poll 의 stdout(트리거 경로)에 섞이지 않게


def poll(a):
    work, agent = Path(a.work), a.agent
    lock = hdir(work) / f".lock-{agent}"
    if lock.exists():
        age = (datetime.datetime.now().timestamp() - lock.stat().st_mtime) / 60
        if age < LOCK_TTL_MIN:
            print(f"잠금 중: {lock.read_text(encoding='utf-8').strip()} ({age:.0f}분 경과)")
            return 5
        log(work, agent=agent, id=lock.read_text(encoding="utf-8").split()[0], event="lock_expired")
        lock.unlink()
    closed = {r["id"] for r in ledger(work) if r.get("event") in TERMINAL}
    for tid, frm, to, kind, p in triggers(work):
        if to != agent or tid in closed:
            continue
        meta = parse(p)
        bad = [f"{rel}: 기록 {h[:12]} / 현재 {sha(work / rel)[:12] if (work / rel).is_file() else '없음'}"
               for rel, h in meta["inputs"] if not (work / rel).is_file() or sha(work / rel) != h]
        if bad:
            log(work, agent=agent, id=tid, event="stale", detail=bad)
            body = hdir(work) / f".stale-{tid}.md"
            body.write_text(f"트리거 {p.name} 의 입력이 그 뒤에 바뀌었습니다. 처리하지 않았습니다.\n\n" + "\n".join(f"- {b}" for b in bad), encoding="utf-8")
            to_back = "orchestrator"
            if (agent, to_back) in ROUTES:
                emit(argparse.Namespace(work=work, frm=agent, to=to_back, kind="stale", stage=meta.get("stage"),
                                        round=meta.get("round"), reply_to=tid, input=None, body=str(body)))
            body.unlink()
            print(f"낡은 트리거 {p.name} → stale 처리", file=sys.stderr)
            continue
        lock.write_text(f"{tid} {now()}", encoding="utf-8")
        log(work, agent=agent, id=tid, event="claimed")
        print(p)
        return 0
    return 3


def ack(a):
    work = Path(a.work)
    log(work, agent=a.agent, id=a.id, event=a.result)
    lock = hdir(work) / f".lock-{a.agent}"
    if lock.exists() and lock.read_text(encoding="utf-8").split()[0] == a.id:
        lock.unlink()
    print(f"{a.id} {a.result}")
    return 0


def status(a):
    work = Path(a.work)
    last = {}
    for r in ledger(work):
        last[r["id"]] = r["event"]
    print(f"{'id':<5} {'from':<13} {'to':<13} {'kind':<9} {'상태'}")
    for tid, frm, to, kind, _ in triggers(work):
        print(f"{tid:<5} {frm:<13} {to:<13} {kind:<9} {last.get(tid, 'waiting')}")
    return 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("emit")
    e.add_argument("--work", required=True)
    e.add_argument("--from", dest="frm", required=True, choices=AGENTS)
    e.add_argument("--to", required=True, choices=AGENTS)
    e.add_argument("--kind", required=True)
    e.add_argument("--stage")
    e.add_argument("--round")
    e.add_argument("--reply-to", dest="reply_to")
    e.add_argument("--input", action="append")
    e.add_argument("--body")
    for name in ("poll", "ack"):
        p = sub.add_parser(name)
        p.add_argument("--work", required=True)
        p.add_argument("--agent", required=True, choices=AGENTS)
        if name == "ack":
            p.add_argument("--id", required=True)
            p.add_argument("--result", required=True, choices=["done", "failed"])
    s = sub.add_parser("status")
    s.add_argument("--work", required=True)
    a = ap.parse_args()
    r = {"emit": lambda x: (print(emit(x)), 0)[1], "poll": poll, "ack": ack, "status": status}[a.cmd](a)
    sys.exit(r)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main()
