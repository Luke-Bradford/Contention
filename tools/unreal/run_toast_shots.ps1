# The toast feed (#140, docs/design/hud.md 9.2) over a staged fight on the slice map. An own rifle squad and anti-tank team
# (player 0) are spawned south of village_house_1, an enemy rifle squad and IFV (player 1) 170 m north of them; nobody is
# ordered: they fire at will. The slice force's own tank and guns join in, so the fight is over about 1.5 s after the
# spawn and its toasts (6 s each) are gone by about 12 s. Views at 150 m, the camera parked over the own start area:
# the feed, then after Space (Contention.JumpToToast: the newest line's point) and after a click on the fourth line
# (Contention.Click on its row), each of which moves the camera to that toast's fixed jump point. Fog on (the "spotted" and "destroyed" lines depend on it). Slice scenario, off screen, below
# normal priority, 60 fps cap (ContentionCapture.ps1, #461).
# Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_toast_shots.ps1 -Out D:\Contention\work\140\a [-Name toasts]
# The game log (<Name>.log in -Out) has one "Toast: <kind>, squad S, soldier I, at (x, y) (tick T)" line per piece of the
# feed's own news, "Contention.JumpToToast: camera moved" for the Space press and "Toast clicked: camera to (x, y)" for
# the click.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [string]$Name = "toasts",
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$X = 487; $Y = 420      # own squads (south of village_house_1)
$EY = 250               # enemy squads, 170 m north
$at = @("5=Contention.Order spawn adc_rifle_squad 0 $X $Y", "5.2=Contention.Order spawn adc_at_team 0 $($X + 25) $Y",
    "5.4=Contention.Order spawn edp_rifle_squad 1 $X $EY", "5.6=Contention.Order spawn edp_ifv 1 $($X + 40) $EY",
    "6=Contention.CameraPreset rts150", "6.3=Contention.CameraLook 300 80 -90", "6.6=Contention.CursorAt 900 500")
$names = @()
$shot = {
    param([double]$t, $cmds, $name)
    $u = $t
    foreach ($c in $cmds) { $script:at += "$u=$c"; $u += 0.3 }
    $script:at += "$($u + 0.7)=Shot showui"
    $script:names += $name
}
& $shot 7.5 @() "feed_150m"
# Space: the camera goes to the newest line's point.
& $shot 8.5 @("Contention.JumpToToast") "after_space_150m"
# Back over the start area, then a click on the fourth line (ToastTopPixels 80 + 3 x (24 + 4) reference px, x 1.2 at
# 1080 p: its middle is near y 210).
& $shot 9.8 @("Contention.CameraLook 300 80 -90", "Contention.Click 100 210") "after_click_150m"
$null = Invoke-ContentionCapture -Out $Out -Name $Name -Schedule $at -ShotNames $names -Seconds 14 `
    -GameArgs @("-ContentionScenario=slice") -LogPattern "Toast|Error:|fps|hash" -Engine $Engine
