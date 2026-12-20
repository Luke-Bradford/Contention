# Destruction B on the sim's own building faces (#616, docs/design/destruction.md 8, 11): holed faces, the half that falls (low
# and high), section marks and fire, all from a live fight. On the slice map (greybox_01, scenario slice, AI off) player 0 gets four
# guided 120 mm mortar sections (adc_guided_mortar): two fire missions at the south side of village_house_1 (building 3: x extent
# 20 m >= y extent 8 m, so the split line is y = 466 and the south side is its LOW half), two at the north side of the farmhouse
# (building 0: 16 m >= 14 m, split line y = 401, the north side is its HIGH half), 300 m west so neither target's strays reach the
# other. A guided round lands within 4 m only when its aim point is observed at launch (indirect-fire.md 3.3): a rifle squad
# watches each house from the open, 17-18 m off the side it aims at. The farmhouse takes two more pairs of missions. Fog off, off
# screen, below normal priority (ContentionCapture.ps1, #461). The sim is deterministic: the same commands give the same ticks run
# to run (camera moves, shots, frame windows and Contention.DestructionFx are presentation only).
#
#   -Calibrate   the fight to 420 s with two 150 m stills; read the "Map view: building ... faces" lines (holed faces, fallen half,
#                with their ticks: game second = tick / 20) and the "Fire: building" lines for the times the shot list needs
#   (default)    the named shot list: each house from the game camera at 40 m and 150 m (its intact neighbours in the frame) at
#                -BeforeS (intact), house 1 at -HoledS (a holed face, still on Codex's model), house 1 at -LowS (state 3, low half
#                down; burning), the farmhouse at -HighS (state 3, high half down), and house 1 at -FireS (burning)
#                (house 1 holds state 3 for only 5 s in this fight, so its 150 m view follows 2.5 s after the 40 m one)
#   -FrameTime   the slice camera (150 m) over house 1, uncapped, before the fight (-BeforeS) and through its bombardment: frame
#                windows with the cosmetic layer on and off (Contention.DestructionFx 1 / 0 alternately, in session)
#   -Halves      #1226, Codex's half-down models (SM_<model>_s3_low / _high) in this fight. No squad garrisons a half-down house
#                here: both burn before state 3, and the sim drops a Garrison order on a burning building (building-fire.md 7); a squad
#                inside from the start changed both collapses. HUD hidden (showhud), stills without UI. House 1 holds
#                state 3 for about 5 s, so it gets two 40 m views at -LowS: from the south, where the half fell, then from the
#                north. The farmhouse gets four views from -HighS: 40 m and 150 m, from the north (fallen) and the south (standing).
#                Two settled 40 m views follow -SettleS after -HighS (the default 110 s is about 25 s after the farmhouse's last
#                round lands). Then six 6 s frame windows over the farmhouse alternate Contention.HalfModels 1 / 0 in session.
#                -LowS and -HighS come from a -Calibrate run.
#                #1231: both houses catch fire here only once the ruin kit draws them (state 2), so their intact models never
#                burn in this fight. Each is drawn on its intact model (Contention.BuildingState <b> 0, look-dev: the sim's damage
#                and fire are untouched) while its fire is at stage 2 (every window alight), for 40 m views from the south and the
#                north, then a 150 m view from the south, then back to the sim's state (-1): house 1 from -House1IntactS (its
#                stage 2 begins about 108 s in), the farmhouse from -FarmIntactS (its stage 2 begins about 98 s in; four views,
#                150 m from the north too). The window flames stand in the model's Window_ sockets (#1231).
#   -Fallback    with -Halves: Contention.HalfModels 0 from 1 s, so the same ticks draw the shell and ruin kit (no frame windows).
#                The sim is deterministic, so each still pairs with the one from the run without it.
# Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_destruction_b2_shots.ps1 -Out D:\Contention\work\616\cal -Calibrate
#   & tools/unreal/run_destruction_b2_shots.ps1 -Out D:\Contention\work\616\shots -HoledS 60 -LowS 150 -HighS 300 -FireS 200
#   & tools/unreal/run_destruction_b2_shots.ps1 -Out D:\Contention\work\616\ft -FrameTime
#   & tools/unreal/run_destruction_b2_shots.ps1 -Out D:\Contention\work\1226\b2 -Halves -LowS 93.5 -HighS 189
#   & tools/unreal/run_destruction_b2_shots.ps1 -Out D:\Contention\work\1231\b2 -Halves -LowS 93.5 -HighS 189   (#1231: + intact fire)
#   & tools/unreal/run_destruction_b2_shots.ps1 -Out D:\Contention\work\1226\b2_fallback -Halves -Fallback -LowS 93.5 -HighS 189
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [switch]$Calibrate,
    [switch]$FrameTime,
    [switch]$Halves,
    [switch]$Fallback,
    [double]$SettleS = 110,
    [ValidateRange(10, 38)][double]$BeforeS = 25,
    [double]$HoledS = 0,
    [double]$LowS = 0,
    [double]$HighS = 0,
    [double]$FireS = 0,
    [double]$House1IntactS = 113.5,
    [double]$FarmIntactS = 155,
    [string]$Name = "destr_b2",
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$inv = [cultureinfo]::InvariantCulture
function F([double]$v) { $v.ToString("0.0#", $inv) }

$scenario = Get-Content (Join-Path $PSScriptRoot "..\..\data\maps\greybox_01\scenario_slice.json") -Raw | ConvertFrom-Json
$first = @($scenario.forces).Count   # the first spawned squad: after the scenario's own
$mortars1 = @(($first + 2), ($first + 3)); $mortarsF = @(($first + 4), ($first + 5)) # after the two watchers
# Aim points and the centres the cameras look at (sim metres, map.json polygons): house 1 spans x 478..498, y 462..470; the
# farmhouse x 176..192, y 394..408.
$aim1 = @(488, 463); $aimF = @(184, 406)
$house1 = "488 466"; $farm = "184 401"
$schedule = @(
    "5=Contention.Order spawn adc_rifle_squad 0 488 446",
    "5.3=Contention.Order spawn adc_rifle_squad 0 184 424",
    "5.6=Contention.Order spawn adc_guided_mortar 0 480 200",
    "5.9=Contention.Order spawn adc_guided_mortar 0 500 200",
    "6.2=Contention.Order spawn adc_guided_mortar 0 170 150",
    "6.5=Contention.Order spawn adc_guided_mortar 0 195 150"
)
foreach ($t0 in @(40, 100)) {
    $schedule += @("$t0=Contention.Order mission $($mortars1[0]) $($aim1[0]) $($aim1[1])",
        "$($t0 + 0.3)=Contention.Order mission $($mortarsF[0]) $($aimF[0]) $($aimF[1])",
        "$($t0 + 20)=Contention.Order mission $($mortars1[1]) $($aim1[0]) $($aim1[1])",
        "$($t0 + 20.3)=Contention.Order mission $($mortarsF[1]) $($aimF[0]) $($aimF[1])")
}
foreach ($t0 in @(160, 220)) {
    $schedule += @("$t0=Contention.Order mission $($mortarsF[0]) $($aimF[0]) $($aimF[1])",
        "$($t0 + 20)=Contention.Order mission $($mortarsF[1]) $($aimF[0]) $($aimF[1])")
}
$gameArgs = @("-ContentionScenario=slice", "-ContentionNoFog", "-ContentionNoAI")
$logPattern = "Map view: building (village_house_1|farmhouse)|Destruction fx|Fire: building [03] |Eject mortar|Frame window|hash|fps|Error"
if ($Fallback -and -not $Halves) { throw "-Fallback goes with -Halves" }
if ($Calibrate) {
    $schedule += @("290=Contention.CameraGame 150", "290.3=Contention.CameraLook $house1 -90", "295=Shot showui",
        "400=Contention.CameraLook $farm -90", "410=Shot showui")
    $null = Invoke-ContentionCapture -Out $Out -Name "$($Name)_cal" -Schedule $schedule -ShotNames @("cal_295s", "cal_410s") -Seconds 420 `
        -GameArgs $gameArgs -LogPattern $logPattern -Engine $Engine
    return
}
if ($FrameTime) {
    # 8 s windows (wall clock) every 12 game seconds (uncapped, so game time runs about as wall time): one before the first round
    # lands, then on / off / on / off / on / off through house 1's bombardment (its rounds land from about 47 s to 140 s).
    $schedule += @("$(F ($BeforeS - 3))=Contention.CameraGame 150", "$(F ($BeforeS - 2.8))=Contention.CameraLook $house1 -90",
        "$(F $BeforeS)=Contention.FrameWindow 8 before_fight_fx1")
    $t = 50.0
    foreach ($round in 1..3) {
        foreach ($fx in @(1, 0)) {
            $schedule += @("$(F ($t - 1))=Contention.DestructionFx $fx", "$(F $t)=Contention.FrameWindow 8 bombard_fx$($fx)_$round")
            $t += 12
        }
    }
    $schedule += "$(F ($t - 1))=Contention.DestructionFx 1"
    $all = @($schedule | Sort-Object { [double](($_ -split '=', 2)[0]) })
    $null = Invoke-ContentionCapture -Out $Out -Name "$($Name)_ft" -Schedule $all -Seconds ([math]::Ceiling($t + 4)) -MaxFps 0 `
        -GameArgs $gameArgs -LogPattern $logPattern -Engine $Engine
    return
}
if ($Halves) {
    if ($SettleS -lt 10) { throw "-SettleS must leave the four farmhouse views (to -HighS + 7.5) 2.5 s before the settled ones" }
    if ($LowS -le 10 -or $HighS -le $LowS + 5) { throw "give -LowS and -HighS from a -Calibrate run (the first second each house is drawn at state 3)" }
    $schedule += "2=showhud"
    if ($Fallback) { $schedule += "1=Contention.HalfModels 0" }
    $names = @()
    function Add-Still([double]$At, [string]$Look, [int]$Yaw, [int]$Height, [string]$Label) {
        $script:schedule += @("$(F ($At - 2))=Contention.CameraGame $Height", "$(F ($At - 1.8))=Contention.CameraLook $Look $Yaw", "$(F $At)=Shot")
        $script:names += $Label
    }
    # Yaw -90 looks north (from the south), 90 looks south (from the north). House 1's low (south) half falls, the farmhouse's high (north).
    Add-Still $LowS $house1 -90 40 "house1_low_down_40m_from_south"
    Add-Still ($LowS + 2.5) $house1 90 40 "house1_low_down_40m_from_north"
    # #1231: the intact models burning (forced draws, 3 s before the first view; the sim's state again 1.5 s after the last). The
    # stills are listed in time order (the shot names follow it).
    # -LowS and -HighS were checked above. Each forced draw starts after the views before it (house 1's at -House1IntactS - 3 after
    # its low-half view at -LowS + 2.5; the farmhouse's at -FarmIntactS - 3 after house 1's restore at -House1IntactS + 6.5) and the
    # farmhouse's restore (-FarmIntactS + 9) comes before the first -HighS camera move (-HighS - 2).
    if ($House1IntactS - 3 -le $LowS + 2.5 -or $FarmIntactS - 3 -le $House1IntactS + 6.5 -or $FarmIntactS + 9 -ge $HighS - 2) {
        throw "-House1IntactS must be over -LowS + 5.5, -FarmIntactS over -House1IntactS + 9.5 and under -HighS - 11"
    }
    $schedule += @("$(F ($House1IntactS - 3))=Contention.BuildingState 3 0", "$(F ($House1IntactS + 6.5))=Contention.BuildingState 3 -1",
        "$(F ($FarmIntactS - 3))=Contention.BuildingState 0 0", "$(F ($FarmIntactS + 9))=Contention.BuildingState 0 -1")
    Add-Still $House1IntactS $house1 -90 40 "house1_intact_fire_40m_from_south"
    Add-Still ($House1IntactS + 2.5) $house1 90 40 "house1_intact_fire_40m_from_north"
    Add-Still ($House1IntactS + 5) $house1 -90 150 "house1_intact_fire_150m_from_south"
    Add-Still $FarmIntactS $farm -90 40 "farm_intact_fire_40m_from_south"
    Add-Still ($FarmIntactS + 2.5) $farm 90 40 "farm_intact_fire_40m_from_north"
    Add-Still ($FarmIntactS + 5) $farm -90 150 "farm_intact_fire_150m_from_south"
    Add-Still ($FarmIntactS + 7.5) $farm 90 150 "farm_intact_fire_150m_from_north"
    Add-Still $HighS $farm 90 40 "farm_high_down_40m_from_north"
    Add-Still ($HighS + 2.5) $farm -90 40 "farm_high_down_40m_from_south"
    Add-Still ($HighS + 5) $farm 90 150 "farm_high_down_150m_from_north"
    Add-Still ($HighS + 7.5) $farm -90 150 "farm_high_down_150m_from_south"
    Add-Still ($HighS + $SettleS) $farm -90 40 "farm_settled_40m_from_south"
    Add-Still ($HighS + $SettleS + 2.5) $farm 90 40 "farm_settled_40m_from_north"
    $end = $HighS + $SettleS + 5
    if (-not $Fallback) {
        # Cost of the half-down model against its fallback in one session (runs minutes apart differ by 30 %, #819): six windows
        # over the farmhouse at the slice camera's 150 m, models on, off, on, off, on, off. Under the 60 fps cap the frame time
        # floors at 16.7 ms; the GPU and game thread times, draw calls, primitives and memory are what compare.
        $schedule += @("$(F ($end))=Contention.CameraGame 150", "$(F ($end + 0.3))=Contention.CameraLook $farm -90")
        $t = $end + 3
        foreach ($round in 1..3) {
            foreach ($on in @(1, 0)) {
                $schedule += @("$(F ($t - 1))=Contention.HalfModels $on", "$(F $t)=Contention.FrameWindow 6 halves$($on)_$round")
                $t += 8
            }
        }
        $schedule += "$(F ($t - 1))=Contention.HalfModels 1"
        $end = $t
    }
    $all = @($schedule | Sort-Object { [double](($_ -split '=', 2)[0]) })
    $null = Invoke-ContentionCapture -Out $Out -Name "$($Name)_halves$(if ($Fallback) { '_fallback' })" -Schedule $all -ShotNames $names `
        -Seconds ([math]::Ceiling($end + 3)) -GameArgs $gameArgs -LogPattern $logPattern -Engine $Engine
    return
}
if ($HoledS -le $BeforeS + 9 -or $LowS -le $HoledS + 6 -or $HighS -le 0 -or $FireS -le 0) {
    throw "give -HoledS, -LowS, -HighS and -FireS from a -Calibrate run (views need 2.5 s each; the before views run from -BeforeS)"
}
# Each view: the camera height 2 s before, the look 1.8 s before, the still on the second; views at least 2.5 s apart, so each move comes after
# the previous still (review lesson 118).
$names = @()
function Add-View([double]$At, [string]$Look, [int]$Height, [string]$Label) {
    $script:schedule += @("$(F ($At - 2))=Contention.CameraGame $Height", "$(F ($At - 1.8))=Contention.CameraLook $Look -90", "$(F $At)=Shot showui")
    $script:names += $Label
}
$views = @(
    @($BeforeS, $house1, 40, "before_house1_40m"), @(($BeforeS + 3), $house1, 150, "before_house1_150m"),
    @(($BeforeS + 6), $farm, 40, "before_farmhouse_40m"), @(($BeforeS + 9), $farm, 150, "before_farmhouse_150m"),
    @($HoledS, $house1, 40, "holed_house1_40m"), @(($HoledS + 3), $house1, 150, "holed_house1_150m"),
    @($LowS, $house1, 40, "low_half_house1_40m"), @(($LowS + 2.5), $house1, 150, "low_half_house1_150m"),
    @($HighS, $farm, 40, "high_half_farmhouse_40m"), @(($HighS + 3), $farm, 150, "high_half_farmhouse_150m"),
    @($FireS, $house1, 40, "fire_house1_40m"), @(($FireS + 3), $house1, 150, "fire_house1_150m")
)
$times = @($views | ForEach-Object { [double]$_[0] } | Sort-Object)
for ($i = 1; $i -lt $times.Count; $i++) {
    if ($times[$i] - $times[$i - 1] -lt 2.5) { throw "two views are less than 2.5 s apart ($($times[$i - 1]) s, $($times[$i]) s): spread -HoledS, -LowS, -HighS and -FireS" }
}
foreach ($v in ($views | Sort-Object { [double]$_[0] })) { Add-View $v[0] $v[1] $v[2] $v[3] }
$all = @($schedule | Sort-Object { [double](($_ -split '=', 2)[0]) })
$null = Invoke-ContentionCapture -Out $Out -Name $Name -Schedule $all -ShotNames $names -Seconds ([math]::Ceiling($times[-1] + 5)) `
    -GameArgs $gameArgs -LogPattern $logPattern -Engine $Engine
