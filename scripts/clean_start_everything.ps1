Param(
    [string]$Source = "0",
    [string]$Config = "configs/default.yaml",
    [string]$UnrealRoot = "C:\Program Files\Epic Games\UE_5.3",
    [switch]$ResetCalibration,
    [switch]$RunFullCalibration
)

$ErrorActionPreference = "SilentlyContinue"
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$cvPidPath = Join-Path $repoRoot "logs\cv_launcher.pid"
if (Test-Path $cvPidPath) {
    Remove-Item -Path $cvPidPath -Force -ErrorAction SilentlyContinue
}

# Stop stale CV python processes.
Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -eq 'python.exe' -and $_.CommandLine -like '*-m cv.main*' } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

# Stop stale Unreal editor instances for this project.
Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
    Where-Object { $_.Name -eq 'UnrealEditor.exe' -and $_.CommandLine -like '*ARPoolUnreal.uproject*' } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

# Stop stale crash reporter instances.
Get-Process -Name CrashReportClientEditor -ErrorAction SilentlyContinue |
    Stop-Process -Force -ErrorAction SilentlyContinue

Start-Sleep -Seconds 2

$args = @(
    '-ExecutionPolicy', 'Bypass',
    '-File', (Join-Path $repoRoot 'scripts\start_everything.ps1'),
    '-Source', $Source,
    '-Config', $Config,
    '-UnrealRoot', $UnrealRoot
)
if ($ResetCalibration) { $args += '-ResetCalibration' }
if ($RunFullCalibration) { $args += '-RunFullCalibration' }

& powershell @args
