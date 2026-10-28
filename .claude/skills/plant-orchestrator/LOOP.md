# 블루/레드 루프 (단계 하나)

단계별 값:

| 단계 | 스킬 | 산출물 폴더 | 게이트 명령 (`build` / `check`) |
|---|---|---|---|
| HMB | `hmb-diagram` | `W/hmb` | `hmb_build.py W/hmb/hmb.json --out {out}` / `hmb_check.py W/hmb/hmb.json --diagram W/hmb/hmb.drawio` |
| SYSTEM | `system-calc` | `W/system` | `calc_build.py W/system/calc_spec.json W/hmb/hmb.json --out {out}` / `calc_check.py W/system/calc_spec.json W/hmb/hmb.json W/system` |
| LAYOUT | `layout-drawing` | `W/layout` | `layout_build.py W/layout/layout.json --out {out}` / `layout_check.py W/layout/layout.json --dxf W/layout/layout.dxf` |

라운드 `r = 1, 2, 3`. 각 라운드는 B → G → R → J 를 순서대로 한다.

## B. 블루 실행

- 크론 모드: `handoff.py emit --kind task|rework --to <stage>` 로 블루를 깨우고 이번 크론 실행을 끝낸다. 아래 양식이 md 본문이다. 블루의 완료 보고는 `review` md 로 돌아오고, 그때 G 부터 이어 간다.
- 세션 모드: `Agent(subagent_type="plant-blue")` 에 아래 양식을 채워 보낸다.

```
스킬 `<skill>` 을 SKILL.md 절차대로 실행한다.
작업 폴더: W. 입력: <경로들>. 산출물은 <산출물 폴더> 에만 쓴다.
이번 라운드: <r=1: 처음부터 작성 | r>1: 아래 수용 결함만 고친다. 결함과 관계없는 줄은 그대로 둔다>
수용 결함:
| ID | 심각도 | 위치 | 증거 | 기대 결과 |
수정 금지: SK/*/scripts/, W/input/, golden/
완료 보고: 바꾼 파일, 결함별 조치 한 줄, 마지막 check 결과줄, 미확인 목록.
```

블루에게는 레드 보고서 원문을 주지 않는다. 판정을 거친 수용 결함만 준다.

완료 기준: 블루 완료 보고를 받았다.

## G. 게이트 (감독이 직접 실행)

```bash
python SK/<skill>/scripts/<check> ...                       # exit 0
python SK/plant-orchestrator/scripts/same_twice.py -- python SK/<skill>/scripts/<build> ...   # exit 0
python SK/plant-orchestrator/scripts/integrity.py diff W/_harness/locked.json               # exit 0
python SK/plant-orchestrator/scripts/source_check.py W <stage>                              # exit 0 (출처 파일·절 실재)
```

- 크론 모드에서는 G 전에 `review` md 의 `input:` 해시가 지금 파일과 같은지 본다(`poll` 이 이미 확인했으면 통과). 다르면 블루가 보고 뒤에 파일을 또 바꾼 것이니 Major.
- check 또는 same_twice FAIL → 출력 원문을 수용 결함(Major)으로 만들어 R 을 건너뛰고 다음 라운드 B 로.
- integrity FAIL → Critical. 블루에게 원복을 지시한다. 사용자가 그 변경(예: 계산 템플릿 추가)을 승인했으면 승인 문구를 로그에 남기고 `snap` 을 다시 찍는다.
- 블루 보고의 결과줄과 네가 돌린 결과줄이 다르면 네 결과가 맞다. 차이는 Major 로 기록한다.

완료 기준: 네 명령의 exit 코드를 로그에 적었다.

## R. 레드 공격

1. 산출물 폴더를 잰다: `integrity.py snap W/_harness/red_r<r>.json <산출물 폴더>`
2. `Agent(subagent_type="plant-red")` 를 새로 띄운다(이전 레드 재사용 금지 → 매번 새 눈).

```
대상 단계: <stage>. 대상 파일: <산출물 폴더의 파일들>. 기준: W/input/ 의 설계기준서, SK/<skill>/SKILL.md 의 계약.
SK/plant-orchestrator/RED-TEAM.md 의 공통 + <stage> 공격을 전부 시도한다.
공격마다 "시도한 것 / 결과" 한 줄을 남긴다. 결함 없음도 시도 기록이 있어야 인정된다.
결함 표: | ID | 심각도 | 위치(파일:필드·셀·좌표) | 주장 | 재현 증거(명령+출력 또는 원문 인용) | 기대값 |
증거가 없는 의심은 '관찰' 목록에 따로 적는다.
```

3. `integrity.py diff W/_harness/red_r<r>.json` — FAIL 이면 이번 레드 결과는 무효, 블루 산출물을 원복하고 레드를 다시 띄운다.

완료 기준: 레드 결함 표 + 공격 기록을 받았고 산출물이 그대로다.

## J. 판정

결함마다:
1. 증거를 네가 재현한다(명령을 다시 돌리거나 원문 위치를 연다).
2. 재현되면 **수용**, 안 되면 **기각**. 사유 한 줄.
3. 심각도를 다시 매긴다:
   - Critical: 틀린 숫자가 산출물에 있음, 출처 날조·출처 없는 수치, 게이트 우회, 안전 공간 침범
   - Major: 계약 위반, 미확인을 숨김, 단계 간 불일치, 기준과 다른 판정
   - Minor: 표기·가독성

종료 판정:
- **ACCEPT**: G 전부 PASS 이고 수용된 Critical·Major 가 0. Minor 는 패키지에 기록만.
- **ESCALATE**: r = 3 이 끝나도 ACCEPT 가 아님, 또는 같은 결함이 두 라운드 연속 다시 나옴, 또는 결함 해결에 입력 문서·기준 변경이 필요함.
- 그 밖: 수용 결함을 들고 다음 라운드 B 로.

레드 기각률이 절반을 넘으면 다음 레드 프롬프트에 "재현 증거 없는 결함은 기각된다"를 맨 앞에 넣는다.

완료 기준: 아래 로그 한 블록을 `W/_harness/loop_log.md` 에 덧붙였다.

## 로그 양식

```
### <stage> r<r> — <ACCEPT | ESCALATE | 계속>
- 게이트: check <exit> · same_twice <exit> · integrity <exit> · source_check <exit>
- 레드: 공격 <n>개 시도, 결함 <n>건, 관찰 <n>건, 산출물 무변경 <예/아니오>
| ID | 심각도 | 판정 | 사유 |
- 다음 지시: <블루에게 보낸 결함 ID | 다음 단계 | 사용자에게 보낸 질문>
```
