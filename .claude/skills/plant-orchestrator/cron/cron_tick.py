"""크론 한 번 = 이 스크립트 한 번. 내 앞으로 온 md 트리거가 있으면 해당 스킬을 헤드리스 Claude 로 실행한다.

usage: python cron_tick.py --work <W> --agent <orchestrator|hmb|system|layout> [--dry-run]
  --dry-run  실행할 명령만 출력하고 트리거를 소비하지 않는다(잠금 해제).
종료 코드: 0 실행함 · 3 트리거 없음 · 5 잠금 중 · 1 실행 실패
"""
import argparse, json, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import handoff  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--agent", required=True, choices=["orchestrator", "hmb", "system", "layout"])
    ap.add_argument("--config", default=str(HERE / "cron.json"))
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    cfg = json.loads(Path(a.config).read_text(encoding="utf-8"))
    work = Path(a.work).resolve()
    logf = handoff.hdir(work) / "cron.log"

    def say(msg):
        line = f"{handoff.now()} [{a.agent}] {msg}"
        print(line)
        with open(logf, "a", encoding="utf-8", newline="\n") as f:
            f.write(line + "\n")

    import io, contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = handoff.poll(argparse.Namespace(work=work, agent=a.agent))
    if rc != 0:
        say({3: "트리거 없음", 5: "잠금 중 — 이전 실행이 끝나지 않음"}.get(rc, f"poll {rc}"))
        sys.exit(rc)
    trigger = Path(buf.getvalue().strip())
    tid = trigger.name[:4]
    prompt = cfg["prompt"].format(skill=cfg["agents"][a.agent]["skill"], trigger=trigger.as_posix(), work=work.as_posix())
    cmd = [c.replace("{prompt}", prompt).replace("{work}", work.as_posix()) for c in cfg["command"]]

    if a.dry_run:
        say(f"DRY-RUN {trigger.name} → {cmd}")
        (handoff.hdir(work) / f".lock-{a.agent}").unlink()
        handoff.log(work, agent=a.agent, id=tid, event="dry_run")
        sys.exit(0)

    say(f"실행 {trigger.name}")
    try:
        r = subprocess.run(cmd, cwd=work, capture_output=True, text=True, encoding="utf-8", timeout=cfg["timeout_min"] * 60)
        ok, tail = r.returncode == 0, (r.stdout + r.stderr)[-2000:]
    except (OSError, subprocess.TimeoutExpired) as e:
        ok, tail = False, str(e)
    (handoff.hdir(work) / f"run-{tid}-{a.agent}.log").write_text(tail, encoding="utf-8")
    handoff.ack(argparse.Namespace(work=work, agent=a.agent, id=tid, result="done" if ok else "failed"))
    if not ok and a.agent != "orchestrator":
        body = handoff.hdir(work) / f".blocked-{tid}.md"
        body.write_text(f"트리거 {trigger.name} 처리 중 실행이 실패했습니다.\n\n```\n{tail[-800:]}\n```\n", encoding="utf-8")
        handoff.emit(argparse.Namespace(work=work, frm=a.agent, to="orchestrator", kind="blocked", stage=None, round=None,
                                        reply_to=tid, input=None, body=str(body)))
        body.unlink()
    say(f"{'완료' if ok else '실패'} {trigger.name}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
