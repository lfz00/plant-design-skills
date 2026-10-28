# 플랜트 설계 스킬 세트 (Datum)

HMB → 시스템 계산서(xlsx) → Layout 도면(dxf)을 만드는 에이전트 세트와, 그것들을 받치는 기반 레이어·도구를 관리하는 저장소.
사람용 설명은 [README.md](README.md) · 업무 정의와 근거는 [에이전트_기획서.md](에이전트_기획서.md) · 에이전트가 따라 할 Task List 는 [지시문.md](지시문.md).

## 업무

- **사용자**: 지금 이 기본설계를 직접 돌리는 공정·시스템 설계 엔지니어. 단계 검토는 공정/시스템/배치 담당, 승인은 설계 리드다. 이 둘은 사용자가 아니라 Human Gate 의 담당이며 실명은 `미확인 — 사용자 입력 필요`.
- **하는 일**: 공정 설명서·설계기준서·벤더 자료를 읽어 HMB · 엑셀 계산서 · DXF 배치도 초안과 검토 패키지를 만든다.
- **성공**: AI 가 입력 문서에서 값과 출처를 골라 `hmb.json` · `calc_spec.json` · `layout.json` 초안을 만들고, 스크립트가 수지·계산·간섭 검사를 모두 PASS 시켜 수용된 Critical·Major 결함이 0인 검토 패키지를 낸다. 사람이 미확인 목록과 주요 수치를 원본과 대조해 승인(또는 반려)하면 끝난다.
- **입력**: `work/<프로젝트>/input/{process_description,design_basis,equipment_data}.*` (+ `site`, `piping_spec`). 읽는 확장자는 `.md` `.txt` `.csv` `.json` 이라 PDF·DWG·엑셀 원본은 텍스트로 옮겨 올린다. `runtime/samples/` 와 각 스킬 `examples/` 는 가짜 데이터라 실제 원본이 아니다.
- **정답 사례(golden)**: 0건. 합격선(정답 5건 중 4건, 제안값)은 정답이 생긴 뒤에 쓴다. 그전의 결과는 "초안"이지 "정답과 같음"이 아니다.
- **범위 밖**: NPSH, 배관 압력손실, 열교환기 압력강하, 다중 운전 케이스 동시 처리, 물/증기 외 유체. 요청이 오면 `미확인/범위 외`로 적고 사람에게 알린다.

## 에이전트 역할

| 에이전트 | 맡은 일 | 권한·제약 | 위치 |
|---|---|---|---|
| 총괄 `plant-orchestrator` | 감독: 브리프 → 지시 → 게이트 실행 → 결함 판정 → 정합성 → 검토 패키지 | 산출물 쓰기 없음. 게이트 결과를 뒤집지 못한다 | `.claude/skills/plant-orchestrator/` |
| 단계 `hmb-diagram` | 열평형도(`hmb.json` → 다이어그램·스트림 표) | 숫자는 `hmb.json` 한 곳에만 | `.claude/skills/hmb-diagram/` |
| 단계 `system-calc` | 사이징 계산서(`calc.xlsx`) · 기기 목록(`equipment.json`) | 계산 템플릿 4종(`vessel` `pump` `hx` `line`)만 | `.claude/skills/system-calc/` |
| 단계 `layout-drawing` | 배치도(`layout.dxf`) · 웹 성과품 `site/` | AI 는 위치만 정하고 치수는 `equipment.json` 에서만 | `.claude/skills/layout-drawing/` |
| 블루 `plant-blue` | 단계 스킬을 `SKILL.md` 순서대로 실행, 수용된 결함만 수정 | Read·Write·Edit·Bash·Glob·Grep·Skill. `scripts/` `input/` `golden/` 은 읽기만 | `.claude/agents/plant-blue.md` |
| 레드 `plant-red` | 산출물을 공격해 재현 가능한 결함을 찾는다 | Read·Bash·Glob·Grep. 수정 도구 없음, 매 라운드 새 컨텍스트 | `.claude/agents/plant-red.md` |
| 게이트 | `*_check.py` · `same_twice.py` · `source_check.py` · `integrity.py` | exit 코드로 PASS/FAIL. 완화 불가 | 각 스킬 `scripts/` |
| 사람 | 원본 대조 · 미확인 칸 채움 · ESCALATE 처리 · 서명 · 대외 전달 | 최종 책임 | — |

크론 모드에서는 블루가 서브에이전트가 아니라 `task`/`rework` md 를 받은 단계 스킬이고, 세션 모드에서는 `plant-blue` 서브에이전트다. md 인계 규약은 [HANDOFF.md](.claude/skills/plant-orchestrator/HANDOFF.md).

## 규칙

### 규칙 / AI / 사람의 몫

| | 하는 일 |
|---|---|
| **스크립트** | 물성(CoolProp IF97) · 수지 · 계산(엑셀 수식 + Python 두 벌) · 간섭 검사 · 도면·표·성과품 생성 · PASS/FAIL · 루프 종료 판정 · 인계 md 처리 |
| **AI** | 무엇을 계산할지 고르기 · 어느 문서 어느 절이 근거인지 고르기 · 어디에 둘지 정하기 · 레드 공격 · 결함 수용/기각 · 요약 문장 |
| **사람** | 입력 문서 준비 · 브리프 질문 답 · 미확인 칸 채움 · 원본 수치 대조 · ESCALATE 처리 · 서명 · 대외 전달 |

- 숫자와 PASS/FAIL 은 스크립트가 낸다. AI 는 숫자를 계산하거나 추정하지 않는다. 출처 없는 값은 `null` → `미확인`.
- 정산·클레임·견적 근거가 되는 산출(스트림 수치, 축동력·전열면적·유속, 치수·간섭 판정)은 전부 스크립트 몫이다.

### AI 가 하지 않는 것

1. 수치 추정·보간·경험값 입력. 근거가 없으면 `null` → `미확인`이고, 0·그럴듯한 숫자·"해당 없음"으로 숨기지 않는다.
2. 출처 날조, 다른 뜻으로 옮겨 쓰기. 채팅·브리프로 받은 구두 수치는 `input/` 문서가 되기 전에는 출처로 쓰지 않는다.
3. 허용오차·정비공간·허용 유속 등 기준을 완화해 통과시키기, NG·FAIL 을 기준 변경으로 통과시키기.
4. 게이트 스크립트 · 기반 레이어 · `input/` · `golden/` 수정. 총괄 0단계에서 `integrity snap` 으로 잠근 범위가 바뀌면 Critical.
5. 산출물 손수정(다이어그램 숫자, DXF, 엑셀 하드코딩)과 템플릿 밖 손계산. 원본 json 을 고치고 재생성한다.
6. 서명란 · CHECKED/APPROVED · "승인" 표시 기입. 표제란은 "AI DRAFT (NOT REVIEWED)".
7. 외부 발송: 이메일 · 메신저 · 벤더 문의 · 도면 발행.
8. 사람 동의 없이 도구 설치, 크론 등록·해제, 기반 레이어 갱신, 컨테이너 배포. 크론은 `-DryRun` 먼저.

### 루프와 판정

- 단계(HMB → SYSTEM → LAYOUT)마다 **블루 작성 → 게이트 → 레드 공격 → 판정**을 돈다. 앞 단계가 ACCEPT 된 뒤에 다음 단계를 시작한다.
- 게이트 4종: check · same_twice · source_check · integrity. 전부 exit 0 이어야 한다. FAIL 이면 레드를 부르지 않고 출력 원문이 곧 수용 결함(Major)이다.
- **ACCEPT** = 게이트 전부 PASS 이고 수용된 Critical + Major = 0. **ESCALATE** = 라운드 3 소진 · 같은 위치의 수용 결함 2연속 · 입력 문서나 기준 변경이 필요함. 그 밖은 수용 결함만 `rework`(라운드 + 1).
- 결함은 감독이 증거를 재현해야 수용한다. 블루에게는 레드 보고서 원문 대신 수용 결함만 준다.
- 상류 파일이 바뀌면 하류 산출물은 무효다(sha256 대조, `stale` 로 반송).

### 문서·코드

- `.env` 는 열거나 출력하지 않는다. 키는 이름(`GEMINI_API_KEY`)으로만 다루고, 있는지 확인할 때는 `python tools/doctor.py` 의 "설정됨/없음" 을 본다.
- 기반 레이어 폴더(`drawio-skill`, `xlsx`, `dxf`, `diagram-design`)는 읽기만 한다. `npx skills update` 가 덮어쓴다. 바꿀 것은 우리 도메인 스킬에 적는다.
- 스킬 문서는 짧게: 순서 있는 단계 + 단계마다 완료 기준(가능하면 스크립트 exit 코드). 형식은 `examples/` 파일이 말하게 하고 다시 적지 않는다. 드물게 쓰는 내용은 별도 md 로 빼고 포인터만 둔다.
- 새 스킬에는 `기획서.md`(5항목: 사용자·성공정의 / 입력·판단기준 / 절차·출력 / Human Gate / 규칙·AI 판별)를 붙인다. 예: `hmb-diagram/기획서.md`.
- build 스크립트는 같은 입력이면 같은 바이트를 낸다(`same_twice.py` 로 확인). 시각·난수를 출력에 넣지 않는다.
- 검증 상태를 적을 때는 실제로 돌린 것만 "확인함", 나머지는 "미확인"과 이유.

## Human Gate (사람이 끼는 곳)

| 언제 | 누가 | 무엇을 | 에이전트는 |
|---|---|---|---|
| 시작 전 | 사용자 | 입력 문서 업로드, 범위 확정, 문서가 외부 모델(Gemini)로 전송됨을 확인 | 문서가 없으면 `escalate` 로 되돌린다 |
| 브리프 | 사용자 | 문서로 답할 수 없는 질문에 답한다 | 답이 없으면 `미확인` 으로 진행 |
| 루프 중 | 설계 리드(또는 사용자) | ESCALATE 처리, 기준 변경·계산 템플릿 추가 승인 | 승인 문구를 `loop_log.md` 에 남기고 `integrity snap` 을 다시 찍는다 |
| 패키지 후 | 단계 담당 | 미확인 칸을 근거와 함께 채우고, 원본 수치를 대조한다 | 채우지 않는다. 채운 뒤 재실행 |
| 대조 후 | 설계 리드 | 승인 또는 반려, 서명란 기입 | 반려 사유로 새 `task` |
| 승인 후 | 설계 리드·담당자 | 벤더 문의 · 도면 발행 · 고객 전달 | 하지 않는다 |

## 지도

| 무엇 | 어디 | 원본(source of truth) |
|---|---|---|
| 업무 정의·근거 | `에이전트_기획서.md` | 이 파일 · `지시문.md` 의 상위 문서 |
| 에이전트 Task List | `지시문.md` | 기획서 3항 + 각 `SKILL.md` |
| 제출용 사본 | 루트 `SKILL.md`(총괄 스킬) · `제출물/` (`CLAUDE.md` · `지시문.md` · `skills/*/SKILL.md` 4개) | 루트 `CLAUDE.md` · `지시문.md` · `.claude/skills/*/SKILL.md`. 사본은 직접 고치지 않고 원본을 고친 뒤 다시 복사 |
| 도메인 스킬 4개 | `.claude/skills/{hmb-diagram,system-calc,layout-drawing,plant-orchestrator}/` | 각 `SKILL.md`, `기획서.md`, `scripts/`, `examples/` |
| 기반 레이어 4개 (skills.sh) | `.claude/skills/{drawio-skill,xlsx,dxf,diagram-design}/` | 상류 저장소 · 설치 기록 `skills-lock.json` |
| 다이어그램 성과품 | `hmb/hmb.html` · `system/system.html` (`hmb-diagram/scripts/dd.py` 공용 스킨) | diagram-design **기본 스킨** — 사용자가 선택함(2026-10-28), 스타일 게이트는 다시 묻지 않는다 |
| 배치도 성과품 | `layout/site/` (인터랙티브 + 입체 + Coolify 배포 파일) | `layout_site.py` 가 생성, 손으로 고치지 않음 |
| 서브에이전트 | `.claude/agents/plant-{blue,red}.md` | `.claude/skills/plant-orchestrator/agents/` (여기를 고치고 복사) |
| 라이브러리·앱 목록 | `tools/manifest.json` | 이 파일 하나 |
| 점검 | `tools/doctor.py` | — |
| 크론·md 인계 | `plant-orchestrator/HANDOFF.md`, `cron/` | `cron/cron.json` |
| 플랫폼 화면 | `platform/index.html` | 로컬 서버면 실제 모드, 아티팩트에서는 데모: https://claude.ai/artifact/YBFVoRmBtJULsAuvAy5UHv |
| 실제 실행 (Gemini) | `server.py` · `runtime/{llm,agents,scheduler}.py` · `start_platform.bat` | 설정은 `.env` (이름: `.env.example`) |
| 작업 폴더 | `work/<프로젝트>/{input,hmb,system,layout,_handoff,_harness}` | 사람이 올린 `input/` 문서 |

## 관리 작업

모든 작업은 `python tools/doctor.py --gates` 가 `결과: PASS` 로 끝나야 완료다.

- **점검**: `python tools/doctor.py` (설치 상태) · `--gates` (예시로 3단계 게이트 + 재현성 + 예시 최신 여부).
- **기반 레이어 추가·갱신·제거**: `npx skills add <owner/repo> --skill <name> -a claude-code -y` / `npx skills update` / `npx skills remove <name>`. 새로 받은 `SKILL.md` 는 끝까지 읽고 무엇을 실행하는지 확인한 뒤, 쓰는 부분을 도메인 스킬 0단계에 적고 `manifest.json` `skills.base` 를 고친다.
- **도메인 스킬 추가**: 폴더에 `SKILL.md`(frontmatter `name` = 폴더명) · `기획서.md` · `scripts/<x>_build.py`·`<x>_check.py` · `examples/` 를 만들고 `manifest.json` `skills.own` 에 등록한다. 총괄과 이으려면 `HANDOFF.md` 경로표와 `handoff.py` `ROUTES`, 스킬의 "트리거 실행" 절을 함께 고친다.
- **라이브러리·앱 추가·버전 변경**: `manifest.json` 의 `python` / `apps` 를 먼저 고치고 설치한 뒤 doctor. 설치는 사용자 동의를 받는다.
- **서브에이전트 수정**: `plant-orchestrator/agents/` 원본을 고치고 `.claude/agents/` 로 복사(doctor 가 두 파일이 같은지 본다). 새 세션부터 반영된다.
- **예시 갱신**: `calc_spec.json`·`hmb.json` 을 바꾸면 `calc_build.py` 산출 `equipment.json` 을 `layout-drawing/examples/` 로 복사한다(doctor 의 "예시 equipment.json 최신").
- **크론**: 등록·해제는 사용자 동의 후 `register-windows.ps1 -Work <절대경로> -DryRun` 부터. 인계 상태는 `python .claude/skills/plant-orchestrator/scripts/handoff.py status --work <W>`.
- **플랫폼**: `platform/index.html` 을 고치고 같은 경로로 Artifact 게시(URL 유지). 실제 모드 코드는 `L.on` 분기 안에만 둔다(아티팩트에서는 `/api` 가 없어 데모로 남는다). 모양은 맨 위 `:root` 토큰(라이트·다크)과 `<style id="fx">`(랜딩·로그인·앱 마감)가 맡고, 랜딩 동작은 스크립트의 `FX` 블록이다(`fxView` 가 화면 전환을 받는다). 모션은 transform·opacity 위주이며 `prefers-reduced-motion` 이면 멈춘다. 눈으로 볼 때는 `python -m http.server <포트>` 를 `platform/` 에서 띄우면 데모 모드로 열린다.
- **프론트 호스팅(Vercel·Netlify)**: 프론트는 `vercel.json`(Vercel)과 `netlify.toml`(Netlify, 회사 망에서 `*.vercel.app` 이 막혀 추가) 둘 다 출력 폴더 `platform/` 으로 두고, `/api/*`·`/site/*` 는 rewrites(프록시)로 백엔드 `https://test.turnonagi.com` 에 잇는다(같은 출처라 CORS 불필요). 백엔드 `DATUM_ALLOWED_ORIGINS` 에는 호스팅마다 그 주소(Vercel·Netlify)를 쉼표로 모두 넣는다. 화면은 `probeBackend()` 가 같은 출처의 `/api/status`(= `https://test.turnonagi.com/api/status`)에 물어 에이전트 서버(`live:true`)가 답할 때만 실제 모드로 연결하고, 아니면 데모로 두며 이유(HTTP 502·시간 초과 등)를 왼쪽 아래에 보이고 15초마다 다시 확인해 되면 자동으로 연결한다. 이 코드는 `DATUM_HOSTED_PROBE` 표지로 찾고 doctor 가 있는지 본다 — 화면 파일을 통째로 다시 쓸 때 지우지 않는다. 백엔드 쪽은 `.env` 의 `DATUM_HOST`(컨테이너면 `0.0.0.0`)·`DATUM_ALLOWED_HOSTS`(`test.turnonagi.com`)·`DATUM_ALLOWED_ORIGINS`(Vercel 주소)를 채울 때만 외부 요청을 받는다. 비우면 지금처럼 127.0.0.1 전용이다. **서버에는 로그인이 없다** — 외부에 열기 전에 앞단에서 접근을 막는다.
- **서버를 고친 뒤에는 재시작**: `start_platform.bat` 은 포트(인자 → `.env` 의 `DATUM_PORT` → 8780 순, 이 PC 는 8000)에 이미 Datum 이 떠 있으면 새로 띄우지 않고 브라우저만 연다. 다른 프로그램이 쥐고 있으면 건드리지 않고 중단한다. `server.py`·`runtime/` 을 고쳤으면 떠 있는 서버 창을 닫고 다시 실행해야 반영된다(화면 `platform/index.html` 과 `.claude/skills/*/scripts` 는 매번 새로 읽으므로 재시작 불필요). 시험은 다른 포트로: PowerShell 에서 `cmd /c ".\start_platform.bat 18781 nobrowser"`(Git Bash 의 `cmd //c` 는 배치 파일을 못 찾는다).
- **기존 프로젝트의 새 성과품**: 서버를 켤 때 `agents.build_deliverables()` 가 모든 프로젝트에서 `hmb.html` · `system.html` · `layout/site` 가 없거나 원본 json 보다 오래된 것만 만든다(Gemini 호출 없음, 규칙 스크립트만). 화면에서는 성과품이 없는 프로젝트의 HMB·계산서·배치도 탭에 "성과품 만들기" 버튼이 뜨고 `POST /api/rebuild` 를 부른다.
- **실제 실행**: `start_platform.bat` → http://127.0.0.1:8000/#app (포트는 `.env` 의 `DATUM_PORT`, 없으면 8780). 서버 안 크론이 `DATUM_TICK` 초마다 `handoff.py` poll 로 md 트리거를 처리한다. Gemini 는 JSON 초안·레드팀·판정만, 계산·검사·도면은 스킬 스크립트. 프롬프트는 `runtime/agents.py` 가 각 `SKILL.md`·`RED-TEAM.md`·`examples/` 를 읽어 만든다(스킬을 고치면 에이전트도 따라 바뀐다).
- **키 없이 런타임 시험**: `DATUM_LLM_FIXTURES=<폴더>` 면 `<폴더>/<task>.json` 을 Gemini 응답으로 쓴다(task: orch_brief, hmb_author, hmb_fix, system_author, system_fix, layout_author, layout_fix, red_<stage>, judge_<stage>). 시험 프로젝트는 끝나면 `work/` 에서 지운다.

## 이 PC(Windows)에서 알아낸 것

- **이 PC 는 turnonagi.com 도 서빙한다 — 충돌 나면 turnonagi.com 이 우선이다.** Cloudflare 터널 하나(서비스 `Cloudflared`, 토큰 방식이라 라우팅은 대시보드에 있다)가 `turnonagi.com` → `192.168.35.76:80`(nginx), `test.turnonagi.com` → `192.168.35.76:8000`(Datum)으로 **LAN IP** 를 보고 붙는다(2026-10-28 프로브로 확인). 그래서 `DATUM_HOST=0.0.0.0` 이 필요하고, IP 는 Wi-Fi DHCP(1시간 임대)라 바뀌면 둘 다 끊긴다. turnonagi 포트는 nginx 80·9080 · 프론트 3001-3003 · 백엔드 5001-5003·6001-6003·7001-7003·8001-8003 · 8080(Docker) · 11434 · cloudflared 지표 20241 이고 `server.py` 의 `RESERVED_PORTS` 가 거부한다. Windows 는 `SO_REUSEADDR` 소켓끼리 같은 포트를 조용히 공유하는데(파이썬 `ThreadingHTTPServer` 기본값), `DatumServer` 가 독점 바인딩으로 막고, 0.0.0.0 위에 127.0.0.1 로 겹쳐 붙는 것은 소켓 옵션으로 못 막아 `port_guard()` 가 직접 접속해 본다.
- `NoDefaultCurrentDirectoryInExePath=1` 이라 배치 파일은 `.\start_platform.bat` 처럼 경로를 붙여야 찾는다(`cmd /c`·`Start-Process` 도 같다).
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
