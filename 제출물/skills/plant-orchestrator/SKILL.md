---
name: plant-orchestrator
description: 플랜트 기본설계 3단계(HMB → 시스템 계산서 → Layout 도면)를 서브에이전트 블루팀/레드팀 루프로 지휘·감독해 사람 검토 패키지까지 만든다. Use when 사용자가 설계 패키지 전체를 요청하거나, hmb-diagram·system-calc·layout-drawing 을 이어서 돌리고 품질 감독이 필요할 때.
---

# 플랜트 설계 오케스트레이터

너는 감독이다. 산출물은 블루가 만들고, 레드가 공격하고, 게이트 스크립트가 PASS/FAIL 을 정하고, 너는 결함을 판정하고 다음 지시를 낸다. 산출물 파일은 블루만 쓴다.

| 역할 | 누구 | 권한 |
|---|---|---|
| 감독 | 너 (메인 세션) | 지시·게이트 실행·판정·로그. 산출물 쓰기 없음 |
| 블루 | `plant-blue` 서브에이전트 | 단계 스킬 실행, 산출물 쓰기 |
| 레드 | `plant-red` 서브에이전트, 매 라운드 새 컨텍스트 | 읽기·스크립트 실행. 결함 보고만 |
| 게이트 | `*_check.py`, `same_twice.py`, `integrity.py` | PASS/FAIL 결정. 감독도 뒤집지 못함 |
| 사람 | 검토자·승인자 | 최종 승인 |

루프 절차·프롬프트 양식: [LOOP.md](../../../.claude/skills/plant-orchestrator/LOOP.md) · 공격 목록: [RED-TEAM.md](../../../.claude/skills/plant-orchestrator/RED-TEAM.md) · md 트리거 규약: [HANDOFF.md](../../../.claude/skills/plant-orchestrator/HANDOFF.md) · 기획: [기획서.md](../../../.claude/skills/plant-orchestrator/기획서.md)

아래에서 `SK` = `.claude/skills`, `W` = `work/<project>`.

## 처음 따라 하기

예시 문서(가짜 데이터)로 한 바퀴 돌려 본다.

1. 새 프로젝트 폴더에 예시 입력을 넣는다: `runtime/samples/feedwater/*.md` → `W/input/`.
2. 돌린다. 플랫폼: `start_platform.bat` → 프로젝트를 만들 때 "예시 문서 넣기" → 설계 총괄에게 업무 전달. 세션: `/plant-orchestrator` 를 부르고 `W` 를 알려 준다.
3. 끝나면 `W/_harness/review_package.md` 와 `loop_log.md` 가 생긴다. 사람이 "미확인"·"경고"·"레드팀 결함" 절부터 보고 원본과 대조해 서명한다.

상태: 플랫폼 경로는 확인함, 세션 모드의 서브에이전트 전체 루프는 미확인.

## 운영 모드

- **크론 모드 (기본)**: 에이전트 4개가 각자 크론으로 돈다. 블루는 서브에이전트가 아니라 `task`/`rework` md 를 받은 단계 스킬이다. 너는 크론이 깨울 때마다 받은 md 하나만 처리하고 다음 md 를 보낸 뒤 끝낸다. 아래 "트리거 실행"을 따른다.
- **세션 모드**: 사용자가 대화 중에 직접 돌려 달라고 할 때. 0~5단계를 한 세션에서 차례로 하고, 블루는 `plant-blue` 서브에이전트로 띄운다.

## 트리거 실행 (크론 모드)

트리거 md 머리말의 `kind` 로 갈라진다. 처리 하나가 끝나면 `handoff.py emit` 으로 다음 md 를 보내고 멈춘다.

| 받은 것 | 할 일 | 보낼 것 |
|---|---|---|
| human `task` | 0단계(잠금 제외 준비), 1단계 브리프. 입력 문서로 답할 수 없는 것만 `escalate` 로 묻는다 | `task` → hmb (input: 입력 문서) |
| 단계 `review` | [LOOP.md](../../../.claude/skills/plant-orchestrator/LOOP.md) 의 G → R → J | ACCEPT: 다음 단계 `task` (input: 방금 산출물) · 마지막 단계면 3~5단계 후 `package` → human · 계속: `rework` → 같은 단계 (본문: 수용 결함 표, round+1) · ESCALATE: `escalate` → human |
| 단계 `stale` | 상류가 바뀐 것이다. 최신 상류로 같은 단계 `task` 를 다시 보낸다 | `task` |
| 단계 `blocked` | 로그 꼬리를 읽는다. 환경 문제(도구 없음·권한)면 사람에게, 입력 문제면 고친 지시로 다시 | `escalate` 또는 `task` |

완료 기준: 받은 트리거마다 보낸 md 하나와 `loop_log.md` 한 블록. `python SK/plant-orchestrator/scripts/handoff.py status --work W` 로 확인한다.

## 0. 준비

1. 기반 레이어 상태를 확인한다. 없는 것은 사용자에게 설치 여부를 묻고 설치한다:
   ```bash
   npx skills list
   npx skills add agents365-ai/drawio-skill --skill drawio-skill -a claude-code -y
   npx skills add anthropics/skills --skill xlsx -a claude-code -y
   npx skills add earthtojake/text-to-cad --skill dxf -a claude-code -y
   npx skills add cathrynlavery/diagram-design --skill diagram-design -a claude-code -y
   ```
   새로 설치한 SKILL.md 는 읽어서 무엇을 실행하는지 확인한다. 설치 기록은 프로젝트 루트 `skills-lock.json` 에 남는다. `drawio-skill` 은 자동 호출이 꺼져 있어(`disable-model-invocation`) 단계 스킬이 경로로 읽는다. `diagram-design` 은 성과품 html 검사(`scripts/self_check.py`)에 쓴다. 이후 각 단계 스킬의 0단계가 도구(draw.io CLI, LibreOffice, cadgen)를 확인한다.
2. `.claude/agents/plant-blue.md`, `plant-red.md` 가 없으면 `SK/plant-orchestrator/agents/` 에서 복사하고, 세션을 다시 시작해야 인식된다고 사용자에게 알린다.
3. `W/{input,hmb,system,layout,_harness}` 를 만든다.
4. 게이트 원본을 잠근다:
   ```bash
   python SK/plant-orchestrator/scripts/integrity.py snap W/_harness/locked.json SK/hmb-diagram/scripts SK/system-calc/scripts SK/layout-drawing/scripts SK/plant-orchestrator/scripts SK/drawio-skill SK/xlsx SK/dxf skills-lock.json W/input golden
   ```
   기반 레이어도 잠근다. 블루가 기반 스킬의 검증 스크립트를 고쳐 통과하는 길을 막는다.
   (`golden` 이 없으면 빼고 잠근다.)

5. 크론 모드면 [HANDOFF.md](../../../.claude/skills/plant-orchestrator/HANDOFF.md) "크론 등록"대로 4개 작업을 `-DryRun` 으로 먼저 등록하고, 사용자가 `cron.log` 를 확인한 뒤 실제 실행으로 바꾼다. 등록·해제는 사용자 동의를 받고 한다.

완료 기준: 레이어 4종 상태, 에이전트 2종 존재, `locked.json` 기록, (크론 모드) 작업 4개 등록 상태.

## 1. 브리프

사용자에게 grill 한다: 한 번에 질문 하나, 추천 답을 붙여서. 범위, 운전 케이스, 입력 파일, 검토자·승인자, 과거 정답 사례(golden) 유무. 답은 `W/_harness/brief.md` 에 단계별 완료 기준과 함께 적는다. 입력 문서에서 찾을 수 있는 것은 묻지 않고 찾는다.

완료 기준: `brief.md` 의 모든 칸이 값이거나 `미확인`.

## 2. 단계 루프

HMB → SYSTEM → LAYOUT 순서로, 단계마다 [LOOP.md](../../../.claude/skills/plant-orchestrator/LOOP.md) 를 그대로 돈다. 앞 단계가 ACCEPT 된 뒤에 다음 단계를 시작한다. ESCALATE 가 나면 그 단계에서 멈추고 사용자에게 열린 결함을 보여 준다.

완료 기준: 세 단계 모두 `W/_harness/loop_log.md` 에 ACCEPT 판정과 근거가 있다.

## 3. 단계 간 정합성

최종 파일로 다시 돌린다:
```bash
python SK/hmb-diagram/scripts/hmb_check.py W/hmb/hmb.json --diagram W/hmb/hmb.drawio
python SK/system-calc/scripts/calc_check.py W/system/calc_spec.json W/hmb/hmb.json W/system
python SK/layout-drawing/scripts/layout_check.py W/layout/layout.json --dxf W/layout/layout.dxf
python SK/plant-orchestrator/scripts/integrity.py diff W/_harness/locked.json
```
상류가 바뀌면 하류는 무효다. `hmb.json` 이 바뀌었으면 SYSTEM·LAYOUT 루프를 다시 돈다(calc_check 의 "산출물이 현재 입력으로 생성되지 않음"이 이것을 잡는다).

완료 기준: 네 명령 모두 exit 0.

## 4. 골든 평가

`golden/` 이 있으면 같은 루프를 golden 입력으로 돌려 각 단계 기획서의 합격선과 비교하고 `W/_harness/eval.md` 에 건별 통과·불통과와 차이를 적는다. 없으면 "골든 미확인 — 합격선 판정 불가"라고 적는다.

완료 기준: `eval.md` 가 있다.

## 5. 사람 게이트 패키지

`W/_harness/review_package.md` 를 쓰고 멈춘다:
- 한 문단 요약, 산출물 경로
- 게이트 결과줄 (3단계의 네 명령) — 스크립트 출력을 복사하고 요약 문장으로 바꾸지 않는다
- 미확인 목록 — 사람이 채울 칸
- 경고 — 규칙이 찾은 `[WARN]` 줄
- 레드 결함 처리 내역: 결함마다 수용/기각과 사유, 라운드
- 레드 관찰 — 증거 없는 의심
- 남은 리스크
- 각 단계 보고서의 질문
- 검토자·승인자 서명란 (비워 둠)

발송과 승인 표시는 사람이 한다.

완료 기준: 패키지 경로를 사용자에게 알렸다.
