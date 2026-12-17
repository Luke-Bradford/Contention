# Building fire drawn from the sim (#1035, docs/design/building-fire.md 12): real fires, lit by the sim's own rules. On the slice map
# (greybox_01, scenario slice) player 0 gets a rifle squad that garrisons village_house_1 (building 3) and three guided 120 mm
# mortar sections (adc_guided_mortar: four rounds, 4 m final spread, 24 fire points a hit) that fire missions at village_barn
# (building 12, class upper: catches at 20), village_house_1 (shell: catches at 60, three hits) and village_house_4 (building 7,
# shell, the third fire of the budget). Everything drawn comes from the sim: the stages, the cloud, the roof contract, the badge,
# the countdown and the toasts. Slice scenario, fog off, off screen, below normal priority (ContentionCapture.ps1, #461).
#
# Two passes (the sim is deterministic: the same ticks repeat run to run):
#   -Calibrate      a short run that only logs "Fire: building N stage S (tick T)": read the stage 1 ticks of buildings 12 and 3
#   (default)       the shot list, timed from -BarnFireS and -HouseFireS (game seconds of those stage 1 ticks: tick / 20)
# The shot list: each building close (45 m) at each stage, the stage 3 fall as it happens, the countdown and the toasts over the
# garrisoned house, a 150 m view with the buildings overlay (F / ignite_points and the stage), and the budget: 5 burning wrecks
# (Contention.FxWreck) beside the three burning buildings at the slice camera, frame windows with the building fire drawn and
# hidden (Contention.BuildingFireFx 1 / 0, the same moment, in session).
# Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_building_fire_shots.ps1 -Out D:\Contention\work\1035\cal -Calibrate
#   & tools/unreal/run_building_fire_shots.ps1 -Out D:\Contention\work\1035\fire -BarnFireS 72.05 -HouseFireS 101.3
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [switch]$Calibrate,
    [double]$BarnFireS = 0,
    [double]$HouseFireS = 0,
    [string]$Name = "fire",
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$inv = [cultureinfo]::InvariantCulture
function F([double]$v) { $v.ToString("0.0#", $inv) }

$scenario = Get-Content (Join-Path $PSScriptRoot "..\..\data\maps\greybox_01\scenario_slice.json") -Raw | ConvertFrom-Json
$rifle = @($scenario.forces).Count   # the first spawned squad: after the scenario's own
$mortarBarn = $rifle + 1; $mortarHouse = $rifle + 2; $mortarThird = $rifle + 3
# Building centres (sim metres, map.json polygons) and the mortars' line, 250-350 m south (over min_range_m 200).
$house = @(488, 466); $barn = @(562, 540); $third = @(536, 472)
$schedule = @(
    "5=Contention.Order spawn adc_rifle_squad 0 $($house[0]) $($house[1] - 14)",
    "5.5=Contention.Order spawn adc_guided_mortar 0 500 200",
    "6=Contention.Order spawn adc_guided_mortar 0 520 200",
    "6.5=Contention.Order spawn adc_guided_mortar 0 540 200",
    "20=Contention.Select $rifle", "20.5=Contention.Garrison $($house[0]) $($house[1])",
    "40=Contention.Order mission $mortarBarn $($barn[0]) $($barn[1])",
    "40.3=Contention.Order mission $mortarHouse $($house[0]) $($house[1])",
    "40.6=Contention.Order mission $mortarThird $($third[0]) $($third[1])"
)
$logPattern = "Fire:|Building|Orders|Garrison|Frame window|hash|fps|burnt|Error"
if ($Calibrate) {
    # Repeat the missions in case a round falls outside; the log has every stage tick.
    $schedule += @("100=Contention.Order mission $mortarHouse $($house[0]) $($house[1])",
        "100.3=Contention.Order mission $mortarThird $($third[0]) $($third[1])",
        "120=Contention.CameraPreset rts150", "120.3=Contention.CameraLook 525 500 -90", "125=Shot showui")
    $null = Invoke-ContentionCapture -Out $Out -Name "$($Name)_cal" -Schedule $schedule -ShotNames @("cal_150m") -Seconds 170 `
        -GameArgs @("-ContentionScenario=slice", "-ContentionNoFog") -LogPattern $logPattern -Engine $Engine
    return
}
if ($BarnFireS -le 0 -or $HouseFireS -le 0) { throw "give -BarnFireS and -HouseFireS from a -Calibrate run's 'Fire: building 12/3 stage 1 (tick T)' lines (T / 20)" }
$schedule += @("100=Contention.Order mission $mortarHouse $($house[0]) $($house[1])",
    "100.3=Contention.Order mission $mortarThird $($third[0]) $($third[1])")
# Ages of the shots after each building's stage 1 (building_fire: upper 10 / 120 / 600 s, shell 30 / 240 / 480 s).
$shots = @(
    @{ B = "barn"; Age = 4; Tag = "barn_s1_burning" },
    @{ B = "barn"; Age = 40; Tag = "barn_s2_untenable" },
    @{ B = "barn"; Age = 120.6; Tag = "barn_s3_roof_falls" },
    @{ B = "barn"; Age = 200; Tag = "barn_s3_fallen" },
    @{ B = "barn"; Age = 606; Tag = "barn_s4_out" },
    @{ B = "house"; Age = 12; Tag = "house_s1_countdown"; Ui = $true },
    @{ B = "house"; Age = 31; Tag = "house_s2_driven_out"; Ui = $true },
    @{ B = "house"; Age = 90; Tag = "house_s2_untenable" },
    @{ B = "house"; Age = 240.6; Tag = "house_s3_roof_falls" },
    @{ B = "house"; Age = 320; Tag = "house_s3_fallen" },
    @{ B = "house"; Age = 486; Tag = "house_s4_out" }
)
$timed = foreach ($s in $shots) {
    $t = ($(if ($s.B -eq "barn") { $BarnFireS } else { $HouseFireS })) + $s.Age
    [pscustomobject]@{ T = [math]::Round($t, 1); B = $s.B; Tag = $s.Tag; Ui = [bool]$s.Ui }
}
$timed = @($timed | Sort-Object T)
# Two views need their own camera moves: a shot within 1.6 s of the one before waits (the stage it shows lasts tens of seconds).
for ($i = 1; $i -lt $timed.Count; $i++) {
    if ($timed[$i].T - $timed[$i - 1].T -lt 1.6) { $timed[$i].T = [math]::Round($timed[$i - 1].T + 1.6, 1) }
}
foreach ($s in $timed) {
    $at = if ($s.B -eq "barn") { $barn } else { $house }
    $schedule += @("$(F ($s.T - 1.2))=Contention.CameraPreset off", "$(F ($s.T - 1.0))=Contention.CameraLook $($at[0]) $($at[1]) -90",
        "$(F ($s.T - 0.8))=Contention.CameraHeight 45", "$(F ($s.T - 0.6))=Contention.CameraPitch -45",
        "$(F $s.T)=Shot$(if ($s.Ui) { ' showui' })")
}
# The 150 m view with the buildings overlay and the fire budget, once all three burn (the house's stage 2, before its fall).
$budget = [math]::Round([math]::Max($BarnFireS + 60, $HouseFireS + 140), 1)
while (@($timed | Where-Object { $_.T -ge $budget - 4 -and $_.T -le $budget + 48 }).Count -gt 0) { $budget += 5 }
$schedule += @("$(F ($budget - 3))=Contention.FxWreck brew 470 500", "$(F ($budget - 2.9))=Contention.FxWreck brew 505 515",
    "$(F ($budget - 2.8))=Contention.FxWreck brew 515 485", "$(F ($budget - 2.7))=Contention.FxWreck brew 550 505",
    "$(F ($budget - 2.6))=Contention.FxWreck brew 575 520",
    "$(F ($budget - 2))=Contention.CameraGame 150", "$(F ($budget - 1.8))=Contention.CameraLook 525 500 -90",
    "$(F ($budget + 2))=Contention.FrameWindow 10 fire_on",
    "$(F ($budget + 13))=Contention.BuildingFireFx 0", "$(F ($budget + 16))=Contention.FrameWindow 10 fire_off",
    "$(F ($budget + 27))=Contention.BuildingFireFx 1", "$(F ($budget + 30))=Contention.FrameWindow 10 fire_on_again",
    "$(F ($budget + 42))=Shot", "$(F ($budget + 43))=Contention.Overlay buildings", "$(F ($budget + 44))=Shot showui",
    "$(F ($budget + 45))=Contention.Overlay -buildings")
# The schedule in time order, and the shot names in the same order as its Shot entries.
$all = @($schedule | Sort-Object { [double](($_ -split '=', 2)[0]) })
$byTime = @()
foreach ($s in $timed) { $byTime += [pscustomobject]@{ T = $s.T; N = $s.Tag } }
$byTime += [pscustomobject]@{ T = $budget + 42; N = "budget_150m" }
$byTime += [pscustomobject]@{ T = $budget + 44; N = "overlay_150m" }
$shotNames = @($byTime | Sort-Object T | ForEach-Object { $_.N })
$end = [math]::Ceiling([math]::Max($BarnFireS + 612, [math]::Max($HouseFireS + 492, $budget + 48)))
$null = Invoke-ContentionCapture -Out $Out -Name $Name -Schedule $all -ShotNames $shotNames -Seconds $end -MaxFps 0 `
    -GameArgs @("-ContentionScenario=slice", "-ContentionNoFog") -LogPattern $logPattern -Engine $Engine
