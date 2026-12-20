# #1226: Codex's half-down models (#1196: SM_village_house_1_s3_low / _high, SM_farmhouse_s3_low / _high) on the four Brodek Vale
# plots that share those models: west_2 (village_house_1) and the three farmhouse plots orchard_farm_home, dairy_home and
# mill_home. The sim does not bring four Vale houses to state 3 in a short fight, so each is drawn at state 3 with a chosen fallen
# half by Contention.BuildingState <index> 3 low|high (look-dev only: the sim's own state wins again with -1, nothing reads it).
# The map, its scenario `valley` and its slopes are the battle's. Off screen, BelowNormal (ContentionCapture.ps1); HUD hidden.
# Take the editor lock first (Saved/Court/Editor.lock).
#
#   (default)  the named stills: west_2 with its low (south) half down, from the south and the north at 40 m and 150 m, and again
#              after the dust settles; then with its high half down at 40 m from the north. orchard_farm_home high half down, dairy_home
#              low and mill_home high at 40 m from the fallen side. A last still of west_2 follows a camera trip to 600 m and back with
#              fog of war switched off and on: the model must still be drawn.
#   -Fallback  the same schedule with Contention.HalfModels 0 from 1 s: the same views drawn by the shell and ruin kit.
#   -FrameTime uncapped, no stills: all four plots at state 3, the camera at 150 m between west_2 and mill_home, six 6 s frame windows
#              alternating Contention.HalfModels 1 / 0 in session (runs minutes apart differ by 30 %, #819).
# Usage (PowerShell tool, from the repo root; about 3 min each):
#   & tools/unreal/run_half_models_vale_shots.ps1 -Out D:\Contention\work\1226\vale
#   & tools/unreal/run_half_models_vale_shots.ps1 -Out D:\Contention\work\1226\vale_fallback -Fallback
#   & tools/unreal/run_half_models_vale_shots.ps1 -Out D:\Contention\work\1226\vale_ft -FrameTime
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [switch]$Fallback,
    [switch]$FrameTime,
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$inv = [cultureinfo]::InvariantCulture
function F([double]$v) { $v.ToString("0.0#", $inv) }

# Sim building indices (map.json's buildings in file order) and the centres of their plots (sim metres, map.json polygons):
# west_2 x 486..506, y 410..418; orchard_farm_home 376..392, 162..176; dairy_home 500..516, 808..822; mill_home 288..304, 546..560.
# All four are wider east to west, so the split runs east to west: low is the south half, high the north (destruction.md 8.3).
$west2 = 3; $orchard = 29; $dairy = 33; $mill = 37
$west2At = "496 414"; $orchardAt = "384 169"; $dairyAt = "508 815"; $millAt = "296 553"
$gameArgs = @("-ContentionMap=brodek_vale", "-ContentionScenario=valley")
$logPattern = "Map view: building (west_2|orchard_farm_home|dairy_home|mill_home)|Contention.BuildingState|Fire: building|Frame window|hash|fps|Error|Warning: .*model"
if ($FrameTime -and $Fallback) { throw "-FrameTime switches Contention.HalfModels itself; -Fallback goes with the stills" }
$schedule = @("2=showhud",
    "20=Contention.BuildingState $west2 3 low", "20.2=Contention.BuildingState $orchard 3 high",
    "20.4=Contention.BuildingState $dairy 3 low", "20.6=Contention.BuildingState $mill 3 high")
if ($Fallback) { $schedule += "1=Contention.HalfModels 0" }
if ($FrameTime) {
    $schedule += @("50=Contention.CameraGame 150", "50.3=Contention.CameraLook 396 484 -90")
    $t = 55.0
    foreach ($round in 1..3) {
        foreach ($on in @(1, 0)) {
            $schedule += @("$(F ($t - 1))=Contention.HalfModels $on", "$(F $t)=Contention.FrameWindow 6 vale_halves$($on)_$round")
            $t += 8
        }
    }
    $schedule += "$(F ($t - 1))=Contention.HalfModels 1"
    $all = @($schedule | Sort-Object { [double](($_ -split '=', 2)[0]) })
    $null = Invoke-ContentionCapture -Out $Out -Name "vale_halves_ft" -Schedule $all -Seconds ([math]::Ceiling($t + 2)) -MaxFps 0 `
        -GameArgs $gameArgs -LogPattern $logPattern -Engine $Engine
    return
}
# Each still: the camera height 2 s before, the look 1.8 s before, the still on the second (review lesson 118).
$names = @()
function Add-Still([double]$At, [string]$Look, [int]$Yaw, [int]$Height, [string]$Label) {
    $script:schedule += @("$(F ($At - 2))=Contention.CameraGame $Height", "$(F ($At - 1.8))=Contention.CameraLook $Look $Yaw", "$(F $At)=Shot")
    $script:names += $Label
}
# Yaw -90 looks north (from the south), 90 looks south (from the north).
Add-Still 24 $west2At -90 40 "west2_low_down_40m_from_south"
Add-Still 26.5 $west2At 90 40 "west2_low_down_40m_from_north"
Add-Still 29 $west2At -90 150 "west2_low_down_150m_from_south"
Add-Still 31.5 $west2At 90 150 "west2_low_down_150m_from_north"
Add-Still 60 $west2At -90 40 "west2_low_down_settled_40m_from_south"
Add-Still 62.5 $west2At 90 40 "west2_low_down_settled_40m_from_north"
Add-Still 65 $orchardAt 90 40 "orchard_high_down_40m_from_north"
Add-Still 67.5 $dairyAt -90 40 "dairy_low_down_40m_from_south"
Add-Still 70 $millAt 90 40 "mill_high_down_40m_from_north"
# The other half of west_2, then the camera trip and fog switches: the model must come back as it was.
$schedule += "71=Contention.BuildingState $west2 3 high"
Add-Still 100 $west2At 90 40 "west2_high_down_settled_40m_from_north"
$schedule += @("101=Contention.Fog 0", "101.5=Contention.CameraGame 600", "101.8=Contention.CameraLook 300 300 -90", "104=Contention.Fog 1")
Add-Still 108 $west2At 90 40 "west2_high_down_after_600m_and_fog_40m_from_north"
$all = @($schedule | Sort-Object { [double](($_ -split '=', 2)[0]) })
$null = Invoke-ContentionCapture -Out $Out -Name "vale_halves$(if ($Fallback) { '_fallback' })" -Schedule $all -ShotNames $names -Seconds 111 `
    -GameArgs $gameArgs -LogPattern $logPattern -Engine $Engine
