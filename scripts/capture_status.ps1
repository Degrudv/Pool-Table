$ErrorActionPreference = "SilentlyContinue"
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path

Write-Host "=== AR Pool Status ==="
Write-Host "Time: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"

$calib = Join-Path $repoRoot 'configs\calibration.yaml'
if (Test-Path $calib) {
    Write-Host "Calibration: PRESENT ($calib)"
} else {
    Write-Host "Calibration: MISSING"
}

Write-Host "`n--- Processes ---"
try {
    $procs = Get-CimInstance Win32_Process | Where-Object {
        ($_.Name -eq 'UnrealEditor.exe' -and $_.CommandLine -like '*ARPoolUnreal.uproject*') -or
        ($_.Name -eq 'python.exe' -and $_.CommandLine -like '*-m cv.main*') -or
        ($_.Name -eq 'CrashReportClientEditor.exe')
    }
    if ($procs) {
        $procs | Select-Object Name,ProcessId,CommandLine | Format-Table -AutoSize
    } else {
        Write-Host "No AR Pool related processes detected."
    }
} catch {
    Write-Host "Process query unavailable in this shell context."
}

Write-Host "`n--- Latest Unreal Log Tail ---"
$logsDir = Join-Path $repoRoot 'renderer_unreal\Saved\Logs'
$latestLog = Get-ChildItem -Path $logsDir -File | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if ($latestLog) {
    Write-Host "Latest log: $($latestLog.FullName)"
    Get-Content -Path $latestLog.FullName -Tail 60
} else {
    Write-Host "No Unreal logs found."
}

Write-Host "`n--- Crash Folder ---"
$crashDir = Join-Path $repoRoot 'renderer_unreal\Saved\Crashes'
if (Test-Path $crashDir) {
    Get-ChildItem -Path $crashDir -Recurse | Select-Object FullName,LastWriteTime | Format-Table -AutoSize
} else {
    Write-Host "No project crash folder found."
}

Write-Host "`n--- Latest CV Launcher Log Tail ---"
$cvLog = Join-Path $repoRoot 'logs\cv_launcher.log'
if (Test-Path $cvLog) {
    Write-Host "CV log: $cvLog"
    Get-Content -Path $cvLog -Tail 80
} else {
    Write-Host "No CV launcher log found."
}
