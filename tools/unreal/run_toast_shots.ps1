# The toast feed (#140, docs/design/hud.md 9.2) over a staged fight on the slice map. An own rifle squad and tank (player 0)
# are spawned south of village_house_1, an enemy rifle squad and APC (player 1) about 90 m north of them; nobody is ordered:
# they fire at will. Views at 150 m: the feed while the fight starts, later with more lines, then after Space
# (Contention.JumpToToast) and after a click on the top line (Contention.Click), each of which moves the camera to the
# toast's fixed jump point. Fog on (the "spotted" and "destroyed" lines depend on it). Slice scenario, off screen, below
# normal priority, 60 fps cap (ContentionCapture.ps1, #461).
# Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_toast_shots.ps1 -Out D:\Contention\work\140\a [-Name toasts]
# The game log (<Name>.log in -Out) has one "Toast: <kind>, squad S, soldier I, at (x, y) (tick T)" line per piece of the
# feed's own news, and "Contention.JumpToToast: camera moved" for the Space press.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [string]$Name = "toasts",
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$X = 487; $Y = 420      # own squads (south of village_house_1)
$EY = 330               # enemy squads, 90 m north
$at = @("5=Contention.Order spawn adc_rifle_squad 0 $X $Y", "5.2=Contention.Order spawn adc_mbt 0 $($X + 35) $Y",
    "5.4=Contention.Order spawn edp_rifle_squad 1 $X $EY", "5.6=Contention.Order spawn edp_apc 1 $($X + 40) $EY",
    "6=Contention.CameraPreset rts150", "6.3=Contention.CameraLook $X $(($Y + $EY) / 2) -90", "6.6=Contention.CursorAt 900 500")
$names = @()
$shot = {
    param([double]$t, $cmds, $name)
    $u = $t
    foreach ($c in $cmds) { $script:at += "$u=$c"; $u += 0.3 }
    $script:at += "$($u + 0.7)=Shot showui"
    $script:names += $name
}
& $shot 12 @() "feed_start_150m"
& $shot 40 @() "feed_later_150m"
& $shot 60 @() "feed_60s_150m"
# Space: the camera goes to the newest line's point. Then look away and click the top line (the ToastTopPixels row, x 100).
& $shot 63 @("Contention.JumpToToast") "after_space_150m"
& $shot 66 @("Contention.CameraLook 200 200 -90", "Contention.Click 100 106") "after_click_150m"
$null = Invoke-ContentionCapture -Out $Out -Name $Name -Schedule $at -ShotNames $names -Seconds 70 `
    -GameArgs @("-ContentionScenario=slice") -LogPattern "Toast|JumpToToast|Error:|fps|hash" -Engine $Engine
