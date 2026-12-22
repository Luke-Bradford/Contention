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
# -Set cue: the approach cue (crossing.md 7). The Bulwark (squad 3) previews a move into the village with the right button
#   held (Contention.RightHoldGround): first with the tank unspotted (its route drawn pale, no red: never an unspotted
#   enemy), then once rifle squad 1, sent fast into the lane at (505, 700), has shown the tank (its road stretch red). The
#   log's "Cue: ..." lines list the red stretches; Contention.ApproachCue.Crossing checks the same scene in the sim alone.
# -Set los: the LOS overlay with height in sight (#1325, height-sight.md 8.3). The local player is side 1 (an -ini
#   override), so the Kordan tank (squad 4) can be selected; eight Bulwarks of side 0 are spawned along the main road at
#   x 513 (y 625-730) and the overlay draws the tank's ray to each, green to yellow when clear, dark red when blocked.
#   What blocks depends on the tank's site (crossing.md 2): from (900, 680) the ridge's west end as well as the hedges and
#   copses; from (880, 616), where #1326 moves it, the lane is y 588-693, the ground closes none of it and the rays to the
#   Bulwarks north of it (y 700-730) are the red ones. Side 1's fog hides the Bulwarks it cannot see, so a red ray ends at
#   an empty stretch of road. Views: the tank and the road at 480 m (north up), then the road at 200 m.
#   Contention.Overlay.LosRelief logs the road's clear and blocked metres from the fixed point (900, 680), sim alone.
# -Set ridge: the move-drag ghosts by cover rank on the ridge (#1325's check of #1317 2.4: relief changes coverRank; blue
#   = hidden). Rifle squad 1 previews a move onto the ridge's west end, first on its north (reverse) slope at (540, 790),
#   where no hedge lies between it and the tank's start zone and only the crest hides it, then on its south slope at
#   (600, 700); then the first move is sent and the squad is shot again once it has halted there (its cover dots).
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("start", "toggle", "dash", "cue", "los", "ridge")][string]$Set = "start",
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

$gameArgs = @("-ContentionMap=greybox_01", "-ContentionScenario=crossing")
$pattern = "Orders|Match ended|Battle started|Error:|fps|hash|Cue:|usage:"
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
if ($Set -eq "cue") {
    # Each hold: camera, then the right button held on the target, the still, then Esc and release (nothing is sent).
    # Screen-up is north (yaw -90). At 150 m the view spans about 140 m of road, so it is centred between the open road
    # and the target (512, 605); at 380 m the Bulwark and the open road are in view, with a nearer target (512, 650), as
    # (512, 605) falls just below the frame there.
    # The tank is first spotted about 63 s after squad 1's order (the automation test: tick 1260 for an order on tick 2).
    $hold = "Contention.RightHoldGround 512 605"
    $schedule = @(
        "3=Contention.Select 3", "3.2=Contention.CameraLook 513 655 -90", "3.4=Contention.CameraGame 150",
        "6=$hold", "8=Shot showui", "8.5=Contention.Cancel", "8.6=Contention.RightRelease",
        "9=Contention.Select 1", "9.2=Contention.Move 505 700 fast", "9.4=Contention.Select 3",
        "80=$hold", "82=Shot showui", "82.5=Contention.Cancel", "82.6=Contention.RightRelease", "82.8=Contention.Select 3",
        "83=Contention.CameraLook 515 755 -90", "83.2=Contention.CameraGame 380",
        "86=Contention.RightHoldGround 512 650", "88=Shot showui", "88.5=Contention.Cancel", "88.6=Contention.RightRelease"
    )
    $null = Invoke-ContentionCapture -Out $Out -Name "cue" -Schedule $schedule -ShotNames @("unspotted_150", "spotted_150", "spotted_380") `
        -Seconds 89 -GameArgs $gameArgs -LogPattern $pattern -Engine $Engine
}
if ($Set -eq "los") {
    # Spawned on tick 400 (20 s), after the shader warm-up; the stills follow within 5 s, before the tank's gun has
    # stopped many of them (the overlay draws living men only).
    $ys = @(625, 640, 655, 670, 685, 700, 715, 730)
    $schedule = @("3=Contention.Select 4", "3.2=Contention.CameraLook 706 680 -90", "3.4=Contention.CameraGame 480",
        "3.6=Contention.CursorAt 1700 150")
    $at = 20.0
    foreach ($y in $ys) {
        $schedule += ("{0}=Contention.Order spawn adc_apc 0 513 {1}" -f $at.ToString("0.00", [cultureinfo]::InvariantCulture), $y)
        $at += 0.05
    }
    $schedule += @("22=Contention.Select 4", "23=Shot showui",
        "23.4=Contention.CameraLook 560 677 -90", "23.6=Contention.CameraGame 200", "25=Shot showui")
    $null = Invoke-ContentionCapture -Out $Out -Name "los" -Schedule $schedule -ShotNames @("tank_road_480", "road_200") `
        -Seconds 26 -GameArgs ($gameArgs + @("-ContentionOverlay=los",
            "-ini:Game:[/Script/Contention.ContentionOrderSettings]:LocalPlayer=1")) -LogPattern $pattern -Engine $Engine
}
if ($Set -eq "ridge") {
    # Squad 1 walks about 140 m from (560, 930) at the normal pace (5 km/h off road): the last still is 120 s after the order.
    $schedule = @("3=Contention.Select 1", "3.2=Contention.CameraLook 570 745 -90", "3.4=Contention.CameraGame 180",
        "20=Contention.RightHoldGround 540 790", "22=Shot showui", "22.5=Contention.Cancel", "22.6=Contention.RightRelease",
        "23=Contention.Select 1", "23.2=Contention.RightHoldGround 600 700", "25=Shot showui", "25.5=Contention.Cancel",
        "25.6=Contention.RightRelease",
        "26=Contention.Select 1", "26.2=Contention.RightHoldGround 540 790", "27=Contention.RightRelease",
        "27.5=Contention.CursorAt 1700 150", "147=Shot showui")
    $null = Invoke-ContentionCapture -Out $Out -Name "ridge" -Schedule $schedule `
        -ShotNames @("ghosts_reverse_180", "ghosts_forward_180", "halted_reverse_180") `
        -Seconds 148 -GameArgs $gameArgs -LogPattern $pattern -Engine $Engine
}
