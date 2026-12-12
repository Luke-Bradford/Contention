# The building badge, the enter cursor and the buildings debug overlay on the battle map (#297, docs/design/buildings.md 13
# and 19.11), at the RTS camera's 150 m framing and at 40 m, on one house (village_house_1, building 3).
# Badge: Contention.BadgeTest draws it as a structural house (state 2) with 9 own men inside a capacity of 6 and one holed
# face (look-dev: the server has no fight that leaves exactly that). Cursor: Contention.CursorAt puts the pointer on the
# screen centre (the server has no mouse) with squad 0 selected, so it sits over the house: "14 room" for the intact one.
# Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_building_badge_shots.ps1 -Out D:\Contention\work\297\badge
# Off screen, low priority, 60 fps cap (ContentionCapture.ps1), fixed 1/60 s step, on the slice scenario with fog off.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateRange(0, 64)][int]$Building = 3,
    [ValidateRange(0, 2000)][double]$X = 487,
    [ValidateRange(0, 2000)][double]$Y = 466,
    [string]$Name = "badge",
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$near = @("Contention.CameraPreset off", "Contention.CameraHeight 40", "Contention.CameraPitch -48")
$far = @("Contention.CameraPreset rts150", "Contention.CameraLook $X $Y -90")
$at = @()
$t = 46.0
$step = {
    param($cmds, $shot)
    foreach ($c in $cmds) { $script:at += "$($script:t)=$c"; $script:t += 0.3 }
    $script:t += 1.2
    $script:at += "$($script:t)=$shot"
    $script:t += 1.0
}
$names = @()
& $step $far "Contention.BadgeTest $Building 2 9 6 1"
& $step @() "Shot showui"; $names += "badge_150m"
& $step $near "Shot showui"; $names += "badge_40m"
& $step @("Contention.BadgeTest off", "Contention.Select 0", "Contention.CursorAt 960 540", "Contention.Overlay +buildings") "Shot showui"; $names += "cursor_overlay_40m"
& $step $far "Shot showui"; $names += "cursor_overlay_150m"
$run = Invoke-ContentionCapture -Out $Out -Name $Name -Schedule $at -ShotNames $names -Seconds ([int]($t + 3)) `
    -GameArgs @("-UseFixedTimeStep", "-FPS=60", "-ContentionScenario=slice", "-ContentionNoFog") -LogPattern "Building|BadgeTest|Error:|fps" -Engine $Engine
Write-Output "stills: $($run.Stills.Count) ($($names -join ', '))"
