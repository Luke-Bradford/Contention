# A real artillery mission on map scenery (#651): self-propelled howitzers of player 0 (-Howitzers per target, three
# targets) are spawned off the map's south edge (the weapon's minimum range is 1,500 m) and each fires a Contention.Order fire mission, so every change
# comes from the sim's own impacts. Missions: the parked car at (521, 486) and the lone tree at (529.6, 487.8) share
# one view; the hedge at (350, 440) (hedge_w_south, a line from (250, 440) to (450, 440)) has the other. Before shots, then the same two views after.
# Run on the slice scenario with fog off, off screen, below normal priority, 60 fps cap (ContentionCapture.ps1, #461).
# Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_scenery_fight_shots.ps1 -Out D:\Contention\work\651\run1 [-Howitzers 1]
# -Howitzers: howitzers per target (default 1: 3 in all; the impacts spread 25-100 m, so 4 gives a small target a chance).
# The game log (<Name>.log in -Out) has one "Scenery: prop|tree|cell ... is now state S" line per change (craters excluded), and the hash lines.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateRange(1, 4)][int]$Howitzers = 1,
    [string]$Name = "scenery_fight",
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

$targets = @(@(521, 486), @(529.6, 487.8), @(350, 440))
$schedule = @()
$t = 5.0
# The scenario's own squads come first (one per force), then the spawned howitzers in order: read the count from the file.
$scenario = Get-Content (Join-Path $PSScriptRoot "..\..\data\maps\greybox_01\scenario_slice.json") -Raw | ConvertFrom-Json
$firstSpawned = @($scenario.forces).Count
$spawned = $targets.Count * $Howitzers
foreach ($i in 1..$spawned) {
    $x = 300 + 80 * ($i - 1)
    $schedule += "$t=Contention.Order spawn adc_artillery 0 $x -1200"
    $t += 0.3
}
# The first ~45 s of a battle run are shader preparation: shoot after that.
$views = @(@("car_tree", 525, 487), @("hedge", 350, 440))
$schedule += "46=Contention.CameraHeight 45"
$at = 47.0
foreach ($v in $views) {
    $schedule += "$at=Contention.CameraLook $($v[1]) $($v[2]) -90"
    $schedule += "$($at + 1.5)=Shot showui"
    $at += 3.0
}
$t = 56.0
for ($k = 0; $k -lt $spawned; $k++) {
    $target = $targets[[int][Math]::Floor($k / $Howitzers)]
    $schedule += "$t=Contention.Order mission $($firstSpawned + $k) $($target[0]) $($target[1])"
    $t += 0.3
}
# Set-up 30 s, flight ~12 s, six rounds: done by ~110 s.
$after = 118.0
foreach ($v in $views) {
    $schedule += "$after=Contention.CameraLook $($v[1]) $($v[2]) -90"
    $schedule += "$($after + 1.5)=Shot showui"
    $after += 3.0
}
$names = @("before_car_tree", "before_hedge", "after_car_tree", "after_hedge")
$null = Invoke-ContentionCapture -Out $Out -Name $Name -Schedule $schedule -ShotNames $names -Seconds 128 `
    -GameArgs @("-ContentionScenario=slice", "-ContentionNoFog") -LogPattern "Scenery|Order|hash|fps|Error" -Engine $Engine
