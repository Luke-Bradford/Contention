# Firing arcs on the ground (#930, docs/design/arcs.md 10 H-1..H-8): a directed MG team's fan at 40 m and 150 m, the fan
# swinging and the set-up ring filling after a Face, a wheeled vehicle's guard chevron at 40 m and 90 m, a mortar's laid sector
# under the fire-mission cursor (inside, then outside with RE-LAY), the Face cursor's fan with SET UP 3 s, and the right-drag
# ghost's fan. Through the #461 launcher on the battle map (scenario hold_wall, greybox_01): ADC's MG team is squad 2 at
# (620, 420); an adc_mbt (squad 7), adc_ltv (8) and adc_guided_mortar (9) are spawned south of the wall.
# Usage (PowerShell tool, from the repo root; the editor lock first, see CLAUDE.md "Machines"):
#   & tools/unreal/run_arc_shots.ps1 -Out D:\Contention\work\930\a
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [string]$Engine = "D:\UE\5.8",
    [int]$Seconds = 48
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

# "<game seconds>=<console command>"; every Shot is named in $names, in order.
$schedule = @(
    "4=Contention.Order spawn adc_mbt 0 596 400",
    "4.1=Contention.Order spawn adc_ltv 0 660 404",
    "4.2=Contention.Order spawn adc_guided_mortar 0 620 396",
    "5=Contention.Select 2",
    "5.2=Contention.CameraLook 620 424 -90",
    "5.4=Contention.CameraGame 40",
    "6=Contention.CursorAt 1700 150",
    "8=Shot showui",
    "8.6=Contention.CameraGame 150",
    "10=Shot showui",
    "10.6=Contention.CameraGame 40",
    # H-4: the team walks 8 m south and halts: packing, then moving (no ring), then setting up (ring fills), then ready.
    "11=Contention.Move 620 412",
    "11.6=Shot showui",
    "14=Shot showui",
    "15.5=Shot showui",
    "17=Shot showui",
    "18.5=Shot showui",
    # H-5: a Face swings the fan with the men.
    "20=Contention.Face 700 400",
    "20.5=Shot showui",
    "21=Contention.Select 8",
    "21.1=Contention.Face 720 404",
    "21.2=Contention.CameraLook 660 404 -90",
    "24=Shot showui",
    "24.2=Contention.CameraGame 90",
    "25.5=Shot showui",
    "26=Contention.Select 9",
    "26.1=Contention.FireMissionArm",
    "26.2=Contention.CameraLook 650 590 -90",
    "26.4=Contention.CameraGame 150",
    "26.6=Contention.CursorAt 1250 260",
    "28=Shot showui",
    "28.2=Contention.CursorAt 960 260",
    "29.5=Shot showui",
    "30=Contention.Select 2",
    "30.1=Contention.FaceArm",
    "30.2=Contention.CameraLook 650 420 -90",
    "30.6=Contention.CursorAt 1300 400",
    "32=Shot showui",
    "32.5=Contention.Cancel",
    "32.6=Contention.CameraGame 40",
    "32.7=Contention.CameraLook 620 412 -90",
    "32.9=Contention.RightHold 960 600 1200 480",
    "34=Shot showui",
    "34.5=Contention.RightRelease"
)
$names = @("fan_40", "fan_150", "packing_40", "moving_40", "setting_up_a_40", "setting_up_b_40", "ready_40", "swing_40", "guard_40",
    "guard_90", "lay_outside_150", "lay_inside_150", "face_cursor_150", "drag_ghost_40")
$null = Invoke-ContentionCapture -Out $Out -Name "arcs" -Schedule $schedule -ShotNames $names -Seconds $Seconds `
    -GameArgs @("-ContentionMap=greybox_01", "-ContentionScenario=hold_wall") -LogPattern "Orders|Error:|fps|hash" -Engine $Engine
