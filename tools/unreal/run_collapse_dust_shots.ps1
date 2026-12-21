# #1227: a building's damage dust rolls out low from the walls that failed, not as a ring of puffs over the footprint. Two Brodek
# Vale houses: west_2 (village_house_1) with its low (south) half fallen, and west_3 (village_house_2) brought down whole (state 4),
# each forced by Contention.BuildingState <index> <state> [low] (look-dev only: it also lays the dust a BuildingDamaged event would;
# the sim's own state wins again with -1, nothing reads it). Every still re-forces its building 2 s before it is taken, so each
# shows its dust 2 s in, under one Contention.CollapseDust mode: 0 the old ring (the A/B), 1 the rolls in the puff sprite,
# 2 the rolls in the smoke screens' lit grey clip (#1220), 3 (#1249 trial) the rolls in Codex's low rolling screen clip (needs
# setup_screen_bank.py). -Modes picks which (default 0, 1, 2; the #1249 trial: -Modes 2,3).
# The map, its scenario `valley` and its slopes are the battle's. Off screen, BelowNormal (ContentionCapture.ps1); HUD hidden.
# Take the editor lock first (Saved/Court/Editor.lock).
#
#   (default)  the named stills: the half fall from the south (the fallen side) at 40 m in modes 0, 1 and 2, from the north (the
#              standing side: its intact wall must throw no dust) in mode 1, and at 150 m in modes 0, 1 and 2; the full collapse at
#              40 m and 150 m in modes 0, 1 and 2. The log has one "Collapse dust:" line per trigger: spans, faces, rolls laid.
#   -FrameTime uncapped, no stills: both houses brought down together every 12 s, the camera at 150 m over both, nine 6 s frame
#              windows from 1 s after each pair, alternating Contention.CollapseDust 0 / 1 / 2 in session (runs minutes apart differ
#              by 30 %, #819).
# Usage (PowerShell tool, from the repo root; about 3 min each):
#   & tools/unreal/run_collapse_dust_shots.ps1 -Out D:\Contention\work\1227\shots
#   & tools/unreal/run_collapse_dust_shots.ps1 -Out D:\Contention\work\1227\ft -FrameTime
#   & tools/unreal/run_collapse_dust_shots.ps1 -Out D:\Contention\work\1249\collapse -Modes 2,3
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [switch]$FrameTime,
    [ValidateRange(0, 3)][int[]]$Modes = @(0, 1, 2),
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$inv = [cultureinfo]::InvariantCulture
function F([double]$v) { $v.ToString("0.0#", $inv) }

# Sim building indices (map.json's building features in file order) and plot centres (sim metres): west_2 x 486..506, y 410..418
# (wider east to west: the split runs east to west, low = the south half); west_3 x 484..502, y 442..454.
$west2 = 3; $west3 = 5
$west2At = "496 414"; $west3At = "493 448"; $bothAt = "495 432"
$half = "Contention.BuildingState $west2 3 low"
$full = "Contention.BuildingState $west3 4"
$gameArgs = @("-ContentionMap=brodek_vale", "-ContentionScenario=valley")
$logPattern = "Collapse dust:|Map view: building (west_2|west_3)|Contention.BuildingState|Frame window|hash|fps|Error"
$schedule = @("2=showhud", "18=$half", "18.2=$full") # the first forcing redraws both houses; the stills' own triggers only lay dust
if ($FrameTime) {
    $schedule += @("19=Contention.CameraGame 150", "19.3=Contention.CameraLook $bothAt -90")
    $t = 34.0
    foreach ($round in 1..3) {
        foreach ($mode in $Modes) {
            $schedule += @("$(F ($t - 1.5))=Contention.CollapseDust $mode", "$(F ($t - 1))=$half", "$(F ($t - 0.9))=$full",
                "$(F $t)=Contention.FrameWindow 6 collapse$($mode)_$round")
            $t += 12
        }
    }
    $all = @($schedule | Sort-Object { [double](($_ -split '=', 2)[0]) })
    $null = Invoke-ContentionCapture -Out $Out -Name "collapse_dust_ft" -Schedule $all -Seconds ([math]::Ceiling($t + 2)) -MaxFps 0 `
        -GameArgs $gameArgs -LogPattern $logPattern -Engine $Engine
    return
}
# Each still: the camera height 4 s before, the look 3.8 s before, the mode 3 s before, the building forced 2 s before, the still on
# the second; 12 s apart, so the last dust (state 4 lives up to about 10 s) is gone.
$names = @()
$script:t = 34.0
function Add-Still([string]$Trigger, [string]$Look, [int]$Yaw, [int]$Height, [int]$Mode, [string]$Label) {
    $at = $script:t
    $script:schedule += @("$(F ($at - 4))=Contention.CameraGame $Height", "$(F ($at - 3.8))=Contention.CameraLook $Look $Yaw",
        "$(F ($at - 3))=Contention.CollapseDust $Mode", "$(F ($at - 2))=$Trigger", "$(F $at)=Shot")
    $script:names += $Label
    $script:t += 12
}
# Yaw -90 looks north (from the south), 90 looks south (from the north).
foreach ($mode in $Modes) { Add-Still $half $west2At -90 40 $mode "half_low_mode$($mode)_40m_from_south" }
Add-Still $half $west2At 90 40 1 "half_low_mode1_40m_from_north"
foreach ($mode in $Modes) { Add-Still $half $west2At -90 150 $mode "half_low_mode$($mode)_150m" }
foreach ($mode in $Modes) { Add-Still $full $west3At -90 40 $mode "full_mode$($mode)_40m" }
foreach ($mode in $Modes) { Add-Still $full $west3At -90 150 $mode "full_mode$($mode)_150m" }
$all = @($schedule | Sort-Object { [double](($_ -split '=', 2)[0]) })
$null = Invoke-ContentionCapture -Out $Out -Name "collapse_dust" -Schedule $all -ShotNames $names -Seconds ([math]::Ceiling($script:t)) `
    -GameArgs $gameArgs -LogPattern $logPattern -Engine $Engine
