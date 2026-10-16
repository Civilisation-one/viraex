<#
  Makes the VIREÁX Console start automatically when you sign in to Windows,
  restart itself if it stops, and accept connections only from your Tailscale devices.

  Run once in PowerShell **as Administrator**, from the repository folder:
      powershell -ExecutionPolicy Bypass -File deploy\windows\install-autostart.ps1

  Options: -VireaxUrl http://127.0.0.1:8000   -Port 8080
  To remove: powershell -ExecutionPolicy Bypass -File deploy\windows\install-autostart.ps1 -Uninstall
#>
param(
    [string]$VireaxUrl = "http://127.0.0.1:8000",
    [int]$Port = 8080,
    [switch]$Uninstall
)

$ErrorActionPreference = "Stop"
$taskName = "VIREAX Console"
$ruleName = "VIREAX Console (Tailscale only)"

$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    Write-Error "Run this from PowerShell opened with 'Run as administrator' (needed for the firewall rule)."
}

function Stop-ConsoleServer {
    Get-CimInstance Win32_Process -Filter "Name LIKE 'python%' OR Name = 'py.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -like "*serve.py*" } |
        ForEach-Object { Invoke-CimMethod -InputObject $_ -MethodName Terminate | Out-Null }
}

if ($Uninstall) {
    Stop-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
    Stop-ConsoleServer
    Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction SilentlyContinue
    Remove-NetFirewallRule -DisplayName $ruleName -ErrorAction SilentlyContinue
    Write-Host "Removed the auto-start task and firewall rule. Your settings and keys in %LOCALAPPDATA%\VIREAX-Console are untouched."
    exit 0
}

$start = Join-Path $PSScriptRoot "start.ps1"
if (-not (Test-Path $start)) { Write-Error "start.ps1 not found next to this script." }

# 1. Firewall: allow the port only from Tailscale addresses (100.64.0.0/10), not the home network or internet.
Remove-NetFirewallRule -DisplayName $ruleName -ErrorAction SilentlyContinue
New-NetFirewallRule -DisplayName $ruleName -Direction Inbound -Action Allow -Protocol TCP `
    -LocalPort $Port -RemoteAddress "100.64.0.0/10" -Profile Any | Out-Null
Write-Host "Firewall: port $Port open to Tailscale devices only."

# 2. Scheduled task: start at sign-in, hidden, restart on failure, no time limit.
$user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument (
    "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$start`" -VireaxUrl `"$VireaxUrl`" -Port $Port -Log")
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -StartWhenAvailable -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction SilentlyContinue
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Settings $settings `
    -Principal $principal -Description "VIREÁX Console: phone chat app and AI gateway" | Out-Null
Write-Host "Auto-start: '$taskName' runs whenever $user signs in."

# 3. Start it now (stopping any copy already running) and show the console token.
Stop-ConsoleServer
Start-ScheduledTask -TaskName $taskName
$data = Join-Path $env:LOCALAPPDATA "VIREAX-Console"
$log = Join-Path $data "console.log"
Write-Host "Starting..."
$token = $null
for ($i = 0; $i -lt 20 -and -not $token; $i++) {
    Start-Sleep -Seconds 1
    if (Test-Path $log) {
        $line = Select-String -Path $log -Pattern "console token:\s+(\S+)" | Select-Object -Last 1
        if ($line) { $token = $line.Matches[0].Groups[1].Value }
    }
}
try {
    $ok = (Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:$Port/healthz" -TimeoutSec 5).StatusCode -eq 200
} catch { $ok = $false }

if ($ok) { Write-Host "Running: http://127.0.0.1:$Port" -ForegroundColor Green }
else { Write-Host "Not answering yet. Check the log: $log" -ForegroundColor Yellow }
if ($token -and $token -ne "from") { Write-Host "Console token: $token" -ForegroundColor Cyan }
$ts = (Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue | Where-Object { $_.IPAddress -like "100.*" } | Select-Object -First 1).IPAddress
if ($ts) { Write-Host "On your phone (Tailscale on): http://${ts}:$Port" -ForegroundColor Green }
