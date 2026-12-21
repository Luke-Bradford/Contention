# A tank's damage state without a health bar (#1258, docs/design/crossing.md 7): immobilised (its hull still, a track off on
# the side the penetrating hit came from, the turret still turning and firing) against disarmed (the gun still, no fire). Through
# the #461 launcher (off screen, low priority). Usage (PowerShell tool, repo root):
#   & tools/unreal/run_tank_state_shots.ps1 -Out D:\Contention\work\1258\lookdev -Set lookdev
#   & tools/unreal/run_tank_state_shots.ps1 -Out D:\Contention\work\1258\battle -Set battle
#
# -Set lookdev (the look-dev pad): Contention.LookDevColumn <Unit> 2 60 0 stands two tanks facing south at (0, 10) and (0, 22),
# the second's turret turned 60 degrees. With Contention.LookDevImmobilised 1 and Contention.LookDevTrackSide 2 both stand on the
# immobilised model, the first with its track off its right (the model as built), the second off its left (the hull drawn
# mirrored). Facing south, a tank's right is the west: yaw -45 looks from the south-west at the right sides, yaw -135 from the
# south-east at the left sides.
#   sound_40        both tanks intact, from the south-west (the second turret at 60 degrees: the bearing the mirror must keep)
#   immob_right_40  both immobilised, from the south-west: the first tank's track off (its right)
#   immob_left_40   from the south-east: the second tank's track off (its left), its turret still at 60 degrees
#   immob_right_150, immob_left_150   the same from the 150 m game camera
#   adc_immob_right_40, adc_immob_left_40   the same two views of two immobilised adc_mbt (its moving plates, #1187, on the
#                   mirrored hull)
#
# -Set battle (map 01, the change is about what the battle shows; fixed 1/60 s step so the staged fight replays the same). The
# forces spawn at 50 s beside the demo scenario's own:
#   -Layout teams  <Pairs> EDP tanks (<Unit>) in a line at y 150 (x 430.., 30 m apart), in the open field south of the hedges at
#                  y 210-220, and ADC anti-tank teams (adc_at_team: the light ATGM, 8 damage, so an EDP tank of 9 hp lives
#                  through its first penetration and shows the outcome) in three groups of <Teams>: x 700 y 200, x 700 y 40 and
#                  x 720 y 120.
#   -Layout duel   run_vehicle_damage_shots.ps1's act one: <Pairs> ADC tanks (adc_mbt, 10 hp, so one 125 mm round of 9 damage
#                  leaves it alive) at y 140 and as many <Unit> 50 m north at y 190, 28 m apart from x 378.
# Nothing here decides an outcome: which vehicle is immobilised, disarmed or killed is the sim's roll, printed as "Vehicle
# damage: ..." and "Track off: ..." log lines. The views are game-camera stills, at 40 m or (a name containing 150) 150 m, at the
# times -Views lists ("<seconds>=<name>[=<x>,<y>]", an optional camera point in sim metres): read a run's log, then set -Views to
# the seconds and places that show each state. The times below were read on main at the #1258 branch point (5c94ec7e); they go
# stale when combat data, the demo scenario or the sim change:
#   -Layout teams -Teams 3: EDP tank 85 immobilised at 81.47 s at (411, 142), a top hit whose shooter stood on its left, knocked
#                  out at 121.85 s:
#                  -Views 78=before_40=411,142 84=immob_a_40=411,142 90=immob_b_40=411,142 100=immob_150=411,142
#   -Layout duel -Pairs 6: the demo's ADC tank (soldier 42) disarmed at tick 1010 (50.5 s) at (502, 31), still alive at 100 s:
#                  -Views 49.5=disarm_before_40=502,31 56=disarm_a_40=502,31 75=disarm_b_40=502,31 90=disarm_150=502,31
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("lookdev", "battle")][string]$Set = "lookdev",
    [ValidatePattern('^[a-z][a-z0-9_]*$')][string]$Unit = "edp_mbt",
    [ValidateRange(1, 8)][int]$Pairs = 5,
    [ValidateRange(1, 4)][int]$Teams = 2,
    [ValidateSet("teams", "duel")][string]$Layout = "teams",
    [string[]]$Views = @(),
    [ValidateRange(60, 400)][int]$Seconds = 120,
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$f = { param($t) $t.ToString("0.0#", [cultureinfo]::InvariantCulture) }
if ($Set -eq "lookdev") {
    $at = @("9=showhud", "9.2=Contention.LookDevColumn $Unit 2 60 0", "10=Contention.LookDev 0 0")
    $names = @()
    $t = 12.0
    # One view: camera on (x, y) at height h and yaw, the still 2.7 s later.
    $view = {
        param($x, $y, $yaw, $h, $name)
        $script:at += "$(& $f $script:t)=Contention.CameraLook $x $y $yaw"
        $script:at += "$(& $f ($script:t + 0.3))=Contention.CameraGame $h"
        $script:at += "$(& $f ($script:t + 3.0))=Shot"
        $script:names += $name
        $script:t += 4.0
    }
    & $view 0 16 -45 40 "sound_40"
    $at += "$(& $f $t)=Contention.LookDevImmobilised 1"
    $at += "$(& $f ($t + 0.2))=Contention.LookDevTrackSide 2"
    $at += "$(& $f ($t + 0.5))=Contention.LookDev 0 0"
    $t += 2.0
    foreach ($h in @(40, 150)) {
        & $view 0 16 -45 $h "immob_right_$h"
        & $view 0 16 -135 $h "immob_left_$h"
    }
    # The ADC tank with Codex's moving plates (#1187): the rack must stay on the mirrored hull.
    $at += "$(& $f $t)=Contention.LookDevColumn adc_mbt 2 60 0"
    $at += "$(& $f ($t + 0.5))=Contention.LookDev 0 0"
    $t += 2.0
    & $view 0 16 -45 40 "adc_immob_right_40"
    & $view 0 16 -135 40 "adc_immob_left_40"
    $run = Invoke-ContentionCapture -Out $Out -Name "tankstate" -Schedule $at -ShotNames $names -Seconds ([int]$t + 2) -LookDev `
        -LogPattern "Battle view: vehicle|look-dev column|Tracks off|LogMaterial|Error:" -Engine $Engine
    Write-Output "stills: $($run.Stills.Count) ($($names -join ', '))"
}
else {
    $spacing = 30
    $west = 430
    $lineY = 150
    $centre = $west + ($Pairs - 1) * $spacing / 2
    $at = @()
    if ($Layout -eq "teams") {
        for ($i = 0; $i -lt $Pairs; $i++) {
            $at += "$(& $f (50 + $i * 0.1))=Contention.Order spawn $Unit 1 $($west + $i * $spacing) $lineY"
        }
        $groups = @(@(700, 200), @(700, 40), @(720, 120))
        $k = 0
        foreach ($g in $groups) {
            for ($i = 0; $i -lt $Teams; $i++) {
                $at += "$(& $f (51 + $k * 0.1))=Contention.Order spawn adc_at_team 0 $($g[0] + $i * 12) $($g[1])"
                $k++
            }
        }
    }
    else {
        # duel: run_vehicle_damage_shots.ps1's act one, ADC tanks (adc_mbt, 10 hp: an EDP 125 mm round, 9 damage, leaves one
        # alive for its outcome) at y 140 and EDP tanks (<Unit>) 50 m north at y 190, 28 m apart from x 378.
        $spacing = 28
        $west = 378
        $lineY = 140
        $centre = $west + ($Pairs - 1) * $spacing / 2
        for ($i = 0; $i -lt $Pairs; $i++) {
            $at += "$(& $f (50 + $i * 0.1))=Contention.Order spawn adc_mbt 0 $($west + $i * $spacing) $lineY"
            $at += "$(& $f (50.5 + $i * 0.1))=Contention.Order spawn $Unit 1 $($west + $i * $spacing) 190"
        }
    }
    $at += @("46=Contention.CameraLook $centre $lineY -90", "46.5=Contention.CameraGame 40")
    $names = @()
    foreach ($v in $Views) {
        if ($v -notmatch '^([0-9]+(\.[0-9]+)?)=([a-z0-9_]+)(=(-?[0-9]+(\.[0-9]+)?),(-?[0-9]+(\.[0-9]+)?))?$') {
            throw "-Views entry '$v': expected <seconds>=<name>[=<x>,<y>]"
        }
        $time = [double]$Matches[1]
        $name = $Matches[3]
        $h = if ($name -match '150') { 150 } else { 40 }
        if ($Matches[4]) {
            $at += "$(& $f ($time - 3.0))=Contention.CameraLook $($Matches[5]) $($Matches[7]) -90"
        }
        $at += "$(& $f ($time - 2.5))=Contention.CameraGame $h"
        $at += "$(& $f $time)=Shot"
        $names += $name
    }
    $run = Invoke-ContentionCapture -Out $Out -Name "tankbattle" -Schedule $at -ShotNames $names -Seconds $Seconds `
        -GameArgs @("-UseFixedTimeStep", "-FPS=60") `
        -LogPattern "Battle view done|Track off|Tracks off|Vehicle damage|LogMaterial|Error:" -Engine $Engine
    Write-Output "stills: $($run.Stills.Count) ($($names -join ', '))"
}
