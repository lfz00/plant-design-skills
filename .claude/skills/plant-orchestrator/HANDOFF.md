# md 트리거 인계 규약

에이전트는 서로를 부르지 않는다. 크론이 5분마다 각 에이전트의 `cron_tick.py` 를 돌리고, 그 에이전트 앞으로 온 md 트리거가 있으면 해당 스킬을 헤드리스 Claude 로 실행한다. 결과는 다음 md 트리거로만 알린다.

## 경로 (허용된 것만)

```
human ──task──▶ orchestrator ──task / rework──▶ hmb | system | layout
                orchestrator ◀──review / stale / blocked── hmb | system | layout
human ◀──package / escalate── orchestrator
```

단일 에이전트 실행은 예외로 `human ─task─▶ 단계 ─review/stale/blocked─▶ human` 을 허용한다(총괄·레드팀을 거치지 않는 초안).

단계 에이전트끼리는 직접 보내지 않는다. 다음 단계로 넘길지는 총괄이 게이트와 레드팀을 거쳐 정한다. 금지 경로는 `handoff.py emit` 이 거부한다.

| kind | 보내는 쪽 → 받는 쪽 | 뜻 |
|---|---|---|
| `task` | human → orchestrator | 브리프. 입력 문서를 `input:` 으로 건다 |
| `task` | orchestrator → 단계 | 라운드 1 작업 지시. 상류 산출물을 `input:` 으로 건다 |
| `rework` | orchestrator → 단계 | 수용 결함만 고치라는 지시. 본문에 결함 표 |
| `review` | 단계 → orchestrator | 산출물 완성. 산출물을 `input:` 으로 건다. 본문에 완료 보고 |
| `stale` | 단계 → orchestrator | 받은 트리거의 입력이 그 뒤에 바뀌어 처리하지 않음 (자동) |
| `blocked` | 단계 → orchestrator | 실행 실패 (자동, 로그 꼬리 포함) |
| `package` | orchestrator → human | 검토 패키지 완성 |
| `escalate` | orchestrator → human | 라운드 상한·재발 결함·기준 변경 필요 |

## 파일

`W/_handoff/<id>_<from>__<to>__<kind>.md`

```
---
id: 0007
from: orchestrator
to: system
kind: task
created: 2026-10-28T09:40:00+09:00
stage: SYSTEM
round: 1
reply_to: 0006
input: hmb/hmb.json 7f3c…(sha256)
input: system/calc_spec.json 91ab…
---
(본문: 사람이 읽는 지시·결함 표·완료 보고)
```

- 쓰기는 `handoff.py emit` 으로만 한다. 손으로 만든 md 는 번호·해시가 틀려 무시되거나 낡은 것으로 처리된다.
- `input:` 의 sha256 은 보낼 때 잰다. 받는 쪽 `poll` 이 다시 재서 하나라도 다르면 처리하지 않고 `stale` 로 돌려보낸다. 상류가 바뀌면 하류 지시가 자동으로 무효가 된다.

## 실행 한 번 (크론 틱)

1. `poll`: 잠금(`.lock-<agent>`)이 있으면 건너뜀(90분 지나면 만료). 원장에 끝난 기록이 없는 내 앞 트리거를 번호순으로 하나 집어 잠그고 `claimed` 기록.
2. 헤드리스 Claude 가 스킬의 "트리거 실행" 절을 수행하고 결과 md 를 `emit` 한다.
3. `cron_tick.py` 가 종료 코드로 `done` / `failed` 를 원장에 쓰고 잠금을 푼다. 실패면 `blocked` 를 총괄에게 자동 발신.

같은 트리거는 두 번 실행되지 않는다. 다시 시키려면 총괄이 새 `task`/`rework` 를 보낸다.

## 명령

```bash
python SK/plant-orchestrator/scripts/handoff.py emit --work W --from hmb --to orchestrator --kind review --stage HMB --round 1 --reply-to 0002 --input hmb/hmb.json --input hmb/hmb.drawio --body W/hmb/report.md
python SK/plant-orchestrator/scripts/handoff.py status --work W
python SK/plant-orchestrator/cron/cron_tick.py --work W --agent hmb --dry-run
```

## 크론 등록

- Windows: `powershell -ExecutionPolicy Bypass -File SK/plant-orchestrator/cron/register-windows.ps1 -Work <W 절대경로> -DryRun` → 작업 스케줄러에 `datum-orchestrator/hmb/system/layout` 4개(5분 주기, 1분씩 엇갈림). 처음에는 `-DryRun` 으로 등록해 `W/_handoff/cron.log` 를 보고, 확인 후 `-DryRun` 없이 다시 등록한다. 해제는 `-Remove`.
- macOS/Linux: `cron/crontab.txt` 를 `crontab -e` 에 붙여 넣는다.
- 실행 명령·주기·타임아웃은 `cron/cron.json` 한 곳에서 바꾼다. 헤드리스 실행은 권한 질문에 답할 수 없으므로 `--allowedTools` 를 프로젝트에 맞게 조정한다.
