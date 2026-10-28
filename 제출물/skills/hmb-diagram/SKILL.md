---
name: hmb-diagram
description: 열평형도(HMB, Heat & Mass Balance) 작성. Use when 공정 설명·설계기준서로 HMB 다이어그램과 스트림 테이블을 만들거나 고칠 때, 또는 plant-orchestrator 가 HMB 단계를 지시할 때.
---

# HMB 다이어그램

숫자는 `hmb.json` 한 곳에만 산다. 다이어그램·표는 스크립트가 찍어낸 사본이다.

| 층 | 맡는 일 | 위치 |
|---|---|---|
| 기반 | .drawio 편집·자동배치·PNG/PDF 내보내기 | skills.sh `agents365-ai/drawio-skill` |
| 기반 | 편집 디자인 다이어그램 규칙·검사(`self_check.py`) — 기본 스킨 | skills.sh `cathrynlavery/diagram-design` |
| 도메인 (이 스킬) | hmb.json 계약, 수지 검사, 결정론 생성 | `scripts/`, `examples/hmb.json` |
| 하네스 | 블루/레드 루프, 사람 게이트 | `plant-orchestrator` |

기획 의도와 규칙/AI 구분: [기획서.md](../../../.claude/skills/hmb-diagram/기획서.md)

## 처음 따라 하기

예시 `hmb.json` 으로 검사 → 생성 → 재검사를 한 번 돌려 스킬이 제대로 깔렸는지 본다. 이 폴더(`.claude/skills/hmb-diagram/`)에서 실행하고, 출력은 임시 폴더에 둔다.

```bash
python scripts/hmb_check.py examples/hmb.json                                  # 결과: PASS  (FAIL 0, WARN 0, 미확인 0)
python scripts/hmb_build.py examples/hmb.json --out <임시폴더>                   # hmb.drawio · hmb.svg
python scripts/hmb_check.py examples/hmb.json --diagram <임시폴더>/hmb.drawio    # 결과: PASS
```

PASS 면 준비 끝이다. 내 프로젝트는 아래 0~6단계를 따른다.

## 트리거 실행 (크론)

크론이 `_handoff/` 의 md 트리거로 깨웠을 때만 해당한다. 규약: [../plant-orchestrator/HANDOFF.md](../../../.claude/skills/plant-orchestrator/HANDOFF.md)

- 트리거 머리말에서 `kind`, `round`, `input:` 을, 본문에서 지시·결함 표를 읽는다. `rework` 면 결함이 가리킨 줄만 고친다.
- 0~5단계를 그대로 하고, 6단계 인계 보고를 `W/hmb/report.md` 에 쓴다.
- 마지막에 한 번 보낸다:
  ```bash
  python ../plant-orchestrator/scripts/handoff.py emit --work W --from hmb --to orchestrator --kind review --stage HMB --round <r> --reply-to <트리거 id> --input hmb/hmb.json --input hmb/hmb.drawio --input hmb/check.txt --body W/hmb/report.md
  ```
- 질문이 생기면 사용자에게 묻지 않고 `report.md` 에 적어 `review` 로 보낸다. 총괄이 사람에게 올린다.

## 0. 레이어 준비

1. `.claude/skills/drawio-skill/SKILL.md` 가 없으면 설치한다:
   ```bash
   npx skills add agents365-ai/drawio-skill --skill drawio-skill -a claude-code -y
   ```
2. `../drawio-skill/SKILL.md` 를 경로로 직접 읽는다. 이 스킬은 `disable-model-invocation: true` 라 자동으로 불려오지 않는다. 쓰는 곳은 "Export invariants" 절과 `scripts/validate.py` 뿐이다. XML 직접 작성·Mermaid·autolayout 경로는 쓰지 않는다(다이어그램은 `hmb_build.py` 가 만든다).
3. `.claude/skills/diagram-design/SKILL.md` 가 없으면 설치한다. 5단계의 `scripts/self_check.py` 가 이 레이어에 있다:
   ```bash
   npx skills add cathrynlavery/diagram-design --skill diagram-design -a claude-code -y
   ```
4. 내보내기 도구는 `drawio --version`, Windows 는 `%LOCALAPPDATA%\Programs\draw.io\draw.io.exe` 또는 `C:\Program Files\draw.io\draw.io.exe` 에 `--version` 을 붙여 확인한다. 물성 라이브러리는 `python -c "import CoolProp"` 로 확인한다. 없는 도구는 설치하기 전에 사용자 동의를 받는다.

완료 기준: 레이어 상태 한 줄 — `drawio: 설치됨 | SVG 대체`, `물성: CoolProp x.y | 미확인`, `diagram-design: 설치됨`.

## 1. 가정 장부

입력 문서를 읽고 `assumptions.md` 에 운전 케이스, 경계(무엇이 boundary 인지), 물성 기준, 허용오차와 그 출처, 모르는 것을 적는다. 해석이 갈리는 항목은 grill 한다: 한 번에 질문 하나, 추천 답을 붙여서.

완료 기준: 모든 경계 스트림과 운전 케이스에 출처가 있거나 `미확인` 표시가 있다.

## 2. 토폴로지

`hmb.json` 의 `nodes`/`streams` 를 쓴다. 형식은 `examples/hmb.json` 그대로. 문서에 있는 기기만 노드로 만든다. 운전 케이스마다 파일 하나.

완료 기준: 모든 비경계 노드에 입력·출력 스트림이 있다.

## 3. 수치

- h, rho 는 물성 라이브러리로 계산한다(물/증기: CoolProp `PropsSI` IF97). `source` 에 라이브러리·버전·입력 상태(T, P)를 적는다.
- 문서·계산 어디에도 근거가 없는 값은 `null` 로 둔다. 화면과 표에는 `미확인` 으로 찍힌다.
- `duty_kW`: 유체로 들어온 에너지가 +. 펌프는 유체가 받은 동력, 열교환기 내부 교환은 0. 비경계 노드마다 필수.
- 허용오차는 설계기준서 값을 `criteria` 에 출처와 함께 넣는다.

완료 기준: 출처 없는 수치 0개 (4단계 스크립트가 판정).

## 4. 검사 → 생성

```bash
python scripts/hmb_check.py <hmb.json>
python scripts/hmb_build.py <hmb.json> --out <dir>
python scripts/hmb_check.py <hmb.json> --diagram <dir>/hmb.drawio > <dir>/check.txt
```

FAIL 이면 원인 스트림을 찾아 `hmb.json` 을 고치고 처음부터 다시. 원인을 못 찾으면 그 노드를 `미확인` 으로 보고한다. 허용오차는 설계기준서 값 그대로 둔다.

완료 기준: 마지막 명령 exit 0.

## 5. 다듬기와 내보내기

- 기반 레이어 구조 검사: `python ../drawio-skill/scripts/validate.py <dir>/hmb.drawio --score`. error 는 고치고, 겹침 같은 warning 은 노드의 `x`, `y` 를 고쳐 재생성한다.
- 기반 레이어 "Export invariants" 대로 내보낸다: 눈 검사용 PNG 는 `-e` 없이, 최종 PDF/SVG 는 `-e` 로. 눈 검사는 두 번까지.
- 숫자를 바꿀 일은 `hmb.json` → 재생성으로만 한다. `.drawio` 를 draw.io 에서 고쳤으면 그 수정은 다음 재생성 때 사라진다.
- 성과품 다이어그램: `python scripts/hmb_html.py <hmb.json> --out <dir>` → `hmb.html` (공정 흐름도 + 에너지 Sankey + 스트림 표, diagram-design 기본 스킨). 그다음 `python ../diagram-design/scripts/self_check.py <dir>/hmb.html`. 모양 규칙(4px 격자·직교 꺾임·라벨 마스크·강조 2개 이하)은 `scripts/dd.py` 가 지키고, 숫자는 hmb.json 에서만 온다.

완료 기준: validate error 0, self_check OK, 산출물 목록 (`hmb.json`, `hmb.drawio`, `hmb.svg`, `hmb.html`, 내보낸 파일, `check.txt`, `assumptions.md`).

## 6. 인계

보고: 산출물 경로, `check.txt` 결과줄, 미확인 목록, 가정 장부 경로. 서명란의 검토·승인 칸은 사람이 채운다.
