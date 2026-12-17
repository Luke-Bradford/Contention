# The AI's support team at the game camera (#1030, #1015 follow-up): since PR #1027 the opponent AI moves its MG and AT
# teams at the careful pace (arcs.md 8 rule 5): they walk slowly, bent low, halt when they see the other side, turn, set up
# (arcs.md 5.2) and only then fire. This follows one EDP MG team from its stage move to its first burst at the 40 m and 90 m
# game cameras (Contention.CameraGame, the zoom bands' own pitch), through the #461 launcher (off screen, below normal
# priority, 60 fps cap). The battle map, not the look-dev pad: the AI needs a scenario with a victory point to plan on.
#
# Staging (scenario hold_wall, greybox_01): ADC holds the east-field wall (squads 0-2, y ~425); EDP (squads 3-6) attacks
# from the north, its AI planning on the Wall point. One more EDP MG team (squad 7) is spawned at (620, 900), 475 m north
# of the wall: past the 400 m an infantryman spots at, so it walks before anything sees it. EDP's AI (-ContentionAI=1)
# gives it the Support job and sends it toward its stage point at the careful pace; nobody gives it an order here.
# The local player is EDP (-ini override of ContentionOrderSettings.LocalPlayer), so squad 7 can be selected: the set-up
# ring and the SETTING UP / READY line (arcs.md 10 H-4) are drawn for it, and the fog is EDP's view.
#
# Usage (PowerShell tool, from the repo root; the editor lock first, see CLAUDE.md "Machines"):
#   & tools/unreal/run_support_team_shots.ps1 -Out D:\Contention\work\1030\a [-Set probe|shots|open]
# -Set probe: the team followed at 90 m with a still every 20 s; the run's log has a "Crew:" line for each set-up state the
#   team enters (moving, setting up, ready, packing) and a "Contact halt:" line for each careful halt, to time the shots
#   from.
# -Set shots: the named views below.
# -Set open: the same cycle in the open, where the AI team above halts at a hedge gap ("3 in cover": its gunner kneels over
#   the hedge, #1006). The player's own MG team this time (-ContentionNoAI, local player ADC), on deterministic orders: it is
#   spawned at (910, 540) in the north-east field, walks north at the careful pace, is stopped at 24 s (the halt that
#   starts the set-up, as a contact halt does) about 70 m from any hedge, wall, wood or tree, so no man is sent on to a
#   cover cell (formations.md 11) and the gunner lies behind his gun; an unarmed EDP supply truck (edp_logistics) is spawned
#   about 165 m ahead of it at 34 s, on the end of the north-east ridge, for it to fire at (a rifle squad there shot the
#   team in the open dead before it could be ordered on), and at 42 s the team is ordered back south at the normal pace
#   (a careful move ordered while in contact would halt at once, orders.md 3 rule 4), so it packs up before it walks.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("probe", "shots", "open")][string]$Set = "shots",
    [string]$Engine = "D:\UE\5.8",
    [int]$Seconds = 0  # 0: the set's own length
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

$Team = 7 # the spawned team: the scenario's forces are squads 0-6
$stage = @(
    "4=Contention.Order spawn edp_mg_team 1 620 900",
    "5=Contention.Select $Team",
    # CameraGame first: setting the height ends a track (AContentionCameraPawn::SetHeight cancels the demo move and track)
    "5.2=Contention.CameraGame 90",
    "5.4=Contention.CameraTrack $Team",
    # the pointer off the frame's middle, so no hover highlight sits on the team
    "5.6=Contention.CursorAt 1700 150"
)
$gameArgs = @("-ContentionMap=greybox_01", "-ContentionScenario=hold_wall", "-ContentionAI=1",
    "-ini:Game:[/Script/Contention.ContentionOrderSettings]:LocalPlayer=1")
$pattern = "Crew:|Contact halt|AI:|Orders|Contention.Order|Error:|fps|hash"

if ($Set -eq "probe") {
    $length = if ($Seconds -gt 0) { $Seconds } else { 300 }
    $schedule = $stage
    $names = @()
    for ($t = 20; $t -lt $length; $t += 20) {
        $schedule += "$t=Shot showui"
        $names += ("probe_90_{0:d3}s" -f $t)
    }
    $null = Invoke-ContentionCapture -Out $Out -Name "probe" -Schedule $schedule -ShotNames $names -Seconds $length `
        -GameArgs $gameArgs -LogPattern $pattern -Engine $Engine
}
if ($Set -eq "shots") {
    # From probe run D:\Contention\work\1030\probe1 (tick / 20 = game s; the same ticks repeat run to run, its hashes are
    # in the log): squad 7 lands on tick 80 and starts setting up; EDP's AI orders it on, so it packs up from tick 120 to
    # 159 (teardown_s 2) and walks careful from tick 159; it halts on contact on tick 3899 (194.95 s), is setting up until
    # tick 3958 (197.9 s, setup_s 3) and ready from then on.
    # Each view: "<game seconds>|<camera height m or ->|<name>"; a height re-aims the camera 1 s before the still (set the
    # height, then track the team again).
    $views = @(
        "7.0|40|packing_40",          # tick 140: packing up after its first set-up (the gunner back on a knee)
        "60|-|careful_walk_40",       # the careful pace: bent low, slow
        "100|90|careful_walk_90",
        "194.5|40|walking_in_40",     # tick 3890: the last steps before the halt
        "195.3|-|halt_40",            # tick 3906: halted 7 ticks ago
        "196.0|-|going_down_40",      # tick 3920
        "196.8|-|setting_up_40",      # tick 3936: SETTING UP 1 s, the ring most of the way round
        "197.6|-|setting_up_end_40",  # tick 3952
        "198.2|-|ready_40",           # tick 3964: READY
        "198.8|-|fire_a_40",          # the first burst falls in here (the team may fire from tick 3958)
        "199.4|-|fire_b_40",
        "200.0|-|fire_c_40",
        "200.6|-|fire_d_40",
        "203.0|90|ready_90",
        "204.0|-|fire_90"
    )
    $schedule = $stage
    $names = @()
    foreach ($v in $views) {
        $t, $h, $n = $v -split '\|'
        if ($h -ne "-") {
            $schedule += @(("{0}=Contention.CameraGame {1}" -f ([double]$t - 1.0), $h),
                ("{0}=Contention.CameraTrack {1}" -f ([double]$t - 0.9), $Team))
        }
        $schedule += "$t=Shot showui"
        $names += $n
    }
    $length = if ($Seconds -gt 0) { $Seconds } else { 206 }
    $null = Invoke-ContentionCapture -Out $Out -Name "team" -Schedule $schedule -ShotNames $names -Seconds $length `
        -GameArgs $gameArgs -LogPattern $pattern -Engine $Engine
}
if ($Set -eq "open") {
    $open = @(
        "4=Contention.Order spawn adc_mg_team 0 910 540",
        "5=Contention.Select $Team",
        "5.2=Contention.CameraGame 40",
        "5.4=Contention.CameraTrack $Team",
        "5.6=Contention.CursorAt 1700 150",
        "6=Contention.Move 910 700 careful",
        "24=Contention.Stop",
        "34=Contention.Order spawn edp_logistics 1 910 720",
        "42=Contention.Move 910 500"
    )
    $views = @(
        "6.6|-|open_first_packing_40", # ordered on at 6 s, during the spawn's set-up: it packs up for 2 s
        "16|-|open_careful_walk_40",
        "24.3|-|open_halt_40",          # stopped at 24 s: the halt that starts the set-up
        "25.0|-|open_going_down_40",
        "26.0|-|open_setting_up_40",
        "27.6|-|open_ready_40",
        "35.5|-|open_fire_a_40",        # the truck lands about 165 m ahead at 34 s, inside the team's 90 degree arc
        "36.5|-|open_fire_b_40",
        "37.5|-|open_fire_c_40",
        "40.0|90|open_ready_90",
        "42.6|40|open_packing_40",     # ordered back at 42 s: packing up (teardown_s 2), the gunner back on a knee
        "45.5|-|open_moving_on_40"
    )
    $schedule = @()
    $names = @()
    foreach ($v in $views) {
        $t, $h, $n = $v -split '\|'
        if ($h -ne "-") {
            $schedule += @(("{0}=Contention.CameraGame {1}" -f ([double]$t - 1.0), $h),
                ("{0}=Contention.CameraTrack {1}" -f ([double]$t - 0.9), $Team))
        }
        $schedule += "$t=Shot showui"
        $names += $n
    }
    # One list in time order: the staging orders and the views.
    $schedule = @($open + $schedule | Sort-Object { [double]($_ -split '=', 2)[0] })
    $length = if ($Seconds -gt 0) { $Seconds } else { 48 }
    $null = Invoke-ContentionCapture -Out $Out -Name "open" -Schedule $schedule -ShotNames $names -Seconds $length `
        -GameArgs @("-ContentionMap=greybox_01", "-ContentionScenario=hold_wall", "-ContentionNoAI") `
        -LogPattern $pattern -Engine $Engine
}
