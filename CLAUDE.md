# 플랜트 설계 스킬 세트 (Datum)

HMB → 시스템 계산서(xlsx) → Layout 도면(dxf)을 만드는 Claude Code 스킬 4개와, 그것들을 받치는 기반 레이어·도구를 관리하는 저장소. 사람용 설명은 [README.md](README.md).

## 지도

| 무엇 | 어디 | 원본(source of truth) |
|---|---|---|
| 도메인 스킬 4개 | `.claude/skills/{hmb-diagram,system-calc,layout-drawing,plant-orchestrator}/` | 각 `SKILL.md`, `기획서.md`, `scripts/`, `examples/` |
| 기반 레이어 4개 (skills.sh) | `.claude/skills/{drawio-skill,xlsx,dxf,diagram-design}/` | 상류 저장소 · 설치 기록 `skills-lock.json` |
| 다이어그램 성과품 | `hmb/hmb.html` · `system/system.html` (`hmb-diagram/scripts/dd.py` 공용 스킨) | diagram-design **기본 스킨** — 사용자가 선택함(2026-10-28), 스타일 게이트는 다시 묻지 않는다 |
| 배치도 성과품 | `layout/site/` (인터랙티브 + 입체 + Coolify 배포 파일) | `layout_site.py` 가 생성, 손으로 고치지 않음 |
| 서브에이전트 | `.claude/agents/plant-{blue,red}.md` | `.claude/skills/plant-orchestrator/agents/` (여기를 고치고 복사) |
| 라이브러리·앱 목록 | `tools/manifest.json` | 이 파일 하나 |
| 점검 | `tools/doctor.py` | — |
| 크론·md 인계 | `plant-orchestrator/HANDOFF.md`, `cron/` | `cron/cron.json` |
| 플랫폼 화면 | `platform/index.html` | 로컬 서버면 실제 모드, 아티팩트에서는 데모: https://claude.ai/artifact/KLee6JrGogAsPvEVi66vsg |
| 실제 실행 (Gemini) | `server.py` · `runtime/{llm,agents,scheduler}.py` · `start_platform.bat` | 설정은 `.env` (이름: `.env.example`) |
| 작업 폴더 | `work/<프로젝트>/{input,hmb,system,layout,_handoff,_harness}` | 사람이 올린 `input/` 문서 |

## 규칙

- `.env` 는 열거나 출력하지 않는다. 키는 이름(`GEMINI_API_KEY`)으로만 다루고, 있는지 확인할 때는 `python tools/doctor.py` 의 "설정됨/없음" 을 본다.
- 숫자와 PASS/FAIL 은 스크립트가 낸다. AI 는 무엇을 계산할지·어느 문서가 근거인지·어디에 둘지만 고른다. 출처 없는 값은 `null` → `미확인`.
- 기반 레이어 폴더(`drawio-skill`, `xlsx`, `dxf`)는 읽기만 한다. `npx skills update` 가 덮어쓴다. 바꿀 것은 우리 도메인 스킬에 적는다.
- 스킬 문서는 짧게: 순서 있는 단계 + 단계마다 완료 기준(가능하면 스크립트 exit 코드). 형식은 `examples/` 파일이 말하게 하고 다시 적지 않는다. 드물게 쓰는 내용은 별도 md 로 빼고 포인터만 둔다.
- 새 스킬에는 `기획서.md`(5항목: 사용자·성공정의 / 입력·판단기준 / 절차·출력 / Human Gate / 규칙·AI 판별)를 붙인다. 예: `hmb-diagram/기획서.md`.
- build 스크립트는 같은 입력이면 같은 바이트를 낸다(`same_twice.py` 로 확인). 시각·난수를 출력에 넣지 않는다.
- 검증 상태를 적을 때는 실제로 돌린 것만 "확인함", 나머지는 "미확인"과 이유.

## 관리 작업

모든 작업은 `python tools/doctor.py --gates` 가 `결과: PASS` 로 끝나야 완료다.

- **점검**: `python tools/doctor.py` (설치 상태) · `--gates` (예시로 3단계 게이트 + 재현성 + 예시 최신 여부).
- **기반 레이어 추가·갱신·제거**: `npx skills add <owner/repo> --skill <name> -a claude-code -y` / `npx skills update` / `npx skills remove <name>`. 새로 받은 `SKILL.md` 는 끝까지 읽고 무엇을 실행하는지 확인한 뒤, 쓰는 부분을 도메인 스킬 0단계에 적고 `manifest.json` `skills.base` 를 고친다.
- **도메인 스킬 추가**: 폴더에 `SKILL.md`(frontmatter `name` = 폴더명) · `기획서.md` · `scripts/<x>_build.py`·`<x>_check.py` · `examples/` 를 만들고 `manifest.json` `skills.own` 에 등록한다. 총괄과 이으려면 `HANDOFF.md` 경로표와 `handoff.py` `ROUTES`, 스킬의 "트리거 실행" 절을 함께 고친다.
- **라이브러리·앱 추가·버전 변경**: `manifest.json` 의 `python` / `apps` 를 먼저 고치고 설치한 뒤 doctor. 설치는 사용자 동의를 받는다.
- **서브에이전트 수정**: `plant-orchestrator/agents/` 원본을 고치고 `.claude/agents/` 로 복사(doctor 가 두 파일이 같은지 본다). 새 세션부터 반영된다.
- **예시 갱신**: `calc_spec.json`·`hmb.json` 을 바꾸면 `calc_build.py` 산출 `equipment.json` 을 `layout-drawing/examples/` 로 복사한다(doctor 의 "예시 equipment.json 최신").
- **크론**: 등록·해제는 사용자 동의 후 `register-windows.ps1 -Work <절대경로> -DryRun` 부터. 인계 상태는 `python .claude/skills/plant-orchestrator/scripts/handoff.py status --work <W>`.
- **플랫폼**: `platform/index.html` 을 고치고 같은 경로로 Artifact 게시(URL 유지). 실제 모드 코드는 `L.on` 분기 안에만 둔다(아티팩트에서는 `/api` 가 없어 데모로 남는다).
- **서버를 고친 뒤에는 재시작**: `start_platform.bat` 은 8780 에 이미 서버가 있으면 새로 띄우지 않고 브라우저만 연다. `server.py`·`runtime/` 을 고쳤으면 떠 있는 서버 창을 닫고 다시 실행해야 반영된다(화면 `platform/index.html` 과 `.claude/skills/*/scripts` 는 매번 새로 읽으므로 재시작 불필요). 시험은 다른 포트로: PowerShell 에서 `cmd /c ".\start_platform.bat 18781 nobrowser"`(Git Bash 의 `cmd //c` 는 배치 파일을 못 찾는다).
- **기존 프로젝트의 새 성과품**: 서버를 켤 때 `agents.build_deliverables()` 가 모든 프로젝트에서 `hmb.html` · `system.html` · `layout/site` 가 없거나 원본 json 보다 오래된 것만 만든다(Gemini 호출 없음, 규칙 스크립트만). 화면에서는 성과품이 없는 프로젝트의 HMB·계산서·배치도 탭에 "성과품 만들기" 버튼이 뜨고 `POST /api/rebuild` 를 부른다.
- **실제 실행**: `start_platform.bat` → http://127.0.0.1:8780/#app. 서버 안 크론이 `DATUM_TICK` 초마다 `handoff.py` poll 로 md 트리거를 처리한다. Gemini 는 JSON 초안·레드팀·판정만, 계산·검사·도면은 스킬 스크립트. 프롬프트는 `runtime/agents.py` 가 각 `SKILL.md`·`RED-TEAM.md`·`examples/` 를 읽어 만든다(스킬을 고치면 에이전트도 따라 바뀐다).
- **키 없이 런타임 시험**: `DATUM_LLM_FIXTURES=<폴더>` 면 `<폴더>/<task>.json` 을 Gemini 응답으로 쓴다(task: orch_brief, hmb_author, hmb_fix, system_author, system_fix, layout_author, layout_fix, red_<stage>, judge_<stage>). 시험 프로젝트는 끝나면 `work/` 에서 지운다.

## 이 PC(Windows)에서 알아낸 것

- 펌프 duty 를 토출 온도로 역산하면 0.01 °C 반올림이 ~0.4 kW 차이를 낸다(조건이 나쁨). IF97 역방향식 T(p,h) 는 정방향식과 0.01~0.02 K 어긋나므로 역산값은 정방향 반복으로 맞춘다. 예시 문서 토출 온도 40.21 °C 가 그렇게 맞춘 값. `calc_check` 는 축동력 ↔ HMB 펌프 duty 차이를 WARN 으로 낸다.
- diagram-design 규칙은 `dd.py` 에 코드로 옮겨 두었다(격자·꺾임·라벨 마스크·접점 분산·한글 글꼴 스택). L자 연결선이 다른 박스를 지나면 두 번 꺾는 경로로 바꾼다(규칙 5). Sankey 띠는 최소 4px. 새 다이어그램 html 은 `diagram-design/scripts/self_check.py` 를 통과해야 한다(스크립트가 든 `layout/site/index.html` 은 대상 아님, `axo.html` 이 대상).
- Docker 가 이 PC 에 없어 `layout/site` 컨테이너 빌드·Coolify 배포는 미확인.
- 진행 보드는 `W/_handoff/progress.jsonl`(에이전트 단계 이벤트)과 md 인계로 그린다. 새 단계를 넣을 때는 `runtime/agents.py` 의 `step()` 으로 감싸 이벤트를 남긴다.
- 시스템 Python 3.15. cadgen 은 Python 3.13 이 필요해 uv 가 따로 받는다.
- xlsx 레이어 `recalc.py` 는 `socket.AF_UNIX` 때문에 Windows 에서 안 돈다 → `system-calc/scripts/recalc_lo.py` (같은 JSON). 판정은 JSON `status` 로.
- LibreOffice `program/` 폴더를 PATH **앞**에 두지 않는다. 번들 python.exe 가 시스템 Python 을 가려 openpyxl 이 사라진다.
- 기반 레이어 스크립트는 자기 폴더를 import 경로로 쓴다. `python -I` 로 돌리지 않는다.
- draw.io: `%LOCALAPPDATA%\Programs\draw.io\draw.io.exe`. 자동 경로는 노드를 관통할 수 있어 `hmb_build.py` 가 꺾임점을 고정한다.
- cadgen: `~\.local\bin\cadgen.cmd +0.8.1 ...` (Git Bash 에서는 `cmd //c`). Claude 데스크톱 앱 안에서 설치해 실제 파일이 앱 전용 `AppData\Local\Packages\Claude_…\LocalCache` 에 있다. 앱 밖 터미널·작업 스케줄러에서는 다시 설치해야 할 수 있다. `cadgen snapshot` 은 OCCT 오프스크린 렌더링 오류 → `layout.svg` 로 눈 검사. 사용 통계 전송이 기본 켜짐(`cadgen telemetry off`).
- uv 관리형 Python 첫 설치 때 "minor version link" 오류가 나면 다시 실행하거나 `--python <python.exe 경로>` 로 지정한다.
- PowerShell 5.1 스크립트에 한글이 있으면 UTF-8 BOM 으로 저장한다.
- 아티팩트는 `about:srcdoc` 프레임에서 돈다: `history.replaceState` 금지, `[hidden]` 은 CSS 에서 `!important` 로 지킨다.
