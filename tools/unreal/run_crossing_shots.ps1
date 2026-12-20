# The crossing test's HUD (#1257, docs/design/crossing.md 7): the exit zone, the listed wounded men's countdowns, the
# must-cross marker, the objective panel, the CARRY button, the wounded drawn carried, and the result banner, on the
# shipped scenario (greybox_01, scenario_crossing.json) through the #461 launcher (off screen, below normal priority,
# 60 fps cap). The battle map: the change is the crossing battle's own HUD.
# Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_crossing_shots.ps1 -Out D:\Contention\work\1257\a [-Set start|toggle|dash]
# -Set start: no orders at all (Contention.Select is not a sim command), so the log's "Battle tick N hash" lines match
#   `simcli --data data --map-file data/maps/greybox_01/map.json --scenario crossing --ticks N`; W1 dies of wounds at 2:00.
#   Views: the casualty squad selected at 90 m (panel, marks, CARRY lit, MUST CROSS), its bearers carrying at 40 m, the
#   exit zone at 150 m, the squad again after W1's deadline.
# -Set toggle: the casualty squad's CARRY turned off (bearers drop their men, the button goes dark) and on again.
# -Set dash: -ContentionAdvanceTo=510,500 (every squad of both sides ordered there on tick 0, as simcli --advance-to): the
#   Bulwark drives the lane alone and is killed; the banner and the log's "Match ended: crossing ..." line, to compare
#   with `simcli ... --scenario crossing --advance-to 510,500 --ticks 464`.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("start", "toggle", "dash")][string]$Set = "start",
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

$gameArgs = @("-ContentionMap=greybox_01", "-ContentionScenario=crossing")
$pattern = "Orders|Match ended|Battle started|Error:|fps|hash"
# The casualty squad is force 0 at (500, 900); its wounded lie a few metres round it. The exit zone is (440..580, 440..570).
$squad = @("3=Contention.Select 0", "3.2=Contention.CameraLook 505 905 -90", "3.4=Contention.CursorAt 1700 150")

if ($Set -eq "start") {
    # Each view: "<game seconds>|<command before it>|<name>"; the camera move is 1.2 s before its still.
    $views = @(
        "6|Contention.CameraGame 90|start_90",
        "12|Contention.CameraGame 40|carried_40",
        "20|Contention.CameraLook 510 505 -90;Contention.CameraGame 150|zone_150",
        "124|Contention.CameraLook 505 905 -90;Contention.CameraGame 90|w1_lost_90"
    )
    $schedule = $squad
    $names = @()
    foreach ($v in $views) {
        $t, $cmds, $n = $v -split '\|'
        $at = [double]$t - 1.2
        foreach ($c in ($cmds -split ';')) {
            $schedule += ("{0}={1}" -f $at, $c)
            $at += 0.1
        }
        $schedule += "$t=Shot showui"
        $names += $n
    }
    $null = Invoke-ContentionCapture -Out $Out -Name "start" -Schedule $schedule -ShotNames $names -Seconds 126 `
        -GameArgs $gameArgs -LogPattern $pattern -Engine $Engine
}
if ($Set -eq "toggle") {
    $schedule = $squad + @(
        "4.8=Contention.CameraGame 40", "9=Shot showui",
        "9.5=Contention.Carry off", "12=Shot showui",
        "12.5=Contention.Carry on", "20=Shot showui"
    )
    $null = Invoke-ContentionCapture -Out $Out -Name "toggle" -Schedule $schedule -ShotNames @("on_40", "off_40", "on_again_40") `
        -Seconds 21 -GameArgs $gameArgs -LogPattern $pattern -Engine $Engine
}
if ($Set -eq "dash") {
    # simcli: vehicle_lost on tick 464 (23.2 s). The banner is up from then on.
    $schedule = @("3.2=Contention.CameraLook 515 690 -90", "3.4=Contention.CursorAt 1700 150", "4=Contention.CameraGame 150",
        "26=Shot showui")
    $null = Invoke-ContentionCapture -Out $Out -Name "dash" -Schedule $schedule -ShotNames @("banner") -Seconds 27 `
        -GameArgs ($gameArgs + @("-ContentionAdvanceTo=510,500")) -LogPattern $pattern -Engine $Engine
}
