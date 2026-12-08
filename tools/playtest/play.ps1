# Starts the game for a PO playtest on the home server: builds the editor target, then runs the battle in -game.
# Usage (from anywhere):  pwsh D:\Repos\Contention\tools\playtest\play.ps1 [-Scenario slice] [-NoBuild] [-NoFog]
# Run it from the main checkout: a lane worktree has no Content/ unless its junction was made (CLAUDE.md "Lanes").
# -WhatIf prints the build and game commands without running them.
# PowerShell 7 (pwsh): Windows PowerShell 5.1 can split a -Project= path that has a space.
#Requires -Version 7.0
[CmdletBinding(SupportsShouldProcess = $true)]
param(
    # Both go onto the game's command line, so only identifier characters are accepted.
    [ValidatePattern('^[A-Za-z0-9_]+$')][string]$Scenario = "slice",   # a scenario_<name>.json of the map (slice.md)
    [ValidatePattern('^[A-Za-z0-9_]+$')][string]$Map = "greybox_01",
    [switch]$NoBuild,              # skip the build (only when nothing merged since the last run)
    [switch]$NoFog,                # see both sides (looking, not playing)
    [ValidateRange(640, 7680)][int]$ResX = 1920,
    [ValidateRange(360, 4320)][int]$ResY = 1080,
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
$repo = (Resolve-Path "$PSScriptRoot\..\..").Path
$project = Join-Path $repo "Contention.uproject"
if (-not (Test-Path (Join-Path $repo "Content\Maps"))) {
    throw "No Content\Maps under $repo. Run this from the main checkout (Content/ comes from Perforce)."
}
$build = Join-Path $Engine "Engine\Build\BatchFiles\Build.bat"
$buildArgs = @("ContentionEditor", "Win64", "Development", "-Project=$project", "-WaitMutex")
# Start-Process joins -ArgumentList with spaces and adds no quotes, so the project path carries its own.
$gameArgs = @("`"$project`"", "/Game/Maps/Battle", "-game", "-windowed", "-ResX=$ResX", "-ResY=$ResY",
    "-ContentionBattle", "-ContentionMap=$Map", "-ContentionScenario=$Scenario", "-log")
if ($NoFog) { $gameArgs += "-ContentionNoFog" }
$exe = Join-Path $Engine "Engine\Binaries\Win64\UnrealEditor.exe"

if (-not $NoBuild) {
    if ($PSCmdlet.ShouldProcess("$build $($buildArgs -join ' ')", "Build")) {
        & $build @buildArgs
        if ($LASTEXITCODE -ne 0) { throw "Build failed (exit $LASTEXITCODE). Nothing was started." }
    }
}
if ($PSCmdlet.ShouldProcess("$exe $($gameArgs -join ' ')", "Start game")) {
    Start-Process -FilePath $exe -ArgumentList $gameArgs | Out-Null
    Write-Output "Started. Log: $repo\Saved\Logs\Contention.log   Notes template: docs\playtests\TEMPLATE.md"
}
