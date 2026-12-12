# Destruction A (#615): what artillery does to the map's other props, walls, hedges, fences, woods and ground, seen from the
# game camera at 40 m and 150 m before and after. Howitzers of player 0 (-Howitzers per target) are spawned off the south edge
# and each fires a Contention.Order fire mission at one of two targets: the farm (a tractor, trailer, woodpiles, manure heap
# and the farmyard wall, near (205, 385)) and the village edge (garden shed, woodpile and the wall (470..500, 450), near
# (482, 470)). Every change is drawn from the sim's own impacts (props: World::propState, cells: cellDamages). Slice scenario,
# fog off, off screen, below normal priority, 60 fps cap (#461).
# Usage: & tools/unreal/run_destruction_a_shots.ps1 -Out D:\Contention\work\615\run1 [-Howitzers 3]
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateRange(1, 4)][int]$Howitzers = 3,
    [string]$Name = "destruction_a",
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

$targets = @(@(205, 385), @(482, 470))
$schedule = @()
$t = 5.0
$scenario = Get-Content (Join-Path $PSScriptRoot "..\..\data\maps\greybox_01\scenario_slice.json") -Raw | ConvertFrom-Json
$firstSpawned = @($scenario.forces).Count
$spawned = $targets.Count * $Howitzers
foreach ($i in 1..$spawned) {
    $x = 150 + 60 * ($i - 1)
    $schedule += "$t=Contention.Order spawn adc_artillery 0 $x -1200"
    $t += 0.3
}
# The first ~45 s of a battle run are shader preparation: shoot after that.
$views = @(@("farm_40", 214, 388, 40), @("farm_150", 205, 385, 150), @("village_40", 482, 470, 40), @("village_150", 482, 470, 150))
function Add-Views([double]$When) {
    $at = $When
    foreach ($v in $views) {
        $script:schedule += "$at=Contention.CameraHeight $($v[3])"
        $script:schedule += "$($at + 0.5)=Contention.CameraLook $($v[1]) $($v[2]) -90"
        $script:schedule += "$($at + 2.0)=Shot showui"
        $at += 3.0
    }
}
Add-Views 46.0
$t = 62.0
for ($k = 0; $k -lt $spawned; $k++) {
    $target = $targets[[int][Math]::Floor($k / $Howitzers)]
    $schedule += "$t=Contention.Order mission $($firstSpawned + $k) $($target[0]) $($target[1])"
    $t += 0.3
}
# Set-up 30 s, flight ~12 s, several rounds each: done by ~125 s. One debug-overlay shot of the farm closes the run.
Add-Views 130.0
$schedule += "143=Contention.DestructionDebug 1"
$schedule += "144=Contention.CameraHeight 90"
$schedule += "144.5=Contention.CameraLook 214 388 -90"
$schedule += "146=Shot showui"
$names = @()
foreach ($phase in @("before", "after")) { foreach ($v in $views) { $names += "${phase}_$($v[0])" } }
$names += "after_farm_debug"
$null = Invoke-ContentionCapture -Out $Out -Name $Name -Schedule $schedule -ShotNames $names -Seconds 150 `
    -GameArgs @("-ContentionScenario=slice", "-ContentionNoFog") -LogPattern "Scenery|Order|hash|fps|Error|Map view: (prop|scenery|crater)" -Engine $Engine
