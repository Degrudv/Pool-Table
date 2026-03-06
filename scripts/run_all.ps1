Param(
    [string]$Config = "configs/default.yaml",
    [string]$Source = ""
)

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$configPath = if ([System.IO.Path]::IsPathRooted($Config)) { $Config } else { Join-Path $repoRoot $Config }
$configPath = (Resolve-Path $configPath).Path

$runCvScript = Join-Path $PSScriptRoot "run_cv.ps1"
$runRendererScript = Join-Path $PSScriptRoot "run_renderer_opengl.ps1"

$cvArgLine = "-NoExit -ExecutionPolicy Bypass -File `"$runCvScript`" -Config `"$configPath`""
if ($Source -ne "") {
    $cvArgLine += " -Source `"$Source`""
}
$rendererArgLine = "-NoExit -ExecutionPolicy Bypass -File `"$runRendererScript`" -Config `"$configPath`""

Start-Process -FilePath "powershell.exe" -ArgumentList $cvArgLine | Out-Null
Start-Sleep -Seconds 1
Start-Process -FilePath "powershell.exe" -ArgumentList $rendererArgLine | Out-Null
