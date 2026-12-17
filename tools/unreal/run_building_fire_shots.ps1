# Building fire drawn from the sim (#1035, docs/design/building-fire.md 12): real fires, lit and spread by the sim's own rules. On
# the slice map (greybox_01, scenario slice, AI off) player 0 gets two guided 120 mm mortar sections (adc_guided_mortar: four
# rounds, 24 fire points a hit) that fire missions at village_house_1 (building 3, class shell: catches at 60) and village_house_5
# (building 9, shell). A guided round lands within 4 m only when its aim point is observed at launch (else 60 m: indirect-fire.md
# 3.3), so a rifle squad garrisons house 1 and watches it from inside, and another watches house 5 from 40 m east (the barn
# refuses a garrison: the sim drops the order). At stage 2 house 1's fire drives its garrison out: the countdown, the "on fire"
# and "driven out by fire" toasts are the sim's own. When house 5's roof falls (240 s after it caught) the fire spreads to
# village_barn (building 12, upper, 11.4 m away: building-fire.md 13 example 5). Nobody stands in the village point (512, 520,
# 30 m: house 5 is inside it), so no side holds more points and no tickets bleed: the match runs past the last stage.
# Everything drawn comes from the sim: the stages, the cloud, the roof contract, the badge, the countdown and the toasts. Fog off,
# off screen, below normal priority (ContentionCapture.ps1, #461).
#
# Three passes with the same sim commands (the sim is deterministic: the same ticks repeat run to run; camera, selection, cursor,
# shots, FxWreck and the BuildingFireFx switch are presentation only):
#   -Calibrate      logs "Fire: building N stage S (tick T)" to 380 s: read the stage 1 ticks of buildings 3 and 12
#   (default)       the shot list, timed from -HouseFireS and -BarnFireS (game seconds of those stage 1 ticks: tick / 20):
#                   village_house_1 and village_barn close (45 m) at each stage, the stage 3 fall as it happens, house 1's
#                   countdown, toasts and the Garrison cursor over it
#   -Budget         the same times; once all three burn: 5 burning wrecks (Contention.FxWreck) beside them in the slice camera's
#                   view (150 m), frame windows with the building fire drawn, hidden and drawn again (Contention.BuildingFireFx
#                   1 / 0, the same moment, in session), and the 150 m view with and without the buildings overlay
#                   (F / ignite_points and the stage)
# Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_building_fire_shots.ps1 -Out D:\Contention\work\1035\cal -Calibrate
#   & tools/unreal/run_building_fire_shots.ps1 -Out D:\Contention\work\1035\fire -HouseFireS 137.8 -BarnFireS 318.3
#   & tools/unreal/run_building_fire_shots.ps1 -Out D:\Contention\work\1035\budget -HouseFireS 137.8 -BarnFireS 318.3 -Budget
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [switch]$Calibrate,
    [switch]$Budget,
    [double]$HouseFireS = 0,
    [double]$BarnFireS = 0,
    [string]$Name = "fire",
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$inv = [cultureinfo]::InvariantCulture
function F([double]$v) { $v.ToString("0.0#", $inv) }

$scenario = Get-Content (Join-Path $PSScriptRoot "..\..\data\maps\greybox_01\scenario_slice.json") -Raw | ConvertFrom-Json
$cursorSquad = @($scenario.forces).Count   # the first spawned squad: after the scenario's own
$watchHouse = $cursorSquad + 1; $watchHouse5 = $cursorSquad + 2; $mortarHouse = $cursorSquad + 3; $mortarHouse5 = $cursorSquad + 4
# Building centres (sim metres, map.json polygons), and house 5's aim on its east side, toward its watcher; the mortars 270-330 m
# south (over min_range_m 200).
$house = @(488, 466); $barn = @(562, 540); $house5 = @(540, 530)
# The sim commands: the same in both passes, so the fires catch on the same ticks. The first squad stands idle 58 m east of the
# barn, away from the fire: it is the selection for the Garrison cursor shot. The third is house 5's watcher.
$schedule = @(
    "5=Contention.Order spawn adc_rifle_squad 0 620 540",
    "5.3=Contention.Order spawn adc_rifle_squad 0 488 452",
    "5.6=Contention.Order spawn adc_rifle_squad 0 580 525",
    "5.9=Contention.Order spawn adc_guided_mortar 0 500 200",
    "6.2=Contention.Order spawn adc_guided_mortar 0 540 200",
    "15=Contention.Order garrison $watchHouse $($house[0]) $($house[1])",
    "40=Contention.Order mission $mortarHouse $($house[0]) $($house[1])",
    "40.3=Contention.Order mission $mortarHouse5 $($house5[0]) $($house5[1])",
    "100=Contention.Order mission $mortarHouse $($house[0]) $($house[1])",
    "100.3=Contention.Order mission $mortarHouse5 $($house5[0]) $($house5[1])"
)
$gameArgs = @("-ContentionScenario=slice", "-ContentionNoFog", "-ContentionNoAI")
$logPattern = "Fire:|Building|Orders|Garrison|Frame window|hash|fps|burnt|Error"
if ($Calibrate) {
    $schedule += @("230=Contention.CameraPreset rts150", "230.3=Contention.CameraLook 525 500 -90", "235=Shot showui",
        "370=Shot showui")
    $null = Invoke-ContentionCapture -Out $Out -Name "$($Name)_cal" -Schedule $schedule -ShotNames @("cal_235s", "cal_370s") -Seconds 380 `
        -GameArgs $gameArgs -LogPattern $logPattern -Engine $Engine
    return
}
if ($HouseFireS -le 0 -or $BarnFireS -le $HouseFireS) {
    throw "give -HouseFireS and -BarnFireS from a -Calibrate run's 'Fire: building 3 / 12 stage 1 (tick T)' lines (T / 20)"
}
if ($Budget) {
    # 20 s after the barn caught, while all three burn (house 5 goes out 480 s after it caught, i.e. BarnFireS + 240): 5 burning
    # wrecks in the slice camera's view, frame windows with the building fire drawn, hidden, drawn again, then the 150 m view and
    # the same with the buildings overlay.
    $at = [math]::Round($BarnFireS + 20, 1)
    if ($at + 37 -ge [math]::Min($HouseFireS + 480, $BarnFireS + 240)) {
        throw "the budget needs 37 s while house 1 and house 5 still burn: check the fire times"
    }
    $schedule += @("$(F ($at - 3))=Contention.FxWreck brew 470 500", "$(F ($at - 2.9))=Contention.FxWreck brew 505 515",
        "$(F ($at - 2.8))=Contention.FxWreck brew 515 485", "$(F ($at - 2.7))=Contention.FxWreck brew 585 505",
        "$(F ($at - 2.6))=Contention.FxWreck brew 590 470",
        "$(F ($at - 2))=Contention.CameraGame 150", "$(F ($at - 1.8))=Contention.CameraLook 525 500 -90",
        "$(F ($at + 2))=Contention.FrameWindow 8 fire_on",
        "$(F ($at + 11))=Contention.BuildingFireFx 0", "$(F ($at + 13))=Contention.FrameWindow 8 fire_off",
        "$(F ($at + 22))=Contention.BuildingFireFx 1", "$(F ($at + 24))=Contention.FrameWindow 8 fire_on_again",
        "$(F ($at + 33))=Shot", "$(F ($at + 34))=Contention.Overlay +buildings", "$(F ($at + 35))=Shot showui",
        "$(F ($at + 36))=Contention.Overlay -buildings")
    $null = Invoke-ContentionCapture -Out $Out -Name "$($Name)_budget" -Schedule $schedule -ShotNames @("budget_150m", "overlay_150m") `
        -Seconds ([math]::Ceiling($at + 39)) -MaxFps 0 -GameArgs $gameArgs -LogPattern $logPattern -Engine $Engine
    return
}
# Ages of the shots after each building's stage 1 (building_fire: shell 30 / 240 / 480 s, upper 10 / 120 / 600 s). House 1's
# garrison leaves at stage 2 (30 s): the countdown before, the toasts just after. Cursor: the idle squad selected and the pointer on
# house 1 (the Garrison cursor reads ON FIRE).
$shots = @(
    @{ B = "house"; Age = 12; Tag = "house_s1_countdown"; Ui = $true },
    @{ B = "house"; Age = 31.5; Tag = "house_s2_driven_out"; Ui = $true },
    @{ B = "house"; Age = 60; Tag = "house_s2_cursor"; Ui = $true; Cursor = $true },
    @{ B = "house"; Age = 90; Tag = "house_s2_untenable" },
    @{ B = "house"; Age = 240.6; Tag = "house_s3_roof_falls" },
    @{ B = "house"; Age = 320; Tag = "house_s3_fallen" },
    @{ B = "house"; Age = 486; Tag = "house_s4_out" },
    @{ B = "barn"; Age = 4; Tag = "barn_s1_burning" },
    @{ B = "barn"; Age = 40; Tag = "barn_s2_untenable" },
    @{ B = "barn"; Age = 120.6; Tag = "barn_s3_roof_falls" },
    @{ B = "barn"; Age = 200; Tag = "barn_s3_fallen" },
    @{ B = "barn"; Age = 606; Tag = "barn_s4_out" }
)
$timed = foreach ($s in $shots) {
    $t = ($(if ($s.B -eq "barn") { $BarnFireS } else { $HouseFireS })) + $s.Age
    [pscustomobject]@{ T = [math]::Round($t, 1); B = $s.B; Tag = $s.Tag; Ui = [bool]$s.Ui; Cursor = [bool]$s.Cursor }
}
$timed = @($timed | Sort-Object T)
# Two views need their own camera moves: a shot within 1.6 s of the one before waits (the stage it shows lasts tens of seconds).
for ($i = 1; $i -lt $timed.Count; $i++) {
    if ($timed[$i].T - $timed[$i - 1].T -lt 1.6) { $timed[$i].T = [math]::Round($timed[$i - 1].T + 1.6, 1) }
}
foreach ($s in $timed) {
    $at = if ($s.B -eq "barn") { $barn } else { $house }
    $schedule += @("$(F ($s.T - 1.2))=Contention.CameraPreset off", "$(F ($s.T - 1.0))=Contention.CameraLook $($at[0]) $($at[1]) -90",
        "$(F ($s.T - 0.8))=Contention.CameraHeight 45", "$(F ($s.T - 0.6))=Contention.CameraPitch -45")
    if ($s.Cursor) {
        $schedule += @("$(F ($s.T - 0.5))=Contention.Select $cursorSquad", "$(F ($s.T - 0.3))=Contention.CursorAtGround $($at[0]) $($at[1])")
    }
    $schedule += "$(F $s.T)=Shot$(if ($s.Ui) { ' showui' })"
}
# The schedule in time order, and the shot names in the same order as its Shot entries.
$all = @($schedule | Sort-Object { [double](($_ -split '=', 2)[0]) })
$shotNames = @($timed | ForEach-Object { $_.Tag })
$end = [math]::Ceiling([math]::Max($BarnFireS + 612, $HouseFireS + 492))
$null = Invoke-ContentionCapture -Out $Out -Name $Name -Schedule $all -ShotNames $shotNames -Seconds $end -MaxFps 0 `
    -GameArgs $gameArgs -LogPattern $logPattern -Engine $Engine
