# A real collapse (#297, docs/design/buildings.md 19.11): a rifle squad of player 0 is spawned at village_house_1 (building 3)
# and garrisons it; spawned howitzers of player 0 (-Howitzers, off the south edge: the weapon's minimum range is 1,500 m) then
# fire missions at the house, so the badge (pips, 9/N count against the current capacity, holed-face mark), the enter cursor
# and the collapse toasts all come from the sim's own state. Views at 40 m and 150 m before, then a run of shots over the
# collapse. Slice scenario, fog off, off screen, below normal priority, 60 fps cap (ContentionCapture.ps1, #461).
# Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_building_collapse_shots.ps1 -Out D:\Contention\work\297\collapse [-Howitzers 6]
# The game log (<Name>.log in -Out) has one "Building N reached state S with an own garrison" line per collapse and the
# "Orders: squads ... garrison" line.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateRange(1, 6)][int]$Howitzers = 6,
    [string]$Name = "collapse",
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$X = 487; $Y = 466
$scenario = Get-Content (Join-Path $PSScriptRoot "..\..\data\maps\greybox_01\scenario_slice.json") -Raw | ConvertFrom-Json
$rifle = @($scenario.forces).Count   # the first spawned squad: after the scenario's own
$schedule = @("5=Contention.Order spawn adc_rifle_squad 0 $X $($Y - 14)")
$t = 5.5
foreach ($i in 1..$Howitzers) {
    $schedule += "$t=Contention.Order spawn adc_artillery 0 $(300 + 60 * $i) -1200"
    $t += 0.3
}
$schedule += @("20=Contention.Select $rifle", "20.5=Contention.Garrison $X $Y", "46=Contention.CameraPreset rts150", "46.3=Contention.CameraLook $X $Y -90",
    "46.6=Contention.CursorAt 960 540", "47=Contention.Select $rifle", "50=Shot showui")
$names = @("garrisoned_150m")
$schedule += @("51=Contention.CameraPreset off", "51.3=Contention.CameraHeight 40", "51.6=Contention.CameraPitch -48", "53=Shot showui")
$names += "garrisoned_40m"
# Five waves of missions (the impacts spread 25-100 m, so a house takes a few salvos), then shots every 8 s over the rest.
foreach ($t0 in @(56.0, 96.0, 136.0, 176.0, 216.0)) {
    $t = $t0
    foreach ($k in 0..($Howitzers - 1)) {
        $schedule += "$t=Contention.Order mission $($rifle + 1 + $k) $X $Y"
        $t += 0.3
    }
}
# A second rifle squad walks in at 148 s, in case the first was wiped out before the house fell.
$second = $rifle + $Howitzers + 1
$schedule += @("140=Contention.Order spawn adc_rifle_squad 0 $X $($Y - 14)", "148=Contention.Select $second", "148.5=Contention.Garrison $X $Y")
$at = 76.0
$n = 0
while ($at -lt 262) {
    $schedule += "$at=Shot showui"
    $names += ("under_fire_{0:00}" -f $n)
    $n++
    $at += 8.0
}
$null = Invoke-ContentionCapture -Out $Out -Name $Name -Schedule $schedule -ShotNames $names -Seconds 268 `
    -GameArgs @("-ContentionScenario=slice", "-ContentionNoFog", "-ContentionOverlay=buildings") -LogPattern "Building|Orders|Scenery: cell|hash|fps|Error" -Engine $Engine
