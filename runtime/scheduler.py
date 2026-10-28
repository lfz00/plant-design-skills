"""서버 안의 크론. 에이전트마다 스레드 하나가 TICK 초마다 모든 프로젝트의 _handoff/ 를 poll 하고,
자기 앞으로 온 md 트리거가 있으면 처리한다. 규약(잠금·원장·stale)은 handoff.py 그대로라 OS 크론(cron_tick.py)과 섞어 써도 된다.
"""
import argparse, threading, time, traceback
from pathlib import Path

from . import agents, llm
from .agents import handoff, log

AGENTS = ["orchestrator", "hmb", "system", "layout"]


class Scheduler:
    def __init__(self, work_root, tick=10):
        self.root = Path(work_root)
        self.tick = tick
        self.running = False
        self.busy = {a: None for a in AGENTS}   # agent -> (project, trigger 이름, 시작 시각)
        self.last = {a: None for a in AGENTS}   # agent -> (시각, 결과)
        self._stop = threading.Event()
        self._threads = []

    def projects(self):
        return sorted(p for p in self.root.glob("*") if p.is_dir() and (p / "_handoff").is_dir())

    def start(self):
        if self.running:
            return
        self.running = True
        self._stop.clear()
        self._threads = [threading.Thread(target=self._loop, args=(a,), daemon=True, name=f"cron-{a}") for a in AGENTS]
        for t in self._threads:
            t.start()

    def stop(self):
        self.running = False
        self._stop.set()

    def _loop(self, agent):
        offset = AGENTS.index(agent) * min(2, self.tick / 4)  # OS 크론처럼 조금씩 엇갈림
        self._stop.wait(offset)
        while not self._stop.is_set():
            for w in self.projects():
                try:
                    self.tick_once(agent, w)
                except Exception:
                    pass
            self._stop.wait(self.tick)

    def tick_once(self, agent, work):
        if not llm.key() and not llm.os.environ.get("DATUM_LLM_FIXTURES"):
            return 3  # 키가 없으면 트리거를 소비하지 않고 기다린다 (키를 넣으면 그대로 이어서 처리)
        import contextlib, io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = handoff.poll(argparse.Namespace(work=work, agent=agent))
        if rc != 0:
            return rc
        trigger = Path(buf.getvalue().strip())
        tid = trigger.name[:4]
        self.busy[agent] = (work.name, trigger.name, time.time())
        log(work, agent, f"실행 {trigger.name}")
        agents.pevent(work, agent=agent, phase="claim", kind="md", name=trigger.name, detail="크론 틱에서 트리거를 집었습니다")
        ok, err = True, ""
        try:
            if agent == "orchestrator":
                agents.run_orchestrator(work, trigger)
            else:
                agents.run_stage(agent, work, trigger)
        except Exception as e:
            ok, err = False, llm.redact(f"{type(e).__name__}: {e}")
            (work / "_handoff" / f"run-{tid}-{agent}.log").write_text(llm.redact(traceback.format_exc()), encoding="utf-8")
        handoff.ack(argparse.Namespace(work=work, agent=agent, id=tid, result="done" if ok else "failed"))
        if not ok:
            meta = handoff.parse(trigger)
            to = "human" if agent == "orchestrator" or meta.get("from") == "human" else "orchestrator"
            kind = "escalate" if agent == "orchestrator" else "blocked"
            frm = "orchestrator" if agent == "orchestrator" else agent
            agents.emit(work, frm, to, kind, f"트리거 {trigger.name} 처리 실패.\n\n```\n{err}\n```\n", reply_to=tid)
        log(work, agent, f"{'완료' if ok else '실패'} {trigger.name}" + (f" · {err}" if err else ""))
        agents.pevent(work, agent=agent, phase="done" if ok else "failed", kind="md", name=trigger.name,
                      sec=round(time.time() - self.busy[agent][2], 1), detail=err[:300])
        self.busy[agent] = None
        self.last[agent] = (time.time(), "done" if ok else f"failed: {err[:200]}")
        return 0 if ok else 1

    def state(self):
        now = time.time()
        return {"running": self.running, "tick": self.tick, "agents": {
            a: {"busy": None if not self.busy[a] else {"project": self.busy[a][0], "trigger": self.busy[a][1], "sec": int(now - self.busy[a][2])},
                "last": None if not self.last[a] else {"ago": int(now - self.last[a][0]), "result": self.last[a][1]}} for a in AGENTS}}
