---
name: layout-drawing
description: 기기 배치(Layout) 설계와 배치도 도면(DXF) 작성. equipment.json 의 외형·정비공간으로 부지 안에 기기를 배치한다. Use when 계산서 이후 배치도·플롯플랜이 필요할 때, 또는 plant-orchestrator 가 LAYOUT 단계를 지시할 때.
---

# Layout 도면

AI는 어디에 둘지만 정한다. 치수는 equipment.json 에서, 간섭 판정은 스크립트가, 선은 스크립트가 긋는다.

| 층 | 맡는 일 | 위치 |
|---|---|---|
| 기반 | DXF 검증·스냅샷(PNG)·뷰어 | skills.sh `earthtojake/text-to-cad` 의 `dxf` |
| 기반 | 입체 배치도 규칙(axonometric plan)·검사 — 기본 스킨 | skills.sh `cathrynlavery/diagram-design` |
| 배포 | 성과품 사이트를 컨테이너로 올림 | Coolify (Dockerfile · docker-compose.yml 생성) |
| 도메인 (이 스킬) | layout.json 계약, 간섭·정비공간 검사, DXF R12 생성 | `scripts/`, `examples/layout.json` |
| 하네스 | 블루/레드 루프, 사람 게이트 | `plant-orchestrator` |

기획 의도와 규칙/AI 구분: [기획서.md](../../../.claude/skills/layout-drawing/기획서.md)

## 처음 따라 하기

예시 `layout.json` 으로 생성 → 검사를 한 번 돌려 본다. 이 폴더(`.claude/skills/layout-drawing/`)에서 실행하고, 출력은 임시 폴더에 둔다.

```bash
python scripts/layout_build.py examples/layout.json --out <임시폴더>                 # layout.dxf · layout.svg
python scripts/layout_check.py examples/layout.json --dxf <임시폴더>/layout.dxf      # 결과: PASS  (FAIL 0, WARN 0, 미확인 0)
```

PASS 면 준비 끝이다. 내 프로젝트는 아래 0~6단계를 따른다.

## 트리거 실행 (크론)

크론이 `_handoff/` 의 md 트리거로 깨웠을 때만 해당한다. 규약: [../plant-orchestrator/HANDOFF.md](../../../.claude/skills/plant-orchestrator/HANDOFF.md)

- 트리거의 `input: system/equipment.json` 이 이번 작업의 기기 목록이다. `rework` 면 결함이 가리킨 기기 위치만 고친다.
- 0~4단계를 그대로 하고, 5단계 인계 보고를 `W/layout/report.md` 에 쓴다.
- 마지막에 한 번 보낸다:
  ```bash
  python ../plant-orchestrator/scripts/handoff.py emit --work W --from layout --to orchestrator --kind review --stage LAYOUT --round <r> --reply-to <트리거 id> --input layout/layout.json --input layout/layout.dxf --input layout/check.txt --body W/layout/report.md
  ```
- 질문이 생기면 `report.md` 에 적어 `review` 로 보낸다.

## 0. 레이어 준비

1. `dxf` 스킬이 없으면 설치한다:
   ```bash
   npx skills add earthtojake/text-to-cad --skill dxf -a claude-code -y
   ```
2. `../dxf/SKILL.md` 를 읽는다. 그 스킬은 CAM 절단용 도면(build123d `@model` → `cadgen export`)이 본업이다. 이 스킬에서 쓰는 곳은 `validate_dxf_file`, `cadgen snapshot`, `cadgen viewer` 뿐이고, "The contract" 절(build123d 모델, TEXT 금지, CUT 레이어)은 적용하지 않는다. 배치도는 `layout_build.py` 가 만든다.
3. cadgen 0.8.1 이 필요하다. 없으면 사용자 동의를 받고 샌드박스 밖에서 한 번 설치한다: `uvx --no-config --managed-python --python 3.13 --from cadgen==0.8.1 cadgen doctor` (uv 필요).
4. cadgen 이 없으면 대체 경로: 별도 가상환경의 `ezdxf` 로 `ezdxf.recover.readfile()` 감사만 한다. 둘 다 없으면 SVG 미리보기로 진행하고 "DXF 외부 검증 미확인"을 남긴다.
5. 5단계의 `../diagram-design/scripts/self_check.py` 는 diagram-design 레이어에 있다. 없으면 설치법은 [../hmb-diagram/SKILL.md](../hmb-diagram/SKILL.md) 0단계.

완료 기준: 레이어 상태 한 줄 — `dxf: cadgen | ezdxf 감사 | 미확인`.

## 1. 입력 게이트

`python ../system-calc/scripts/calc_check.py <calc_spec.json> <hmb.json> <system_dir>` 가 exit 0 인 equipment.json 만 받는다. 부지 치수와 정비공간 기준은 출처가 있어야 한다.

완료 기준: exit 0, 부지 치수 출처 확인.

## 2. 배치안

`layout.json` 을 쓴다. 형식은 `examples/layout.json` 그대로. `x_mm, y_mm` 는 기기 외형의 좌하단, `rot` 는 0/90.

배치 판단 순서: 공정 흐름 순서 → 펌프는 흡입원 가까이 → 열교환기 인출공간(`pull_space_mm`, +x 또는 +y 방향)은 빈 쪽으로 → 정비공간끼리는 겹쳐도 되지만 다른 기기 외형은 들어오면 안 됨.

`layout_rationale.md` 에 기기마다 한 줄로 위치 이유를 적는다. 외형이 `미확인` 인 기기는 배치하지 않고 목록에 남긴다.

완료 기준: 배치 대상 기기마다 위치와 이유 한 줄이 있다.

## 3. 생성 → 검사

```bash
python scripts/layout_build.py <layout.json> --out <dir>
python scripts/layout_check.py <layout.json> --dxf <dir>/layout.dxf > <dir>/check.txt
```

FAIL 이면 `layout.json` 의 위치만 고치고 처음부터 다시. 부지가 모자라면 기준을 줄이지 말고 사용자에게 알린다.

완료 기준: 마지막 명령 exit 0.

## 4. 눈 검사

cadgen 이 있으면 기반 레이어로 검증하고 스냅샷을 찍는다 (`cadgen` 이 PATH 에 없으면 `~/.local/bin/cadgen.cmd`). 검증은 `validate_dxf_file` 을 부르는 짧은 .py 를 임시 폴더에 쓰고 `cadgen +0.8.1 run <그 파일>` 로 돌린다:
```python
from cadgen.engine.export.dxf import validate_dxf_file
for f in validate_dxf_file(r"<dir>/layout.dxf"): print(f.render())
```
```bash
cadgen +0.8.1 snapshot <dir>/layout.dxf <dir>/layout.png
```
지적은 모두 결함으로 다룬다(헤더에 `$INSUNITS`=mm 를 쓰므로 단위 지적도 나오지 않아야 한다). 스냅샷이 `OCCT could not hand its picture over` 로 실패하면 화면 없는 환경의 렌더링 문제다. `layout.svg` 로 눈 검사를 하고 보고서에 "스냅샷 미확인"을 남긴다.

`layout.svg` 또는 `layout.png` 를 본다. 스크립트가 못 보는 것(통로 연속성, 출입 동선, 배관 경로 상식)을 `layout_rationale.md` 에 관찰로 남긴다.

완료 기준: 관찰 목록(없으면 "없음").

## 5. 코드 기반 성과품

```bash
python scripts/layout_site.py <layout.json> --out <dir>/site
python ../diagram-design/scripts/self_check.py <dir>/site/axo.html
```

`site/` 는 그대로 배포되는 정적 웹이다: `index.html`(평면 확대·이동·레이어·기기 상세·거리 측정·순간격 치수 + 입체 + 일람표 + 검사 + 원본 다운로드), `axo.html`(입체 한 장), `files/`(DXF·SVG·JSON 원본), Coolify 용 `Dockerfile`·`nginx.conf`·`docker-compose.yml`·`README.md`. 사이트를 손으로 고치지 않는다. 바꿀 것은 layout.json 이나 스크립트에서 고치고 다시 만든다. 배포 절차는 생성된 `site/README.md`.

완료 기준: self_check OK, `index.html` 을 열어 콘솔 오류 0.

## 6. 인계

보고: `layout.dxf`, `layout.svg`, `check.txt` 결과줄, 미배치 목록, 관찰 목록. 표제란 CHECKED/APPROVED 칸은 사람이 채운다.
