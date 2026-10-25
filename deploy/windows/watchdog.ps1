<#
  Health check for the VIREÁX Console, run every few minutes by the "VIREAX Console watchdog" task
  that install-autostart.ps1 registers.

  - The auto-start task isn't running at all  -> start it.
  - The server doesn't answer /healthz twice in a row (hung) -> stop serve.py; the supervisor
    loop in start.ps1 starts it again.

  Each action is written to %LOCALAPPDATA%\VIREAX-Console\watchdog.log.
#>
param(
    [int]$Port = 8080,
    [string]$TaskName = "VIREAX Console"
)

$ErrorActionPreference = "Continue"
$data = Join-Path $env:LOCALAPPDATA "VIREAX-Console"
New-Item -ItemType Directory -Force -Path $data | Out-Null
$log = Join-Path $data "watchdog.log"
$state = Join-Path $data "watchdog.state"

function Write-Log([string]$msg) {
    Add-Content -Path $log -Value ("{0}  {1}" -f (Get-Date -Format "yyyy-MM-ddTHH:mm:ss"), $msg) -Encoding utf8
}

$task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
if (-not $task) { Write-Log "task '$TaskName' not found; run install-autostart.ps1"; exit 1 }

if ($task.State -ne "Running") {
    Write-Log "task was $($task.State); starting it"
    Start-ScheduledTask -TaskName $TaskName
    Remove-Item $state -Force -ErrorAction SilentlyContinue
    exit 0
}

try {
    $ok = (Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:$Port/healthz" -TimeoutSec 10).StatusCode -eq 200
} catch { $ok = $false }

if ($ok) {
    Remove-Item $state -Force -ErrorAction SilentlyContinue
    exit 0
}

# One failed check can be a brief restart; act on the second in a row.
if (-not (Test-Path $state)) {
    Set-Content -Path $state -Value (Get-Date -Format "o")
    Write-Log "no answer on /healthz (first miss)"
    exit 0
}

Write-Log "no answer on /healthz twice in a row; stopping serve.py so the supervisor restarts it"
Get-CimInstance Win32_Process -Filter "Name LIKE 'python%' OR Name = 'py.exe'" -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -like "*serve.py*" } |
    ForEach-Object { Invoke-CimMethod -InputObject $_ -MethodName Terminate | Out-Null }
Remove-Item $state -Force -ErrorAction SilentlyContinue
