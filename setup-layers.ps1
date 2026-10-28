# 기반 레이어 설치 (skills.sh). 프로젝트 폴더에서 실행: powershell -ExecutionPolicy Bypass -File setup-layers.ps1
# 설치 위치: .claude/skills/<skill>/  (Claude Code 프로젝트 스킬 폴더)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

npx skills add agents365-ai/drawio-skill --skill drawio-skill -a claude-code -y   # HMB 다이어그램 레이어
npx skills add anthropics/skills --skill xlsx -a claude-code -y                    # 계산서 레이어
npx skills add earthtojake/text-to-cad --skill dxf -a claude-code -y               # 도면 레이어
npx skills list

python -m pip install openpyxl   # system-calc 필수
# 선택: python -m pip install CoolProp   (HMB 물성 계산)
# 선택: draw.io desktop (PNG/PDF 내보내기), LibreOffice (엑셀 재계산), cadgen (dxf 레이어 검증)

# 서브에이전트 정의 배치 (세션 재시작 후 인식)
New-Item -ItemType Directory -Force .claude\agents | Out-Null
Copy-Item .claude\skills\plant-orchestrator\agents\*.md .claude\agents\ -Force
Write-Host "완료. Claude Code 세션을 다시 시작하세요."
