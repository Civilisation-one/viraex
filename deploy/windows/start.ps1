<#
  Starts the VIREÁX Console on Windows.

  Run it in a PowerShell window to see the output (including the console token):
      powershell -ExecutionPolicy Bypass -File deploy\windows\start.ps1

  Options:
      -VireaxUrl http://127.0.0.1:8000   where VIREÁX listens
      -Port 8080                         port the phone connects to
      -Log                               write output to console.log instead of the screen
                                         (used by the auto-start task)

  Reasoning runs on the civ-intelligence-layer orchestration service. Start it first with
  that repo's scripts\start-windows.ps1; this script then finds ORCH_URL and ORCH_TOKEN.

  Settings, provider keys and the spend ledger are kept in
  %LOCALAPPDATA%\VIREAX-Console, outside the repository.
#>
param(
    [string]$VireaxUrl = "http://127.0.0.1:8000",
    [int]$Port = 8080,
    [switch]$Log
)

$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$data = Join-Path $env:LOCALAPPDATA "VIREAX-Console"
New-Item -ItemType Directory -Force -Path $data | Out-Null

# Find a real Python 3 (skips the Microsoft Store placeholder).
# Checks PATH first, then the standard install folders, since the installer
# doesn't add Python to PATH unless that box is ticked.
$candidates = @("py", "python", "python3")
foreach ($base in @("$env:LOCALAPPDATA\Programs\Python", "$env:ProgramFiles", "${env:ProgramFiles(x86)}")) {
    if (-not $base -or -not (Test-Path $base)) { continue }
    $candidates += @(Get-ChildItem -Path $base -Filter "Python3*" -Directory -ErrorAction SilentlyContinue |
        Sort-Object Name -Descending | ForEach-Object { Join-Path $_.FullName "python.exe" } | Where-Object { Test-Path $_ })
    $launcher = Join-Path $base "Launcher\py.exe"
    if (Test-Path $launcher) { $candidates += $launcher }
}
$python = $null
foreach ($candidate in $candidates) {
    $cmd = Get-Command $candidate -ErrorAction SilentlyContinue
    if (-not $cmd -or $cmd.Source -like "*WindowsApps*") { continue }
    $extra = @()
    if ($cmd.Source -like "*\py.exe") { $extra = @("-3") }
    $version = & $cmd.Source @extra --version 2>&1
    if ($LASTEXITCODE -eq 0 -and "$version" -match "Python 3\.(\d+)") {
        if ([int]$Matches[1] -ge 8) { $python = @($cmd.Source) + $extra; break }
    }
}
if (-not $python) {
    Write-Error "Python 3.8 or newer wasn't found. Install it from https://www.python.org/downloads/ (tick 'Add python.exe to PATH'), then run this again."
}

$env:VIREAX_URL = $VireaxUrl
$env:PORT = "$Port"
$env:DATA_DIR = $data
$env:PYTHONUTF8 = "1"

# Reasoning ("vireax-reason") runs on the civ-intelligence-layer orchestration service.
# Its scripts\start-windows.ps1 writes the address and token here.
$intel = Join-Path $env:LOCALAPPDATA "civ-intelligence-layer\tokens.json"
if (-not $env:ORCH_TOKEN -and (Test-Path $intel)) {
    $t = Get-Content $intel -Raw | ConvertFrom-Json
    $env:ORCH_TOKEN = $t.orch_token
    if (-not $env:ORCH_URL) { $env:ORCH_URL = $(if ($t.orch_url) { $t.orch_url } else { "http://127.0.0.1:8710" }) }
}
# Fast VIREÁX ("vireax-fast") sends one call per message straight to the MKONE router.
if (-not $env:ROUTER_TOKEN -and (Test-Path $intel)) {
    $t = Get-Content $intel -Raw | ConvertFrom-Json
    if ($t.router_token) { $env:ROUTER_TOKEN = $t.router_token }
    if (-not $env:ROUTER_URL) { $env:ROUTER_URL = $(if ($t.router_url) { $t.router_url } else { "http://127.0.0.1:8700" }) }
}

$exe = $python[0]
$pyArgs = @()
if ($python.Count -gt 1) { $pyArgs = $python[1..($python.Count - 1)] }
$pyArgs += @("-u", "`"$(Join-Path $root "serve.py")`"")

# From here on, Python's own messages must not be treated as PowerShell errors.
$ErrorActionPreference = "Continue"

if ($Log) {
    # Supervisor: Task Scheduler's "restart on failure" only covers a task that fails to start,
    # not a server that starts and later exits. So restart serve.py here whenever it stops.
    $outLog = Join-Path $data "console.log"      # this run's startup lines, including the console token
    $reqLog = Join-Path $data "requests.log"     # this run's timestamped requests, and any errors
    $restartLog = Join-Path $data "restarts.log" # one line per exit: time, exit code, how long it ran
    $delay = 5
    while ($true) {
        # Move the previous run's output into the .old history files, so a crash's last lines survive.
        foreach ($f in @($outLog, $reqLog)) {
            if (Test-Path $f) {
                $old = "$f.old"
                if ((Test-Path $old) -and (Get-Item $old).Length -gt 5MB) { Move-Item -Force $old "$f.old2" }
                Get-Content $f -Raw -ErrorAction SilentlyContinue | Add-Content -Path $old -Encoding utf8
                Remove-Item $f -Force -ErrorAction SilentlyContinue
            }
        }
        $started = Get-Date
        $p = Start-Process -FilePath $exe -ArgumentList $pyArgs -NoNewWindow -PassThru -Wait `
            -RedirectStandardOutput $outLog -RedirectStandardError $reqLog
        $ran = [int]((Get-Date) - $started).TotalSeconds
        # Back off if it keeps dying quickly; reset once it has run for 5 minutes.
        if ($ran -ge 300) { $delay = 5 } else { $delay = [Math]::Min($delay * 2, 300) }
        if ($p.ExitCode -eq 2) { $delay = [Math]::Max($delay, 60) }   # port in use
        $line = "{0}  exited with code {1} after {2}s, restarting in {3}s" -f `
            (Get-Date -Format "yyyy-MM-ddTHH:mm:ss"), $p.ExitCode, $ran, $delay
        Add-Content -Path $restartLog -Value $line -Encoding utf8
        Start-Sleep -Seconds $delay
    }
} else {
    Write-Host "Data folder: $data"
    $p = Start-Process -FilePath $exe -ArgumentList $pyArgs -NoNewWindow -PassThru -Wait
    exit $p.ExitCode
}
