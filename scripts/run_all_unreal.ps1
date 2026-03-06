Param(
    [string]$Config = "configs/default.yaml",
    [string]$Source = "",
    [string]$UnrealRoot = "C:\Program Files\Epic Games\UE_5.3"
)

function Test-CvRuntime {
    param([string]$PidFile)

    if (Test-Path $PidFile) {
        try {
            $pidText = Get-Content -Path $PidFile -Raw
            $cvPid = [int]$pidText
            $proc = Get-Process -Id $cvPid -ErrorAction Stop
            if ($proc) { return $true }
        } catch {
            # fall through to process-name detection
        }
    }

    try {
        $cvProc = Get-CimInstance Win32_Process -ErrorAction Stop | Where-Object {
            $_.Name -eq 'python.exe' -and $_.CommandLine -like '*-m cv.main*'
        } | Select-Object -First 1
        return ($null -ne $cvProc)
    } catch {
        $py = Get-Process -Name python, pythonw -ErrorAction SilentlyContinue
        return ($null -ne $py)
    }
}

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$configPath = if ([System.IO.Path]::IsPathRooted($Config)) { $Config } else { Join-Path $repoRoot $Config }
$configPath = (Resolve-Path $configPath).Path

$runCvScript = Join-Path $PSScriptRoot "run_cv.ps1"
$cvLogPath = Join-Path $repoRoot "logs\cv_launcher.log"
$cvLogDir = Split-Path -Parent $cvLogPath
$cvPidPath = Join-Path $cvLogDir "cv_launcher.pid"
if (-not (Test-Path $cvLogDir)) {
    New-Item -ItemType Directory -Path $cvLogDir -Force | Out-Null
}
if (Test-Path $cvLogPath) {
    Remove-Item -Path $cvLogPath -Force
}
if (Test-Path $cvPidPath) {
    Remove-Item -Path $cvPidPath -Force -ErrorAction SilentlyContinue
}

$cvArgLine = "-NoExit -ExecutionPolicy Bypass -File `"$runCvScript`" -Config `"$configPath`" -LogFile `"$cvLogPath`""
if ($Source -ne "") {
    $cvArgLine += " -Source `"$Source`""
}

Start-Process -FilePath "powershell.exe" -ArgumentList $cvArgLine | Out-Null
Start-Sleep -Seconds 6

$cvRunning = Test-CvRuntime -PidFile $cvPidPath
if (-not $cvRunning) {
    Write-Warning "CV process did not stay running. Check log: $cvLogPath"
    if (Test-Path $cvLogPath) {
        Write-Host "--- CV log tail ---"
        Get-Content -Path $cvLogPath -Tail 80
        Write-Host "--- end CV log tail ---"
    }
}

& (Join-Path $PSScriptRoot "run_unreal.ps1") -UnrealRoot $UnrealRoot
