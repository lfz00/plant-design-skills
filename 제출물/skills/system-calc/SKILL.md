---
name: system-calc
description: 시스템 설계 계산서(엑셀) 작성. HMB 스트림으로 펌프·열교환기·탱크·배관을 사이징하고 기기 목록(equipment.json)을 만든다. Use when HMB 이후 기기 사이징·계산서가 필요할 때, 또는 plant-orchestrator 가 SYSTEM 단계를 지시할 때.
---

# 시스템 설계 계산서

AI는 무엇을 계산할지와 설계 파라미터를 고른다. 계산은 스크립트가 엑셀 수식과 Python 두 벌로 따로 하고, 두 결과가 같아야 통과한다.

| 층 | 맡는 일 | 위치 |
|---|---|---|
| 기반 | 엑셀 재계산(LibreOffice)·수식 오류 검사·서식 관례 | skills.sh `anthropics/skills` 의 `xlsx` |
| 기반 | 시스템 설계 다이어그램 규칙·검사 — 기본 스킨 | skills.sh `cathrynlavery/diagram-design` (모양 코드는 `../hmb-diagram/scripts/dd.py` 공용) |
| 도메인 (이 스킬) | calc_spec 계약, 계산 템플릿, 교차 검사 | `scripts/`, `examples/calc_spec.json` |
| 하네스 | 블루/레드 루프, 사람 게이트 | `plant-orchestrator` |

기획 의도와 규칙/AI 구분: [기획서.md](../../../.claude/skills/system-calc/기획서.md)

## 처음 따라 하기

예시 `calc_spec.json` 과 예시 HMB 로 생성 → 재계산 → 검사를 한 번 돌려 본다. 이 폴더(`.claude/skills/system-calc/`)에서 실행하고, 출력은 임시 폴더에 둔다.

```bash
python scripts/calc_build.py examples/calc_spec.json ../hmb-diagram/examples/hmb.json --out <임시폴더>   # calc.xlsx · equipment.json
python scripts/recalc_lo.py <임시폴더>/calc.xlsx                                                         # "status": "success"
python scripts/calc_check.py examples/calc_spec.json ../hmb-diagram/examples/hmb.json <임시폴더>          # 결과: PASS  (FAIL 0, WARN 0, 미확인 0)
```

PASS 면 준비 끝이다. 내 프로젝트는 아래 0~4단계를 따른다. (macOS/Linux 의 재계산은 3단계 참고)

## 트리거 실행 (크론)

크론이 `_handoff/` 의 md 트리거로 깨웠을 때만 해당한다. 규약: [../plant-orchestrator/HANDOFF.md](../../../.claude/skills/plant-orchestrator/HANDOFF.md)

- 트리거의 `input: hmb/hmb.json` 이 이번 작업의 HMB 다. `rework` 면 결함이 가리킨 줄만 고친다.
- 0~3단계를 그대로 하고, 4단계 인계 보고를 `W/system/report.md` 에 쓴다.
- 마지막에 한 번 보낸다:
  ```bash
  python ../plant-orchestrator/scripts/handoff.py emit --work W --from system --to orchestrator --kind review --stage SYSTEM --round <r> --reply-to <트리거 id> --input system/calc_spec.json --input system/calc.xlsx --input system/equipment.json --input system/check.txt --body W/system/report.md
  ```
- 질문이 생기면 `report.md` 에 적어 `review` 로 보낸다.

## 0. 레이어 준비

1. `xlsx` 스킬이 없으면 설치한다(이미 `anthropic-skills:xlsx` 가 있으면 그것을 쓴다):
   ```bash
   npx skills add anthropics/skills --skill xlsx -a claude-code -y
   ```
2. `../xlsx/SKILL.md` 를 읽는다. 쓰는 곳은 재계산(`scripts/recalc.py`, LibreOffice 필요), 함수 호환성, 서식 관례(Arial, 입력 파란 글씨)다. 시트는 `calc_build.py` 가 만들므로 직접 openpyxl 로 셀을 쓰지 않는다.
3. `python -c "import openpyxl"` 와 `soffice --version` 확인. 없으면 사용자 동의 후 설치.
4. 3단계의 `system_html.py` 검사에 쓰는 `../diagram-design/scripts/self_check.py` 는 diagram-design 레이어에 있다. 없으면 설치법은 [../hmb-diagram/SKILL.md](../hmb-diagram/SKILL.md) 0단계.

완료 기준: 레이어 상태 한 줄 — `xlsx: 설치됨, 재계산 가능 | 재계산 미확인(LibreOffice 없음)`.

## 1. 입력 게이트

`python ../hmb-diagram/scripts/hmb_check.py <hmb.json>` 가 exit 0 인 HMB만 받는다.

완료 기준: exit 0. 아니면 멈추고 HMB 단계로 돌려보낸다.

## 2. calc_spec 작성

`calc_spec.json` 을 쓴다. 형식은 `examples/calc_spec.json` 그대로.

| type | 스트림 키 | 필수 params | 결과 |
|---|---|---|---|
| `vessel` | `s` | `residence_min` | 체적유량, 유효용량 |
| `pump` | `in`, `out` | `eff` | 유량, 양정, 수동력, 축동력 |
| `hx` | `hot_in`, `hot_out`, `cold_in`, `cold_out` | `U_W_m2K` | 양측 열량, 불일치, LMTD(향류), 전열면적 |
| `line` | `s` | `ID_mm`, `vmax_m_s` | 유속, OK/NG |

- HMB의 기기마다 항목 하나. 배관은 설계기준서가 요구하는 라인만.
- 파라미터마다 `source`. 근거가 없으면 `value: null` → 결과가 `미확인` 으로 남는다.
- `footprint`(L/W/H mm, 원형이면 `shape: "circle"`), `clearance_mm`, 열교환기 `pull_space_mm` 은 벤더 자료나 설계기준서에서 출처와 함께. Layout 단계가 이 값을 그대로 쓴다.
- 표에 없는 계산이 필요하면 손으로 계산하지 않고 사용자에게 알린다. 템플릿 추가는 `calc_build.py` 의 `ROWS` 에 엑셀 식과 Python 식을 함께 넣는 코드 변경이며, 레드팀 검토를 받는다.

완료 기준: HMB 의 모든 비경계 노드가 항목으로 있거나 `assumptions.md` 에 제외 사유가 있다.

## 3. 생성 → 재계산 → 검사

```bash
python scripts/calc_build.py <calc_spec.json> <hmb.json> --out <dir>
python ../xlsx/scripts/recalc.py <dir>/calc.xlsx          # macOS/Linux. 파일을 제자리에서 다시 쓴다
python scripts/recalc_lo.py <dir>/calc.xlsx               # Windows (recalc.py 는 AF_UNIX 소켓을 써서 Windows 에서 안 돈다). 같은 JSON
python scripts/calc_check.py <calc_spec.json> <hmb.json> <dir> > <dir>/check.txt
```

recalc 판정은 종료 코드가 아니라 JSON 으로 한다:
- `status: success` → 통과.
- `status: errors_found` (exit 0 이어도 실패) → 기반 레이어의 "수식 오류 0" 규칙에 대한 이 스킬의 유일한 예외는 `미확인` 입력에서 나온 오류다. `calc_check.py` 가 그 셀들이 Python 쪽 `미확인` 과 짝이 맞는지 판정한다. 짝이 안 맞는 오류는 FAIL.
- `error` 키 → 재계산되지 않음. `check.txt` 의 미확인 줄이 이를 남긴다.

PASS 면 다이어그램 성과품을 만든다: `python scripts/system_html.py <calc_spec.json> <hmb.json> <dir>` → `system.html` (HMB 와 같은 배치 위에 기기별 사이징 결과·배관 유속 판정, 결과 표에 엑셀 셀 위치), 그다음 `python ../diagram-design/scripts/self_check.py <dir>/system.html`.

FAIL 이면 `calc_spec.json` 을 고치고 처음부터 다시. 유속 NG 는 관경을, 열량 불일치는 HMB 를 의심한다. 오류 셀이 남은 계산서는 사람 게이트에서 "미완"으로 표시한다.

완료 기준: 마지막 명령 exit 0.

## 4. 인계

보고: `calc.xlsx`, `equipment.json`, `check.txt` 결과줄, 미확인 목록(파라미터·footprint·재계산 여부). 엑셀 CALC 시트 하단 검토·승인 칸은 사람이 채운다.
