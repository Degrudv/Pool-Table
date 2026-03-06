Param(
    [string]$UnrealRoot = "C:\Program Files\Epic Games\UE_5.3",
    [string]$Project = "renderer_unreal\ARPoolUnreal.uproject",
    [switch]$EditorMode
)

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$projectPath = if ([System.IO.Path]::IsPathRooted($Project)) { $Project } else { Join-Path $repoRoot $Project }
$projectPath = (Resolve-Path $projectPath).Path

$editorExe = Join-Path $UnrealRoot "Engine\Binaries\Win64\UnrealEditor.exe"
if (-not (Test-Path $editorExe)) {
    Write-Error "Unreal editor not found: $editorExe"
    exit 1
}

$args = @("`"$projectPath`"")
if (-not $EditorMode) {
    $args += "-game"
}

Start-Process -FilePath $editorExe -ArgumentList $args
if ($EditorMode) {
    Write-Host "Launched Unreal Editor: $projectPath"
} else {
    Write-Host "Launched Unreal Game View: $projectPath"
}
