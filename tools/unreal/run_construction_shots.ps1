# Buildings drawn by their construction records (#713, docs/design/construction.md 7.3, 8.2, 9.2) in #616's live fight: the
# slice map (greybox_01, scenario slice, AI off), four guided 120 mm mortar sections with two watching rifle squads, two missions
# each at village_house_1's south side and the farmhouse's north side, then two more pairs at the farmhouse (the fight of
# run_destruction_b2_shots.ps1, the same commands, so the same ticks run to run: the sim is deterministic). Off screen, below normal
# priority, 60 fps cap (ContentionCapture.ps1, #461). Read the log's "Map view: building ... construction" lines (one per building,
# at its first change of state), the "ruin kit ... heap slots tinted, timbers charred|unburnt" lines and the "scenery ... cells in
# their construction's material" lines.
#
# The named shot list (game seconds from #713's calibration run, sim as on main at 7f19858d: village_house_1 state 3 at 92.85 s, state 4 at
# 97.85 s, its fire at stage 3 at 317.8 s; the farmhouse state 3 at 188.1 s, fire stage 3 at 308.05 s):
#   before_*            both houses intact, 40 m and 150 m
#   dust_house1_40m     the collapse dust over village_house_1 (state 3), the skin's colour then the structure's
#   ruin_house1_*       its state-4 heaps of brick, pantile and timber, unburnt; the brick garden wall south of it (wall_village_sw)
#   dust_farm_40m       the farmhouse's collapse dust (state 3)
#   ruin_farm_*         its state-3 heaps; the fieldstone farmyard wall and the garden fence north of it
#   charred_*           both ruins after the fire fell in: charred timber and scorched ground; charred_farm_40m also has the
#                       farmyard wall's west side holed by strays at 273 s (cells x 166, y 404-408), its rubble in the wall's
#                       material (intact in before_farm_40m)
# Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_construction_shots.ps1 -Out D:\Contention\work\713\after
#   & tools/unreal/run_construction_shots.ps1 -Out D:\Contention\work\713\ft -FrameTime
# -FrameTime: no stills; uncapped, the slice camera (150 m) over village_house_1, 8 s frame windows before the fight and through
# both collapses (with the dust and the new heaps), for a before/after frame-time comparison against a build of main.
# -Fire (#1207, a burning building's flames from the sim's fire state): the same fight, the farmhouse's fire instead. Its fire is
# class shell (t_i 68.05 s, stage 2 at 98.05 s, stage 3 at 308.05 s, out at 548.05 s). Stills fire_farm_40m / fire_farm_150m at
# 327 s and 329.5 s (#713's charred_farm_40m moment, full fire) and dying_farm_40m at 525 s (the fire dying down before it goes
# out). With -FrameTime: 8 s windows at the farmhouse, 40 m before the fall (stage 2, roof standing), then in the full fire with
# Contention.BuildingFlames on and off in turn, twice at 40 m and once at 150 m. Read the log's "Fire: building 0 flames" lines (one per change of the drawn fire level).
#   & tools/unreal/run_construction_shots.ps1 -Out D:\Contention\work\1207\after -Fire
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [switch]$FrameTime,
    [switch]$Fire,
    [ValidatePattern('^[A-Za-z0-9_]+$')][string]$Name = "construction",
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$inv = [cultureinfo]::InvariantCulture
function F([double]$v) { $v.ToString("0.0#", $inv) }

$scenario = Get-Content (Join-Path $PSScriptRoot "..\..\data\maps\greybox_01\scenario_slice.json") -Raw | ConvertFrom-Json
$first = @($scenario.forces).Count   # the first spawned squad: after the scenario's own
$mortars1 = @(($first + 2), ($first + 3)); $mortarsF = @(($first + 4), ($first + 5)) # after the two watchers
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
$logPattern = "Map view: building .* construction|ruin kit:|cells in their construction|by its construction|M_RuinRubble|does not resolve|Frame window|hash|fps|Error"
if ($Fire) { $logPattern += "|Fire: building 0 |hull fire volumes|building fires" }
if ($Fire -and $FrameTime) {
    # Wall-clock 8 s windows, 12 s apart (uncapped, game time runs about as wall time), none with a still in it, all inside the full
    # fire (stage 3 from 308.05 s, dying down from 390 s) but the first. The _on / _off pairs swap Contention.BuildingFlames in session
    # (1 s before each window) for the flames' own cost; on a build of main the command does not exist and every window is main.
    $schedule += @("286=Contention.CameraGame 40", "286.2=Contention.CameraLook $farm -90", "290=Contention.FrameWindow 8 farm_stage2_40m")
    $t = 312
    foreach ($w in @(@(40, "farm_fire_40m_on"), @(40, "farm_fire_40m_off"), @(40, "farm_fire_40m_on2"), @(40, "farm_fire_40m_off2"),
            @(150, "farm_fire_150m_on"), @(150, "farm_fire_150m_off"))) {
        if ($w[0] -eq 150 -and $t -eq 360) { $schedule += @("356=Contention.CameraGame 150", "356.2=Contention.CameraLook $farm -90") }
        $schedule += @("$($t - 1)=Contention.BuildingFlames $(if ($w[1] -match '_off') { 0 } else { 1 })", "$t=Contention.FrameWindow 8 $($w[1])")
        $t += 12
    }
    $all = @($schedule | Sort-Object { [double](($_ -split '=', 2)[0]) })
    $null = Invoke-ContentionCapture -Out $Out -Name "$($Name)_fireft" -Schedule $all -Seconds 386 -MaxFps 0 `
        -GameArgs $gameArgs -LogPattern $logPattern -Engine $Engine
    return
}
if ($FrameTime) {
    # Wall-clock 8 s windows; uncapped, game time runs about as wall time. One before the first round, then over house 1's collapse
    # (state 3 at 92.85 s, 4 at 97.85 s) and after it, with the new heaps in view.
    $schedule += @("20=Contention.CameraGame 150", "20.2=Contention.CameraLook $house1 -90", "25=Contention.FrameWindow 8 before_fight",
        "60=Contention.FrameWindow 8 bombard", "92=Contention.FrameWindow 8 collapse", "110=Contention.FrameWindow 8 ruin_house1",
        "125=Contention.FrameWindow 8 ruin_house1_late")
    $all = @($schedule | Sort-Object { [double](($_ -split '=', 2)[0]) })
    $null = Invoke-ContentionCapture -Out $Out -Name "$($Name)_ft" -Schedule $all -Seconds 140 -MaxFps 0 `
        -GameArgs $gameArgs -LogPattern $logPattern -Engine $Engine
    return
}
# Each view: the camera height 2 s before, the look 1.8 s before, the still on the second; views at least 2.5 s apart, so each move
# comes after the previous still (review lesson 118).
$names = @()
function Add-View([double]$At, [string]$Look, [int]$Height, [string]$Label) {
    $script:schedule += @("$(F ($At - 2))=Contention.CameraGame $Height", "$(F ($At - 1.8))=Contention.CameraLook $Look -90", "$(F $At)=Shot showui")
    $script:names += $Label
}
$views = if ($Fire) {
    @(@(327, $farm, 40, "fire_farm_40m"), @(329.5, $farm, 150, "fire_farm_150m"), @(525, $farm, 40, "dying_farm_40m"))
} else { @(
    @(25, $house1, 40, "before_house1_40m"), @(28, $house1, 150, "before_house1_150m"),
    @(31, $farm, 40, "before_farm_40m"), @(34, $farm, 150, "before_farm_150m"),
    @(93.8, $house1, 40, "dust_house1_40m"),
    @(110, $house1, 40, "ruin_house1_40m"), @(112.5, $house1, 150, "ruin_house1_150m"),
    @(189, $farm, 40, "dust_farm_40m"),
    @(200, $farm, 40, "ruin_farm_40m"), @(202.5, $farm, 150, "ruin_farm_150m"),
    @(322, $house1, 40, "charred_house1_40m"), @(324.5, $house1, 150, "charred_house1_150m"),
    @(327, $farm, 40, "charred_farm_40m"), @(329.5, $farm, 150, "charred_farm_150m")
) }
$times = @($views | ForEach-Object { [double]$_[0] } | Sort-Object)
for ($i = 1; $i -lt $times.Count; $i++) {
    if ($times[$i] - $times[$i - 1] -lt 2.5) { throw "two views are less than 2.5 s apart ($($times[$i - 1]) s, $($times[$i]) s)" }
}
foreach ($v in ($views | Sort-Object { [double]$_[0] })) { Add-View $v[0] $v[1] $v[2] $v[3] }
$all = @($schedule | Sort-Object { [double](($_ -split '=', 2)[0]) })
$null = Invoke-ContentionCapture -Out $Out -Name $Name -Schedule $all -ShotNames $names -Seconds ([math]::Ceiling($times[-1] + 5)) `
    -GameArgs $gameArgs -LogPattern $logPattern -Engine $Engine
