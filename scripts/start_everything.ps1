Param(
    [string]$Source = "0",
    [string]$Config = "configs/default.yaml",
    [string]$UnrealRoot = "C:\Program Files\Epic Games\UE_5.3",
    [switch]$FirstRun,
    [switch]$RunFullCalibration,
    [switch]$ForceBootstrap,
    [switch]$ResetCalibration,
    [switch]$SkipInstall,
    [switch]$ForceInstall
)

$ErrorActionPreference = "Stop"

function Write-Step {
    param([string]$Message)
    Write-Host "`n=== $Message ===" -ForegroundColor Cyan
}

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $repoRoot

$venvPython = Join-Path $repoRoot ".venv\Scripts\python.exe"
$configPath = if ([System.IO.Path]::IsPathRooted($Config)) { $Config } else { Join-Path $repoRoot $Config }
$configPath = (Resolve-Path $configPath).Path

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    throw "Python was not found on PATH. Install Python 3.11+ and try again."
}

if (-not (Test-Path $venvPython)) {
    Write-Step "Creating Python virtual environment"
    & python -m venv (Join-Path $repoRoot ".venv")
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to create virtual environment."
    }
    $FirstRun = $true
}

$installStamp = Join-Path $repoRoot ".venv\.ar_pool_installed"
$needsInstall = $ForceInstall -or $FirstRun -or -not (Test-Path $installStamp)
if ($SkipInstall) {
    $needsInstall = $false
}

if ($needsInstall) {
    Write-Step "Installing Python dependencies"
    & $venvPython -m pip install --upgrade pip
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to upgrade pip in venv."
    }
    & $venvPython -m pip install -e $repoRoot
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to install project dependencies in venv."
    }
    Set-Content -Path $installStamp -Value (Get-Date -Format "yyyy-MM-dd HH:mm:ss") -NoNewline
}

$unrealEditorExe = Join-Path $UnrealRoot "Engine\Binaries\Win64\UnrealEditor.exe"
if (-not (Test-Path $unrealEditorExe)) {
    throw "Unreal Editor not found at: $unrealEditorExe"
}

$projectPath = Join-Path $repoRoot "renderer_unreal\ARPoolUnreal.uproject"
if (-not (Test-Path $projectPath)) {
    throw "Unreal project file missing: $projectPath"
}

if ($ResetCalibration) {
    $calib = Join-Path $repoRoot "configs\calibration.yaml"
    if (Test-Path $calib) {
        $stamp = Get-Date -Format "yyyyMMdd_HHmmss"
        $backup = Join-Path $repoRoot ("configs\calibration.backup_" + $stamp + ".yaml")
        Move-Item -Path $calib -Destination $backup
        Write-Host "Backed up calibration to: $backup"
    }
}

$mapPath = Join-Path $repoRoot "renderer_unreal\Content\ARPool\Maps\L_ARPoolProjection.umap"
$coreDll = Join-Path $repoRoot "renderer_unreal\Binaries\Win64\UnrealEditor-ARPoolUnreal.dll"
$bridgeDll = Join-Path $repoRoot "renderer_unreal\Plugins\ARPoolBridge\Binaries\Win64\UnrealEditor-ARPoolBridge.dll"

$needsBootstrap = $ForceBootstrap -or $FirstRun -or -not (Test-Path $mapPath) -or -not (Test-Path $coreDll) -or -not (Test-Path $bridgeDll)
if ($needsBootstrap) {
    Write-Step "Running Unreal bootstrap (build + assets + starter level)"
    & powershell -ExecutionPolicy Bypass -File (Join-Path $repoRoot "scripts\bootstrap_unreal.ps1") -UnrealRoot $UnrealRoot -Project $projectPath
    if ($LASTEXITCODE -ne 0) {
        throw "Unreal bootstrap failed."
    }
}

Write-Step "Launching CV + Unreal"
& powershell -ExecutionPolicy Bypass -File (Join-Path $repoRoot "scripts\run_all_unreal.ps1") -Config $configPath -Source $Source -UnrealRoot $UnrealRoot
if ($LASTEXITCODE -ne 0) {
    throw "Failed to launch CV + Unreal."
}

$cvAlive = $false
$cvPidPath = Join-Path $repoRoot "logs\cv_launcher.pid"
if (Test-Path $cvPidPath) {
    try {
        $cvPid = [int](Get-Content -Path $cvPidPath -Raw)
        $cvProcByPid = Get-Process -Id $cvPid -ErrorAction Stop
        $cvAlive = ($null -ne $cvProcByPid)
    } catch {
        $cvAlive = $false
    }
}

if (-not $cvAlive) {
    try {
        $cvProc = Get-CimInstance Win32_Process -ErrorAction Stop | Where-Object {
            $_.Name -eq 'python.exe' -and $_.CommandLine -like '*-m cv.main*'
        } | Select-Object -First 1
        $cvAlive = ($null -ne $cvProc)
    } catch {
        $cvAlive = ($null -ne (Get-Process -Name python, pythonw -ErrorAction SilentlyContinue))
    }
}

if (-not $cvAlive) {
    throw "CV runtime is not running. Open logs/cv_launcher.log and fix the CV error first."
}
$calibPath = Join-Path $repoRoot "configs\calibration.yaml"
$calibrationMarkedDirty = $false
if (Test-Path $calibPath) {
    $calibRaw = Get-Content -Path $calibPath -Raw
    if ($calibRaw -match 'needs_recalibration:\s*true') {
        $calibrationMarkedDirty = $true
    }
}
$needsCalibration = $RunFullCalibration -or $FirstRun -or -not (Test-Path $calibPath) -or $calibrationMarkedDirty
if ($needsCalibration) {
    Write-Step "Triggering full manual calibration"
    Start-Sleep -Seconds 6
    & $venvPython (Join-Path $repoRoot "scripts\send_command.py") RUN_FULL_RECAL
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to send RUN_FULL_RECAL command."
    }
    Write-Host "Calibration mode was triggered. Click 4 table corners and press Enter. Then switch to the window titled 'Manual Calibration: Click 4 projector target points', click 4 projector points, and press Enter. Tracking stays paused until stage 2 is completed." -ForegroundColor Yellow
}

Write-Step "AR Pool system started"
Write-Host "Preferred command next time (clean start):" -ForegroundColor Green
Write-Host (("powershell -ExecutionPolicy Bypass -File `"{0}`" -Source {1}" -f (Join-Path $repoRoot "scripts\clean_start_everything.ps1"), $Source)) -ForegroundColor Green



