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
# shots, FxWreck, BuildingState, BuildingModels and the BurntRuin switch are presentation only):
#   -Calibrate      logs "Fire: building N stage S (tick T)" to 380 s: read the stage 1 ticks of buildings 3 and 12
#   (default)       the shot list, timed from -HouseFireS and -BarnFireS (game seconds of those stage 1 ticks: tick / 20):
#                   village_house_1 and village_barn close (45 m) at each stage, the stage 3 fall as it happens, house 1's
#                   countdown, toasts and the Garrison cursor over it. #1073 adds: house 1 fallen with the flat char fallback
#                   (Contention.BurntRuin 0) beside the burnt kit; a cold house (village_house_2, drawn in state 3 by
#                   Contention.BuildingState, no fire: normal ruin materials, no window fire); the barn fallen again after every
#                   building is drawn anew (Contention.BuildingModels 0 then 1: the burnt materials and the kit's window anchors
#                   are made again)
#   -Budget         the same times; while all three burn at stage 3 (on Codex's burnt materials, #1073): 5 burning wrecks
#                   (Contention.FxWreck) beside them, then at the slice camera's 150 m and at 40 m (between house 5 and the barn)
#                   frame windows with the burnt materials, the flat fallback and the burnt materials again (Contention.BurntRuin
#                   1 / 0 / 1, the same moment, in session, the effects held as they are), and the 150 m view with and without the
#                   buildings overlay (F / ignite_points and the stage)
#   -Column         #1106 (Codex's volume column, ContentionRoofColumn): while all three burn (the barn caught, house 5 not yet
#                   out) and 5 wrecks burn beside them, at 150 m over the village and at 40 m between house 5 and the barn: frame
#                   windows with no column (Contention.RoofColumn -1), M_RoofPlume (1), M_RoofSmoke (2) and #1035's puffs (0,
#                   after 18 s for the puffs to build), the same moment, in session; an "after" still (M_RoofPlume) and a "before"
#                   still (puffs) of each view; the overhead stress view (150 m, straight down) before and after. House 1 is
#                   drawn on its intact model throughout (Contention.BuildingState 3 0: look-dev, the sim's damage and fire are
#                   untouched), so its column rises from Codex's measured root (house 5 stands on the ruin kit and the barn has no
#                   model: both on the #1035 point). Then house 1's column close, with -HouseRoot (its "Fire: building 3 column
#                   root ... measured" line, as sim metres and metres up): an eye 10 m over the root flown across the leaning plume
#                   and out again (looking back at it) and an orbit 20 m round it, with the near fade (Contention.RoofColumnNearFade
#                   1) and without (0)
#   -Column -CostOnly  the frame windows only, repeated: no column, M_RoofPlume and M_RoofSmoke in turn, three rounds at each
#                   height, and one "after" still per view
#   -Hearth 0|1     #1105 (Codex's window fire and fallen roof packs, ContentionHearth): sets Contention.Hearth from the start, so
#                   the default shot list runs once without the packs ("before": flipbook flames, rectangular soot, the roof
#                   flame) and once with them ("after"). The default list adds an oblique pair per building at stage 2: 150 m
#                   from its long south wall, 45 deg up and 45 deg round (60 deg off the wall's normal), game field of view,
#                   two frames 0.25 s apart (pane flicker shows as a difference between them)
#   -Budget -HearthAB  the budget views toggle Contention.Hearth 1 / 0 / 1 in place of Contention.BurntRuin
#   -Roof           #1162 (Codex's roof fire at collapse, #1150, tools/art/court/FLARE.md): house 1 and the barn at stage 3, their
#                   fallen bays burning under the column, from the game camera at 40 m (two frames 0.25 s apart: the embers rise
#                   between them) and at 150 m. Run it before and after setup_hearth.py / setup_roof_column.py; no wrecks, so
#                   nothing but the building's own fire is in the frame (-Budget times the burning block)
# Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_building_fire_shots.ps1 -Out D:\Contention\work\1035\cal -Calibrate
#   & tools/unreal/run_building_fire_shots.ps1 -Out D:\Contention\work\1035\fire -HouseFireS 137.8 -BarnFireS 318.3
#   & tools/unreal/run_building_fire_shots.ps1 -Out D:\Contention\work\1035\budget -HouseFireS 137.8 -BarnFireS 318.3 -Budget
#   & tools/unreal/run_building_fire_shots.ps1 -Out D:\Contention\work\1106\column -HouseFireS 137.8 -BarnFireS 318.3 -Column `
#       -HouseRoot 489,467,6
#   & tools/unreal/run_building_fire_shots.ps1 -Out D:\Contention\work\1105\after -HouseFireS 137.8 -BarnFireS 318.3 -Hearth 1
#   & tools/unreal/run_building_fire_shots.ps1 -Out D:\Contention\work\1105\budget -HouseFireS 137.8 -BarnFireS 318.3 -Budget -HearthAB
#   & tools/unreal/run_building_fire_shots.ps1 -Out D:\Contention\work\1162\after -HouseFireS 137.8 -BarnFireS 318.3 -Roof
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [switch]$Calibrate,
    [switch]$Budget,
    [switch]$Column,
    [switch]$CostOnly,
    [switch]$HearthAB,
    [switch]$Roof,
    [int]$Hearth = -1,
    [double[]]$HouseRoot = @(),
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
$logPattern = "Fire:|Building|Orders|Garrison|Frame window|hash|fps|burnt|hearth|gable|Error"
if ($Hearth -ge 0) { $schedule += "1=Contention.Hearth $Hearth" }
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
    # 125 s after the barn caught, all three are at stage 3 (house 1 falls 240 s after it caught, the barn 120 s after; house 5
    # goes out 480 s after it caught, i.e. BarnFireS + 240): every burning building wears the burnt materials. 5 burning wrecks in
    # the village, then at 150 m and 40 m: frame windows with the burnt materials, the flat fallback and the burnt materials again.
    $at = [math]::Round($BarnFireS + 125, 1)
    # Each view: the camera moves 2 s before it, three 8 s windows and a shot over 33 s; the next view's move comes after that shot.
    $step = 36
    if ($at -lt $HouseFireS + 241 -or $at + 2 * $step + 4 -ge [math]::Min($HouseFireS + 480, $BarnFireS + 240)) {
        throw "the budget needs $(2 * $step + 4) s with house 1, house 5 and the barn all at stage 3: check the fire times"
    }
    $schedule += @("$(F ($at - 3))=Contention.FxWreck brew 470 500", "$(F ($at - 2.9))=Contention.FxWreck brew 505 515",
        "$(F ($at - 2.8))=Contention.FxWreck brew 515 485", "$(F ($at - 2.7))=Contention.FxWreck brew 585 505",
        "$(F ($at - 2.6))=Contention.FxWreck brew 590 470")
    # 150 m: the slice camera over the village (all three and the wrecks in view); 40 m: between house 5 and the barn (both in view).
    foreach ($view in @(@{ T = $at; H = 150; At = "525 500" }, @{ T = $at + $step; H = 40; At = "551 533" })) {
        $t = $view.T; $h = $view.H
        # -HearthAB: the same windows with Codex's window fire and fallen roof on, off and on again (#1105).
        $toggle = if ($HearthAB) { "Contention.Hearth" } else { "Contention.BurntRuin" }
        $arm = if ($HearthAB) { "hearth" } else { "burnt" }
        $schedule += @("$(F ($t - 2))=Contention.CameraGame $h", "$(F ($t - 1.8))=Contention.CameraLook $($view.At) -90",
            "$(F ($t + 2))=Contention.FrameWindow 8 $($arm)_on_$($h)m",
            "$(F ($t + 11))=$toggle 0", "$(F ($t + 13))=Contention.FrameWindow 8 $($arm)_off_$($h)m",
            "$(F ($t + 22))=$toggle 1", "$(F ($t + 24))=Contention.FrameWindow 8 $($arm)_on_again_$($h)m",
            "$(F ($t + 33))=Shot")
    }
    $o = $at + 2 * $step
    $schedule += @("$(F ($o - 2))=Contention.CameraGame 150", "$(F ($o - 1.8))=Contention.CameraLook 525 500 -90",
        "$(F ($o + 1))=Contention.Overlay +buildings", "$(F ($o + 2))=Shot showui", "$(F ($o + 3))=Contention.Overlay -buildings")
    $all = @($schedule | Sort-Object { [double](($_ -split '=', 2)[0]) })
    $null = Invoke-ContentionCapture -Out $Out -Name "$($Name)_budget" -Schedule $all -ShotNames @("budget_150m", "budget_40m", "overlay_150m") `
        -Seconds ([math]::Ceiling($o + 5)) -MaxFps 0 -GameArgs $gameArgs -LogPattern $logPattern -Engine $Engine
    return
}
if ($Roof) {
    # Stage 3 runs from the roof's fall (house 1: 240 s after it caught, the barn: 120 s) until it goes out (480 / 600 s): 20 s after
    # the fall the bays have caught and the plume has built. Each view: the camera 2 s before it, then its shots.
    $names = @()
    foreach ($b in @(@{ T = $HouseFireS + 260; At = $house; Tag = "house" }, @{ T = $BarnFireS + 140; At = $barn; Tag = "barn" })) {
        $t = [math]::Round($b.T, 1)
        $look = "$($b.At[0]) $($b.At[1]) -90"
        $schedule += @("$(F ($t - 2))=Contention.CameraGame 40", "$(F ($t - 1.8))=Contention.CameraLook $look",
            "$(F $t)=Shot", "$(F ($t + 0.25))=Shot",
            "$(F ($t + 1))=Contention.CameraGame 150", "$(F ($t + 1.2))=Contention.CameraLook $look", "$(F ($t + 3))=Shot")
        $names += @("$($b.Tag)_s3_40m_a", "$($b.Tag)_s3_40m_b", "$($b.Tag)_s3_150m")
    }
    if ($HouseFireS + 263 -ge $BarnFireS + 138) { throw "the house views run into the barn's: check the fire times" }
    $all = @($schedule | Sort-Object { [double](($_ -split '=', 2)[0]) })
    $null = Invoke-ContentionCapture -Out $Out -Name "$($Name)_roof" -Schedule $all -ShotNames $names `
        -Seconds ([math]::Ceiling($BarnFireS + 145)) -MaxFps 0 -GameArgs $gameArgs -LogPattern "$logPattern|column|RoofColumn" -Engine $Engine
    return
}
if ($Column) {
    if ($HouseRoot.Count -ne 3) { throw "give -HouseRoot x,y,z (sim metres and metres up) from a run's 'Fire: building 3 column root' line" }
    # All three burn from the barn's stage 1 until house 5 goes out (BarnFireS + 240): 5 wrecks first, then each view 84 s.
    $t0 = [math]::Round($BarnFireS + 22, 1)
    $step = 84
    if ($t0 + 2 * $step + 25 -ge $BarnFireS + 240) { throw "the column views need 3 fires burning for $(2 * $step + 25) s: check the fire times" }
    $schedule += @("$(F ($t0 - 4))=Contention.FxWreck brew 470 500", "$(F ($t0 - 3.9))=Contention.FxWreck brew 505 515",
        "$(F ($t0 - 3.8))=Contention.FxWreck brew 515 485", "$(F ($t0 - 3.7))=Contention.FxWreck brew 585 505",
        "$(F ($t0 - 3.6))=Contention.FxWreck brew 590 470")
    $names = @()
    $schedule += "$(F ($t0 - 30))=Contention.BuildingState 3 0"
    if ($CostOnly) {
        # Frame-time repeats: per view no column, M_RoofPlume and M_RoofSmoke in turn, three rounds of 8 s windows (no puffs, so no
        # lead-in), then one "after" still; the next view's camera moves after that still.
        $t = $t0
        foreach ($view in @(@{ H = 150; At = "525 500" }, @{ H = 40; At = "551 533" })) {
            $h = $view.H
            $schedule += @("$(F ($t - 2))=Contention.CameraGame $h", "$(F ($t - 1.8))=Contention.CameraLook $($view.At) -90")
            $k = $t
            foreach ($round in 1..3) {
                foreach ($arm in @(@{ V = -1; N = "none" }, @{ V = 1; N = "plume" }, @{ V = 2; N = "smoke" })) {
                    $schedule += @("$(F $k)=Contention.RoofColumn $($arm.V)", "$(F ($k + 1))=Contention.FrameWindow 8 column_$($arm.N)_$($h)m_$round")
                    $k += 10
                }
            }
            $schedule += @("$(F $k)=Contention.RoofColumn 1", "$(F ($k + 1))=Shot")
            $names += "cost_after_$($h)m"
            $t = $k + 4
        }
        if ($t -ge $BarnFireS + 240) { throw "the cost rounds run past house 5's fire (out at BarnFireS + 240)" }
        $all = @($schedule | Sort-Object { [double](($_ -split '=', 2)[0]) })
        $null = Invoke-ContentionCapture -Out $Out -Name "$($Name)_column_cost" -Schedule $all -ShotNames $names `
            -Seconds ([math]::Ceiling($t)) -MaxFps 0 -GameArgs $gameArgs -LogPattern "$logPattern|column|RoofColumn" -Engine $Engine
        return
    }
    # Each view: no column from 20 s before (old puffs gone), the camera 2 s before, then 8 s windows; the "after" still between the
    # plume and smoke windows; the puffs get 18 s to build (a puff lives up to 18.4 s) before their window and the "before" still.
    foreach ($view in @(@{ T = $t0; H = 150; At = "525 500" }, @{ T = $t0 + $step; H = 40; At = "551 533" })) {
        $t = $view.T; $h = $view.H
        $schedule += @("$(F ($t - 20))=Contention.RoofColumn -1", "$(F ($t - 2))=Contention.CameraGame $h",
            "$(F ($t - 1.8))=Contention.CameraLook $($view.At) -90",
            "$(F ($t + 2))=Contention.FrameWindow 8 column_none_$($h)m",
            "$(F ($t + 11))=Contention.RoofColumn 1", "$(F ($t + 13))=Contention.FrameWindow 8 column_plume_$($h)m",
            "$(F ($t + 22))=Shot",
            "$(F ($t + 23))=Contention.RoofColumn 2", "$(F ($t + 25))=Contention.FrameWindow 8 column_smoke_$($h)m",
            "$(F ($t + 34))=Contention.RoofColumn 0", "$(F ($t + 52))=Contention.FrameWindow 8 column_puffs_$($h)m",
            "$(F ($t + 61))=Shot")
        $names += @("after_$($h)m", "before_$($h)m")
    }
    # Overhead stress view: all fires and wrecks from straight above; the puffs are built (RoofColumn 0 since the 40 m view).
    $o = $t0 + 2 * $step
    $schedule += @("$(F ($o - 2))=Contention.CameraTo 0 525 500 150 -90 -89", "$(F ($o + 1))=Shot",
        "$(F ($o + 2))=Contention.RoofColumn 1", "$(F ($o + 21))=Shot")
    $names += @("before_overhead", "after_overhead")
    # House 1's column close: the axis leans with the wind (vfx.json brew_up: 3 m/s toward 60 deg, so along sim (0.866, 0.5)) by
    # wind / rise (3 / 4.5) per metre of rise. Eye 10 m over the root, on the axis' point at that height.
    $lean = 3.0 / 4.5; $w = @(0.866, 0.5); $p = @(-0.5, 0.866)
    $ax = $HouseRoot[0] + $lean * 10 * $w[0]; $ay = $HouseRoot[1] + $lean * 10 * $w[1]; $z = $HouseRoot[2] + 10
    # Sim direction (dx, dy) to the camera's yaw (yaw 0 looks east, -90 north).
    function Yaw([double]$dx, [double]$dy) { [math]::Atan2(-$dy, $dx) * 180 / [math]::PI }
    $c = $o + 24
    foreach ($fade in 1, 0) {
        $schedule += "$(F $c)=Contention.RoofColumnNearFade $fade"
        $c += 1
        # Across: from 28 m on one side to 28 m on the other, looking ahead until the axis, then back at it.
        foreach ($d in -28, -14, -6, 0, 6, 14, 28) {
            $ex = $ax + $d * $p[0]; $ey = $ay + $d * $p[1]
            $yaw = if ($d -le 0) { Yaw $p[0] $p[1] } else { Yaw (-$p[0]) (-$p[1]) }
            $schedule += @("$(F $c)=Contention.CameraMatch $(F $ex) $(F $ey) $(F $z) -5 $(F $yaw) 60", "$(F ($c + 0.6))=Shot")
            $names += "near_fade$($fade)_across_$($d)m"
            $c += 1.6
        }
        # Round it at 20 m, looking at the axis.
        foreach ($a in 0, 90, 180, 270) {
            $r = $a * [math]::PI / 180
            $ex = $ax + 20 * [math]::Cos($r); $ey = $ay + 20 * [math]::Sin($r)
            $schedule += @("$(F $c)=Contention.CameraMatch $(F $ex) $(F $ey) $(F $z) -5 $(F (Yaw ($ax - $ex) ($ay - $ey))) 60",
                "$(F ($c + 0.6))=Shot")
            $names += "near_fade$($fade)_orbit_$($a)"
            $c += 1.6
        }
    }
    $schedule += @("$(F $c)=Contention.CameraMatch off", "$(F ($c + 0.2))=Contention.RoofColumnNearFade 1",
        "$(F ($c + 0.4))=Contention.BuildingState 3 -1")
    if ($c -ge $HouseFireS + 478) { throw "house 1's column views run past its stage 3 (out 480 s after it caught)" }
    $all = @($schedule | Sort-Object { [double](($_ -split '=', 2)[0]) })
    $null = Invoke-ContentionCapture -Out $Out -Name "$($Name)_column" -Schedule $all -ShotNames $names `
        -Seconds ([math]::Ceiling($c + 3)) -MaxFps 0 -GameArgs $gameArgs -LogPattern "$logPattern|column|RoofColumn|CameraMatch" -Engine $Engine
    return
}
# Ages of the shots after each building's stage 1 (building_fire: shell 30 / 240 / 480 s, upper 10 / 120 / 600 s). House 1's
# garrison leaves at stage 2 (30 s): the countdown before, the toasts just after. Cursor: the idle squad selected and the pointer on
# house 1 (the Garrison cursor reads ON FIRE). Pre and Post: look-dev commands this many seconds before and after the shot (#1073).
$house2 = @(489, 492); $house2Index = 4   # village_house_2: no fire in this battle
$shots = @(
    @{ B = "house"; Age = 12; Tag = "house_s1_countdown"; Ui = $true },
    @{ B = "house"; Age = 31.5; Tag = "house_s2_driven_out"; Ui = $true },
    @{ B = "house"; Age = 60; Tag = "house_s2_cursor"; Ui = $true; Cursor = $true },
    @{ B = "house"; Age = 90; Tag = "house_s2_untenable" },
    @{ B = "house"; Age = 240.6; Tag = "house_s3_roof_falls" },
    @{ B = "house"; Age = 320; Tag = "house_s3_fallen" },
    @{ B = "house"; Age = 323; Tag = "house_s3_fallen_flat"; Pre = @{ -0.4 = "Contention.BurntRuin 0" }; Post = @{ 0.4 = "Contention.BurntRuin 1" } },
    @{ B = "house2"; Age = 330; Tag = "cold_house2_s3"; Pre = @{ -1.5 = "Contention.BuildingState $house2Index 3" };
       Post = @{ 0.4 = "Contention.BuildingState $house2Index -1" } },
    @{ B = "house"; Age = 486; Tag = "house_s4_out" },
    @{ B = "barn"; Age = 4; Tag = "barn_s1_burning" },
    @{ B = "barn"; Age = 40; Tag = "barn_s2_untenable" },
    @{ B = "barn"; Age = 120.6; Tag = "barn_s3_roof_falls" },
    @{ B = "barn"; Age = 200; Tag = "barn_s3_fallen" },
    @{ B = "barn"; Age = 205; Tag = "barn_s3_redrawn"; Pre = @{ -1.6 = "Contention.BuildingModels 0"; -1.4 = "Contention.BuildingModels 1" } },
    @{ B = "barn"; Age = 606; Tag = "barn_s4_out" },
    # Oblique pairs (#1105): eye 150 m from the long south wall's centre (y 462 / 536, outward normal -y), 45 deg up and 45 deg
    # round toward +x: offset (75, -75, 106 m), looking back at yaw -135, pitch -45, the game's 50 deg field of view.
    @{ B = "house"; Age = 100; Tag = "house_s2_oblique150"; Match = "563 387 110 -45 -135 50" },
    @{ B = "barn"; Age = 60; Tag = "barn_s2_oblique150"; Match = "637 461 110 -45 -135 50" }
)
$timed = foreach ($s in $shots) {
    $t = ($(if ($s.B -eq "barn") { $BarnFireS } else { $HouseFireS })) + $s.Age
    [pscustomobject]@{ T = [math]::Round($t, 1); B = $s.B; Tag = $s.Tag; Ui = [bool]$s.Ui; Cursor = [bool]$s.Cursor; Pre = $s.Pre; Post = $s.Post
        Match = $s.Match }
}
$timed = @($timed | Sort-Object T)
# Two views need their own camera moves: a shot within 1.6 s of the one before waits (the stage it shows lasts tens of seconds);
# after an oblique pair (two frames and the release) 2 s.
for ($i = 1; $i -lt $timed.Count; $i++) {
    $gap = if ($timed[$i - 1].Match) { 2.0 } else { 1.6 }
    if ($timed[$i].T - $timed[$i - 1].T -lt $gap) { $timed[$i].T = [math]::Round($timed[$i - 1].T + $gap, 1) }
}
$shotNames = @()
foreach ($s in $timed) {
    if ($s.Match) {
        $schedule += @("$(F ($s.T - 1.0))=Contention.CameraMatch $($s.Match)", "$(F $s.T)=Shot", "$(F ($s.T + 0.25))=Shot",
            "$(F ($s.T + 0.5))=Contention.CameraMatch off")
        $shotNames += @("$($s.Tag)_a", "$($s.Tag)_b")
        continue
    }
    $shotNames += $s.Tag
    $at = if ($s.B -eq "barn") { $barn } elseif ($s.B -eq "house2") { $house2 } else { $house }
    $schedule += @("$(F ($s.T - 1.2))=Contention.CameraPreset off", "$(F ($s.T - 1.0))=Contention.CameraLook $($at[0]) $($at[1]) -90",
        "$(F ($s.T - 0.8))=Contention.CameraHeight 45", "$(F ($s.T - 0.6))=Contention.CameraPitch -45")
    if ($s.Cursor) {
        $schedule += @("$(F ($s.T - 0.5))=Contention.Select $cursorSquad", "$(F ($s.T - 0.3))=Contention.CursorAtGround $($at[0]) $($at[1])")
    }
    foreach ($extra in @($s.Pre, $s.Post)) {
        if ($extra) { foreach ($k in $extra.Keys) { $schedule += "$(F ($s.T + [double]$k))=$($extra[$k])" } }
    }
    $schedule += "$(F $s.T)=Shot$(if ($s.Ui) { ' showui' })"
}
# The schedule in time order, and the shot names in the same order as its Shot entries.
$all = @($schedule | Sort-Object { [double](($_ -split '=', 2)[0]) })
$end = [math]::Ceiling([math]::Max($BarnFireS + 612, $HouseFireS + 492))
$null = Invoke-ContentionCapture -Out $Out -Name $Name -Schedule $all -ShotNames $shotNames -Seconds $end -MaxFps 0 `
    -GameArgs $gameArgs -LogPattern $logPattern -Engine $Engine
