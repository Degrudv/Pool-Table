Param(
    [string]$Config = "configs/default.yaml",
    [string]$Source = "",
    [string]$LogFile = "logs/cv_launcher.log"
)

$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $repoRoot

$configPath = if ([System.IO.Path]::IsPathRooted($Config)) { $Config } else { Join-Path $repoRoot $Config }
$configPath = (Resolve-Path $configPath).Path

$logPath = if ([System.IO.Path]::IsPathRooted($LogFile)) { $LogFile } else { Join-Path $repoRoot $LogFile }
$logDir = Split-Path -Parent $logPath
if (-not (Test-Path $logDir)) {
    New-Item -ItemType Directory -Path $logDir -Force | Out-Null
}

$pidPath = Join-Path $logDir "cv_launcher.pid"
Set-Content -Path $pidPath -Value $PID -NoNewline

$cmdArgs = @("-m", "cv.main", "--config", $configPath, "--preview")
if ($Source -ne "") {
    $cmdArgs += @("--source", $Source)
}

$pythonCandidates = @()
$venvPython = Join-Path $repoRoot ".venv\Scripts\python.exe"
if (Test-Path $venvPython) {
    $pythonCandidates += $venvPython
}

$systemPython = $null
try {
    $pyCmd = Get-Command python -ErrorAction Stop | Select-Object -First 1
    if ($pyCmd -and $pyCmd.Source) {
        $systemPython = $pyCmd.Source
    }
} catch {
    $systemPython = $null
}

if ($systemPython -and ($pythonCandidates -notcontains $systemPython)) {
    $pythonCandidates += $systemPython
}

if ($pythonCandidates.Count -eq 0) {
    if (Test-Path $pidPath) { Remove-Item -Path $pidPath -Force -ErrorAction SilentlyContinue }
    throw "No Python interpreter found. Install Python 3.11+ or create .venv first."
}

$lastCode = 1
for ($i = 0; $i -lt $pythonCandidates.Count; $i++) {
    $pythonExe = $pythonCandidates[$i]
    "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] START CV: $pythonExe $($cmdArgs -join ' ')" | Tee-Object -FilePath $logPath -Append | Out-Null

    $ErrorActionPreference = "Continue"
    & $pythonExe @cmdArgs 2>&1 | Tee-Object -FilePath $logPath -Append
    $lastCode = $LASTEXITCODE
    $ErrorActionPreference = "Stop"

    "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] CV EXIT CODE: $lastCode" | Tee-Object -FilePath $logPath -Append | Out-Null

    if ($lastCode -eq 0) {
        if (Test-Path $pidPath) { Remove-Item -Path $pidPath -Force -ErrorAction SilentlyContinue }
        exit 0
    }

    if ($i -lt ($pythonCandidates.Count - 1)) {
        "[$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')] CV failed with interpreter '$pythonExe'. Retrying with next Python interpreter." | Tee-Object -FilePath $logPath -Append | Out-Null
    }
}

if (Test-Path $pidPath) { Remove-Item -Path $pidPath -Force -ErrorAction SilentlyContinue }
exit $lastCode
