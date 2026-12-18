# Crew weapons going into action (#1031): an MG team's gun down on its bipod, the command launcher on its tripod and the light
# launcher on the gunner's shoulder while the sim has the team setting up or set up (arcs.md 5.2), and back to carried when it
# packs up. Codex's kit (Saved/Court/Crew1031, imported by tools/unreal/setup_crew_kit.py), at the 40 m and 150 m game cameras,
# through the #461 launcher (off screen, below normal priority, 60 fps cap). The battle map: the set-up cycle needs the sim's
# teams.
#
# Staging (scenario hold_wall, greybox_01, -ContentionNoAI, local player ADC): the scenario's forces are squads 0-6. Three
# teams of the local side are spawned side by side in the open north-east field, about 70 m from any hedge, wall, wood or tree
# (run_support_team_shots.ps1 -Set open's ground), so nobody is sent to cover and the machine gunner lies behind his gun:
#   squad 7 adc_mg_team (gpmg_762) at (895, 540), squad 8 adc_at_team (atgm_light) at (915, 540), squad 9 edp_at_team
#   (atgm_command; an EDP team on the ADC side: the kit is per faction, the side does not matter) at (935, 540).
# Each walks north at the careful pace, all three are stopped at 24 s (the halt starts the set-up: setup_s 3, 8 and 15), an
# unarmed EDP truck lands about 120 m ahead at 42 s for them to fire at, and at 50 s they are ordered back south, so they pack
# up before they walk.
#
# Usage (PowerShell, under the editor lock, CLAUDE.md "Machines"):
#   & tools/unreal/run_crew_kit_shots.ps1 -Out D:\Contention\work\1031\a [-Set shots|close]
# -Set shots: the game cameras (40 m and 150 m, the game's own pitch and field of view), tracking the middle team.
# -Set close: the same run seen through a 12 degree field of view from the 40 m camera (about a fifth of the frame width),
#   each team in turn, to check where the props stand against the men (contact), not how the game shows them.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("shots", "close")][string]$Set = "shots",
    [string]$Engine = "D:\UE\5.8",
    [int]$Seconds = 0  # 0: the set's own length
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

$Track = 8 # the middle team
$stage = @(
    "4=Contention.Order spawn adc_mg_team 0 895 540",
    "4.1=Contention.Order spawn adc_at_team 0 915 540",
    "4.2=Contention.Order spawn edp_at_team 0 935 540",
    "5=Contention.Select $Track",
    "5.2=Contention.CameraGame 40",
    "5.4=Contention.CameraTrack $Track",
    "5.6=Contention.CursorAt 1700 150",
    "6=Contention.Select 7",
    "6.1=Contention.Move 895 640 careful",
    "6.2=Contention.Select 8",
    "6.3=Contention.Move 915 640 careful",
    "6.4=Contention.Select 9",
    "6.5=Contention.Move 935 640 careful",
    "24=Contention.Select 7 8 9",
    "24.1=Contention.Stop",
    "24.2=Contention.Select",   # nothing selected from here on: no rings or selection marks over the men
    "42=Contention.Order spawn edp_logistics 1 915 720",
    "50=Contention.Select 7",
    "50.1=Contention.Move 895 500",
    "50.2=Contention.Select 8",
    "50.3=Contention.Move 915 500",
    "50.4=Contention.Select 9",
    "50.5=Contention.Move 935 500",
    "50.6=Contention.Select"
)
# Each view: "<game seconds>|<camera height m or ->|<name>[|<squad to track>]"; a height re-aims the camera 1 s before the still.
$views = if ($Set -eq "close") { @(
    "16|40|close_carried_mg|7",
    "16.4|40|close_carried_light|8",
    "16.8|40|close_carried_cmd|9",
    "25.0|40|close_mg_going_down|7",
    "26.5|40|close_mg_setting_up|7",
    "33|40|close_mg_ready|7",
    "34.5|40|close_light_ready|8",
    "36|40|close_cmd_setting_up|9",
    "41|40|close_cmd_ready|9",
    "44.5|40|close_mg_fire|7",
    "46|40|close_light_fire|8",
    "51|40|close_mg_packing|7",
    "52.5|40|close_cmd_packing|9"
) } else { @(
    "16|-|carried_40",          # the careful walk: the gun in the gunner's hands, the launchers on the AT men's backs
    "25.5|-|setting_up_40",     # stopped at 24 s: the gunner going down behind his gun, the launchers coming off the backs
    "30|-|setting_up_b_40",     # the gun ready (setup_s 3), the light launcher ready at 32 s, the tripod at 39 s
    "40|-|ready_40",
    "41.5|150|ready_150",
    "44|40|fire_40",            # the truck lands at 42 s
    "45|-|fire_b_40",
    "47|150|fire_150",
    "51|40|packing_40",         # ordered back at 50 s: packing up, the weapons back to carried
    "55|-|moving_on_40"
) }
$schedule = @()
$names = @()
foreach ($v in $views) {
    $t, $h, $n, $q = $v -split '\|'
    $squad = if ($q) { $q } else { $Track }
    if ($h -ne "-") {
        # close views come 0.4 s apart: aim them 0.35 s before
        $lead = if ($Set -eq "close") { 0.35 } else { 1.0 }
        $schedule += @(("{0}=Contention.CameraGame {1}" -f ([double]$t - $lead), $h),
            ("{0}=Contention.CameraTrack {1}" -f ([double]$t - $lead + 0.05), $squad))
        if ($Set -eq "close") {
            $schedule += ("{0}=Contention.CameraFov 12" -f ([double]$t - $lead + 0.1))
        }
    }
    $schedule += $(if ($Set -eq "close") { "$t=Shot" } else { "$t=Shot showui" })
    $names += $n
}
$schedule = @($stage + $schedule | Sort-Object { [double]($_ -split '=', 2)[0] })
$length = if ($Seconds -gt 0) { $Seconds } else { 57 }
$null = Invoke-ContentionCapture -Out $Out -Name $(if ($Set -eq "close") { "close" } else { "kit" }) -Schedule $schedule -ShotNames $names -Seconds $length `
    -GameArgs @("-ContentionMap=greybox_01", "-ContentionScenario=hold_wall", "-ContentionNoAI") `
    -LogPattern "Crew|crew kit|Contention.Order|Error:|fps|hash" -Engine $Engine
