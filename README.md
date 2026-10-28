# 플랜트 설계 스킬 세트

HMB → 시스템 계산서 → Layout 도면을 Claude Code 스킬 4개로 만든다. 단계 스킬 3개는 각각 따로 쓸 수 있고, 오케스트레이터가 셋을 블루팀/레드팀 루프로 지휘한다.

| 스킬 | 산출물 | 기반 레이어 (skills.sh) | 기획서 |
|---|---|---|---|
| `hmb-diagram` | 열평형도 다이어그램 (.drawio/.svg) + 스트림 테이블 | `agents365-ai/drawio-skill` | [기획서](.claude/skills/hmb-diagram/기획서.md) |
| `system-calc` | 엑셀 계산서 (.xlsx) + 기기 목록 | `anthropics/skills` → `xlsx` | [기획서](.claude/skills/system-calc/기획서.md) |
| `layout-drawing` | 배치도 도면 (.dxf/.svg) | `earthtojake/text-to-cad` → `dxf` | [기획서](.claude/skills/layout-drawing/기획서.md) |
| `plant-orchestrator` | 검토 패키지 (블루/레드 루프 로그 포함) | 위 3개 + 서브에이전트 2종 | [기획서](.claude/skills/plant-orchestrator/기획서.md) |

## 레이어 구조

```
┌ 하네스   plant-orchestrator ─ 지시 · 게이트 · 레드팀 판정 · 사람 게이트
├ 도메인   hmb-diagram / system-calc / layout-drawing ─ JSON 계약 · 검사 스크립트 · 결정론 생성기
└ 기반     drawio-skill / xlsx / dxf (skills.sh) ─ 파일 형식 다루기 · 내보내기 · 재계산 · 검증
```

단계 사이는 파일 계약으로만 잇는다: `hmb.json` → `calc_spec.json` + `equipment.json` → `layout.json`. 하류 파일은 상류 파일의 sha256 을 기록하고, 검사 스크립트가 낡은 산출물을 FAIL 시킨다.

에이전트끼리는 크론으로 연결한다. 4개 에이전트가 각자 5분마다 깨어나 `work/<project>/_handoff/` 에 자기 앞으로 온 md 트리거가 있는지 보고, 있으면 그 스킬을 헤드리스 Claude 로 실행한 뒤 결과를 다음 md 로 남긴다. 경로는 총괄 중심으로 고정(사람 → 총괄 → 단계 → 총괄 → … → 사람). 규약: [HANDOFF.md](.claude/skills/plant-orchestrator/HANDOFF.md)

```
human ─task─▶ orchestrator ─task/rework─▶ hmb · system · layout
human ◀─package/escalate─ orchestrator ◀─review/stale/blocked─┘
```

플랫폼 화면: [platform/index.html](platform/index.html) — 로컬 서버로 열면 실제 에이전트가 돌고, 아티팩트로 열면 데모.

## 실제 실행 (Gemini)

1. `.env` 에 `GEMINI_API_KEY` 를 넣는다(이름은 `.env.example` 참고). 모델은 비우면 자동 선택(선호 `gemini-3.8-flash`).
2. `start_platform.bat` 더블클릭 → `.env` 의 `DATUM_PORT`(없으면 8780) 주소로 `/#app` 이 열린다. 그 포트를 다른 프로그램이 쥐고 있으면 건드리지 않고 멈춘다.
3. 왼쪽 프로젝트 메뉴에서 새 프로젝트를 만든다. "예시 문서 넣기"를 켜면 급수가열 계통 자료(`runtime/samples/feedwater`)가 `input/` 에 들어간다. 자료함 메뉴에서 md·txt·csv·json 문서를 더 올릴 수 있다.
4. **설계 총괄**에게 업무를 적어 보낸다 → `_handoff/0001_human__orchestrator__task.md` 가 생기고, 서버 안 크론(기본 10초)이 총괄 → HMB → 총괄(게이트·레드팀·판정) → 시스템 → … → 사람(검토 패키지) 순서로 md 를 주고받는다.
5. **단일 에이전트**: HMB 작성 / 시스템 계산 / Layout 설계를 골라 보내면 그 에이전트만 돌고 결과 md 가 바로 사람에게 온다(앞 단계 산출물이 있어야 한다).
6. 산출물은 오른쪽 패널(HMB 그림·계산 결과·배치도·인계 md·검토 패키지)과 `work/<프로젝트>/` 에 남는다. HMB·계산서·배치도 탭은 diagram-design 성과품(`hmb.html` · `system.html` · `layout/site`)을 바로 보여 주고, xlsx·dxf·drawio 는 링크로 내려받는다. 성과품 기능이 생기기 전에 끝난 프로젝트는 서버를 켤 때 자동으로 채워진다.
7. 서버 코드(`server.py`, `runtime/`)를 바꿨으면 떠 있는 서버 창을 닫고 `start_platform.bat` 을 다시 실행한다. 이미 떠 있으면 배치 파일은 새로 띄우지 않고 브라우저만 연다.

Gemini 는 판단(hmb.json·calc_spec·layout.json 초안, 레드팀, 판정)만 맡고, 물성(CoolProp)·계산(엑셀+Python)·검사·도면은 스킬 스크립트가 맡는다. 검사가 FAIL 이면 그 출력을 Gemini 에게 돌려 최대 3번 고치게 한다.

## 설정 절차

1. 기반 레이어 설치 (skills.sh CLI, 설치 위치 `.claude/skills/`):
   ```bash
   powershell -ExecutionPolicy Bypass -File setup-layers.ps1
   ```
   개별 설치는 각 SKILL.md 의 0단계에 있다. 설치된 외부 SKILL.md 는 쓰기 전에 읽어 본다.
2. 선택 도구: CoolProp(물성), draw.io desktop(PNG/PDF), LibreOffice(엑셀 재계산), cadgen(DXF 검증). 없으면 각 스킬이 대체 경로로 돌고 `미확인` 을 남긴다.
3. Claude Code 세션을 다시 시작한다(새 스킬·에이전트 인식).
4. 점검: `python tools/doctor.py --gates` → `결과: PASS`. 스킬·레이어·라이브러리·앱 목록은 `tools/manifest.json` 한 곳에 있고, Claude 가 따르는 관리 규칙은 [CLAUDE.md](CLAUDE.md) 에 있다.
5. 실행: `/plant-orchestrator` (전체) 또는 `/hmb-diagram`, `/system-calc`, `/layout-drawing` (단계별). 입력 문서는 `work/<project>/input/` 에 둔다.

## 설계 원칙

카파시 형태의 지향점 — 에이전트 행동 규칙으로 녹였다:

| 원칙 | 스킬에서 |
|---|---|
| 코딩 전에 생각 (가정을 드러내고 모호하면 묻기) | 단계마다 1단계 "가정 장부", 오케스트레이터 "브리프" grill |
| 단순함 우선 | 문서에 있는 기기·계산만. 계산 템플릿 4종에서 시작 |
| 외과적 수정 | 블루는 수용된 결함이 가리킨 줄만 고친다 |
| 목표 주도 실행 (검증 가능한 완료 기준) | 모든 단계의 완료 기준 = 스크립트 exit 코드 |
| AI는 목줄에, 생성-검증 루프는 빠르게 | 숫자는 프로그램, AI는 선택·해석만. 블루→게이트→레드→판정 루프, 마지막은 사람 |

맷 포콕 스타일의 비워내기:
- SKILL.md 에는 순서 있는 단계와 완료 기준만. 형식은 `examples/` 파일이, 옵션은 스크립트가 원본이다(다시 적지 않음).
- 단계마다 필요한 참조만 포인터로 연다: 기획서, LOOP, RED-TEAM.
- 같은 뜻은 한 곳에: 숫자는 `hmb.json`, 판정은 스크립트, 역할은 오케스트레이터 표.

## 검증 상태 (2026-10-28, 예시 입력 기준)

| 항목 | 상태 |
|---|---|
| 세 build 스크립트 2회 실행 바이트 동일 (`same_twice.py`) | 확인함 |
| 검사 스크립트 정상·음성 사례 | 확인함 |
| 엑셀 수식 ↔ Python 값 (18개 결과) | 확인함 (임시 수식 평가기) |
| DXF 열림 (ezdxf 1.4.5 감사 오류 0) | 확인함 |
| 예시 스트림 6개 물성 vs CoolProp 8.0.0 IF97 재계산 | 확인함 (h·ρ 전부 0.5% 이내, 최대 S3 h 0.19%) |
| 설치: CoolProp 8.0.0, draw.io 32.6.1, LibreOffice 26.8.1, uv 0.13.6, cadgen 0.8.1 | 확인함 (LibreOffice 는 PC 재시작 권고 메시지, 실행은 정상) |
| cadgen `validate_dxf_file` 로 배치도 DXF 검증 | 확인함 (지적 0건. 단위 지적은 `$INSUNITS`=mm 추가로 해소) |
| cadgen 스냅샷(PNG) | 미확인 (OCCT 오프스크린 렌더링 오류. SVG 미리보기로 대체) |
| draw.io 로 PNG 렌더링 | 확인함 — 자동 경로가 S6 를 BLR 위로 관통·탱크 라벨 잘림을 발견, 꺾임점 명시·노드 높이 76 으로 수정 후 해소 |
| LibreOffice 재계산 → 엑셀 = Python 대조 | 확인함 (Windows 는 `recalc_lo.py`, 수식 18개 오류 0, `calc_check` 미확인 0) |
| skills.sh 기반 레이어 3종 설치 (`skills-lock.json` 기록) | 확인함 (drawio-skill 3.4.3, xlsx, dxf) |
| 기반 레이어 SKILL.md 읽고 단계 스킬 0단계·검증 절차에 반영 | 확인함 |
| drawio `validate.py --score` 로 우리 `.drawio` 검사 | 확인함 (오류 0·경고 0·score 0, 음성 사례에서 끊긴 연결·겹침 검출) |
| 화살표 경로 관통·교차 | 확인함 (꺾임점을 명시해 `validate.py` 경로 검사가 적용됨: 관통 0·교차 0) |
| md 트리거 인계·크론 틱 (가짜 에이전트 명령으로 연쇄·잠금·stale·blocked·금지 경로) | 확인함 |
| 헤드리스 `claude -p` 실행, 작업 스케줄러 등록 | 미확인 (등록은 사용자 동의 후 `-DryRun` 부터) |
| Gemini 런타임 전체 연쇄 (fixtures 응답, 서버·화면 포함): md 8건 → 검토 패키지, rework → escalate 경로 | 확인함 |
| 실제 Gemini(gemini-3.8-flash)로 전체 연쇄 1회차 | 확인함 (약 5.7분, 3단계 r1 ACCEPT, 출처 17/17). 개선점 7가지 발견 |
| 개선 반영 후 2회차 (`work/급수가열-실행2`) | 확인함 (약 4.2분, 표제란 오인용 해소, 반복 질문 해소, 펌프 duty 25.6 kW ↔ 축동력 25.51 kW, 레드 원문·관찰 보관, 출처 게이트 PASS) |
| 실시간 진행 보드 (트랙·에이전트 카드·md 피드·중간 결과·완료 카드·탭 제목) | 확인함 (2회차 실행 중 화면으로) |
| diagram-design 다이어그램 (hmb.html 흐름도+Sankey, system.html 사이징) | 확인함 (self_check OK, 바이트 재현, 화면 확인 — L자 관통·Sankey 0px 띠 발견 후 수정) |
| 배치도 성과품 site/ (평면 뷰어·측정·순간격·입체·일람표·검사·다운로드) | 확인함 (콘솔 오류 0, 측정 스냅 동작, axo.html self_check OK, 파일 9개 바이트 재현) |
| Coolify 배포 (Dockerfile·nginx·compose) | 미확인 (Docker·Coolify 서버 없음) |
| `start_platform.bat` 로 띄운 화면에서 새 성과품 (HMB 흐름도·시스템 사이징·배치도 사이트 iframe) | 확인함 (사용자 프로젝트 `복수회수계통` 포함. iframe `loading=lazy` 가 로드를 막던 문제 발견 후 제거) |
| 이전에 끝난 프로젝트의 성과품 채움 (서버 시작 시 자동 + "성과품 만들기" 버튼 + `/api/rebuild`) | 확인함 (실제 Gemini 가 만든 `복수회수계통` json 으로 3개 모두 생성·self_check OK) |
| 서브에이전트 블루/레드 전체 루프 | 미확인 (실제 입력으로 미실행) |

예시 값은 모두 "예시값" 출처가 달린 가짜 데이터다. 실제 프로젝트 문서로 바꿔야 한다.
