# 에이전트 4개를 Windows 작업 스케줄러에 등록한다 (5분 주기, 에이전트마다 1분씩 엇갈림).
# usage: powershell -ExecutionPolicy Bypass -File register-windows.ps1 -Work "C:\...\work\demo" [-Remove] [-DryRun]
param([Parameter(Mandatory=$true)][string]$Work, [switch]$Remove, [switch]$DryRun)
$ErrorActionPreference = "Stop"
$tick = Join-Path $PSScriptRoot "cron_tick.py"
$cfg = Get-Content (Join-Path $PSScriptRoot "cron.json") -Raw -Encoding UTF8 | ConvertFrom-Json
$python = (Get-Command python).Source
foreach ($name in "orchestrator", "hmb", "system", "layout") {
    $task = "datum-$name"
    if ($Remove) { schtasks /Delete /TN $task /F; continue }
    $start = (Get-Date).AddMinutes(1 + $cfg.agents.$name.offset_min).ToString("HH:mm")
    $extra = ""
    if ($DryRun) { $extra = " --dry-run" }
    $run = "`"$python`" `"$tick`" --work `"$Work`" --agent $name$extra"
    schtasks /Create /TN $task /SC MINUTE /MO $cfg.interval_min /ST $start /TR $run /F
}
schtasks /Query /FO TABLE | Select-String "datum-"
