# Starts the game for a PO playtest on the home server: builds the editor target, then runs the battle in -game.
# Usage (from anywhere):  pwsh D:\Repos\Contention\tools\playtest\play.ps1 [-Scenario slice] [-NoBuild] [-NoFog]
#                         pwsh D:\Repos\Contention\tools\playtest\play.ps1 -Street [-NoBuild]
# -Street opens the look-dev street (/Game/Maps/Street, #462) with a free camera and no battle, to look at the art:
# W A S D fly, Q / E down / up, mouse looks, Shift fast, Ctrl slow, 1 2 3 the three shot cameras of the compare sheets
# (concept, rts150, close5), Esc quits. It is for viewing: normal priority, on screen (the capture runs are
# tools/unreal/run_street_shots.ps1). Steps: docs/playtests/README.md section 6.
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
    [switch]$Street,               # the look-dev street with a free camera, no battle (-Scenario, -Map, -NoFog do not apply)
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
if ($Street) {
    $streetMap = Join-Path $repo "Content\Maps\Street.umap"
    if (-not (Test-Path $streetMap)) {
        throw "No $streetMap. The street is made by script (tools/unreal/setup_street_map.py); ask the lead to build it."
    }
    # -ContentionBattle with the empty `lookdev` sim world is what the capture runs use for this level: same lighting
    # and exposure, nothing in it. -ContentionFreeCam makes the player the free camera (ContentionFreeCameraPawn).
    $gameArgs = @("`"$project`"", "/Game/Maps/Street", "-game", "-windowed", "-ResX=$ResX", "-ResY=$ResY",
        "-ContentionBattle", "-ContentionMap=lookdev", "-ContentionFreeCam", "-log")
}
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
