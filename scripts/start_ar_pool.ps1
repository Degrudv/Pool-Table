Param(
    [string]$Source = "0",
    [string]$Config = "configs/default.yaml",
    [string]$UnrealRoot = "C:\Program Files\Epic Games\UE_5.3",
    [switch]$ResetCalibration,
    [switch]$RunFullCalibration
)

$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$cleanStart = Join-Path $PSScriptRoot "clean_start_everything.ps1"

$args = @(
    '-ExecutionPolicy', 'Bypass',
    '-File', $cleanStart,
    '-Source', $Source,
    '-Config', $Config,
    '-UnrealRoot', $UnrealRoot
)
if ($ResetCalibration) { $args += '-ResetCalibration' }
if ($RunFullCalibration) { $args += '-RunFullCalibration' }

& powershell @args
