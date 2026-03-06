Param(
    [string]$UnrealRoot = "C:\Program Files\Epic Games\UE_5.3",
    [string]$Project = "renderer_unreal\ARPoolUnreal.uproject"
)

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$projectPath = if ([System.IO.Path]::IsPathRooted($Project)) { $Project } else { Join-Path $repoRoot $Project }
$projectPath = (Resolve-Path $projectPath).Path

$buildBat = Join-Path $UnrealRoot "Engine\Build\BatchFiles\Build.bat"
$editorCmd = Join-Path $UnrealRoot "Engine\Binaries\Win64\UnrealEditor-Cmd.exe"
$setupScript = (Resolve-Path (Join-Path $repoRoot "renderer_unreal\Scripts\setup_project.py")).Path
$levelScript = (Resolve-Path (Join-Path $repoRoot "renderer_unreal\Scripts\create_starter_level.py")).Path

if (-not (Test-Path $buildBat)) {
    Write-Error "Build script not found: $buildBat"
    exit 1
}
if (-not (Test-Path $editorCmd)) {
    Write-Error "UnrealEditor-Cmd not found: $editorCmd"
    exit 1
}

function Invoke-UnrealPython {
    param(
        [string]$EditorExe,
        [string]$Uproject,
        [string]$PythonScript,
        [string]$Label
    )

    $projectForward = $Uproject -replace "\\", "/"
    $scriptForward = $PythonScript -replace "\\", "/"

    Write-Host "Running Unreal Python step: $Label"
    & $EditorExe $projectForward "-ExecutePythonScript=$scriptForward" -unattended -NullRHI -NoSplash -stdout -FullStdOutLogOutput
    if ($LASTEXITCODE -ne 0) {
        Write-Error "Unreal Python step failed: $Label"
        exit $LASTEXITCODE
    }
}

Write-Host "Building ARPoolUnrealEditor..."
& $buildBat ARPoolUnrealEditor Win64 Development "-Project=$projectPath" -WaitMutex -FromMsBuild
if ($LASTEXITCODE -ne 0) {
    Write-Error "UE build failed."
    exit $LASTEXITCODE
}

Invoke-UnrealPython -EditorExe $editorCmd -Uproject $projectPath -PythonScript $setupScript -Label "Asset bootstrap"
Invoke-UnrealPython -EditorExe $editorCmd -Uproject $projectPath -PythonScript $levelScript -Label "Starter level bootstrap"

Write-Host "Unreal bootstrap complete."
