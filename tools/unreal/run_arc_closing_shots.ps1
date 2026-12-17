# The #930 captures PR #1012 left open (docs/design/arcs.md 10; lead's list on #930): a guided mortar's laid sector at 150 m with
# the fire-mission cursor white inside it and amber RE-LAY 15 s outside it but in range (same camera), an MG team's fan from a
# hedge at 40 m, that team's icon flash when an enemy on its flank shoots it (H-5), and an Ardent swinging its gun 135 degrees
# to an enemy and firing on arrival while its hull stays put (H-1). Through the #461 launcher on the battle map (scenario
# hold_wall, greybox_01, -ContentionNoAI so no AI moves the staged units). Cursors are put on map points with
# Contention.CursorAtGround, so they land on the same ground whatever the window size.
#
# Two parts, each its own run so the enemies one part spawns never shoot into the other:
#   cover  squad 7 = adc_guided_mortar at (620, 396), laid north (its spawn heading); squad 8 = adc_mg_team walked up to the
#          south side of hedge_e_1w (700..790, y 470); squad 9 = edp_rifle_squad spawned 200 m east of it (its right flank)
#   gun    squad 7 = adc_mbt (Ardent) at (660, 420), gun and hull north; squad 8 = edp_ltv spawned 100 m away, 135 degrees
#          to its left (south-west), in the open
# Usage (PowerShell tool, from the repo root; the editor lock first, see CLAUDE.md "Machines"):
#   & tools/unreal/run_arc_closing_shots.ps1 -Part cover -Out D:\Contention\work\930\d
param(
    [Parameter(Mandatory = $true)][ValidateSet("cover", "gun")][string]$Part,
    [Parameter(Mandatory = $true)][string]$Out,
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

# "<game seconds>=<console command>"; every Shot is named in $names, in order.
if ($Part -eq "cover") {
    $seconds = 24
    $schedule = @(
        "4=Contention.Order spawn adc_guided_mortar 0 620 396",
        "4.1=Contention.Order spawn adc_mg_team 0 745 458",
        "5=Contention.Select 8",
        "5.1=Contention.Move 745 466",
        # H-6: the mortar selected, the sector tinted from its 200 m min range; then the cursor inside it (white) and 22
        # degrees off the lay at 253 m (in range, outside the +-15 degree sector: amber RE-LAY 15 s), same camera.
        "6=Contention.Select 7",
        "6.2=Contention.CameraLook 650 600 -90",
        "6.4=Contention.CameraGame 150",
        "8=Shot showui",
        "8.2=Contention.FireMissionArm",
        "8.4=Contention.CursorAtGround 640 640",
        "10=Shot showui",
        "10.2=Contention.CursorAtGround 715 630",
        "12=Shot showui",
        "12.2=Contention.Cancel",
        "12.3=Contention.CursorAt off",
        # H-3 from cover: the MG team set up behind the hedge, its fan over the field to the north.
        "13=Contention.Select 8",
        "13.2=Contention.CameraLook 745 462 -90",
        "13.4=Contention.CameraGame 40",
        "20=Shot showui",
        # H-5: an enemy rifle squad 200 m east, outside the team's 90 degree arc, shoots it; the team re-aims at once (run e's
        # log: "ArcReaim: squad 8 turns to (944, 451) (tick 420)", 21.0 s), so the 1 s icon flash is up at 21.4 s.
        "21=Contention.Order spawn edp_rifle_squad 1 945 450",
        "21.4=Shot showui"
    )
    $names = @("sector_selected_150", "lay_inside_150", "lay_relay_150", "hedge_fan_40", "reaim_flash_40")
}
else {
    $seconds = 16
    $schedule = @(
        "4=Contention.Order spawn adc_mbt 0 660 420",
        "5=Contention.Select 7",
        "5.2=Contention.CameraLook 660 410 -90",
        "5.4=Contention.CameraGame 40",
        # H-1: the enemy appears 135 degrees from the gun; at 40 degrees/s the gun takes 3.4 s and fires on the tick it arrives.
        "6=Contention.Order spawn edp_ltv 1 589 349",
        # The ltv lands on tick 121 (the order is sent for tick 120); 135 degrees at 2 degrees a tick is 68 ticks, so the gun
        # arrives and fires on about tick 189 (9.45 s). Mid-swing (about 60 degrees), just before arrival (about 128 degrees),
        # and the shot (its muzzle dust).
        "7.6=Shot showui",
        "9.3=Shot showui",
        "9.7=Shot showui"
    )
    $names = @("gun_swing_40", "gun_arriving_40", "gun_fires_40")
}
$null = Invoke-ContentionCapture -Out $Out -Name "arcs_$Part" -Schedule $schedule -ShotNames $names -Seconds $seconds `
    -GameArgs @("-ContentionMap=greybox_01", "-ContentionScenario=hold_wall", "-ContentionNoAI") `
    -LogPattern "Orders|ArcReaim|Error:|fps|hash|CursorAtGround" -Engine $Engine
