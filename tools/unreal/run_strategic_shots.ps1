# The strategic zoom (#330, docs/design/campaign-battles.md 11): the slice battle at the start, fog on, seen from the camera
# heights where the HUD changes: 90 m (tactical icons), 150 m (the default RTS framing, icons), 200 m (the first height of
# symbols), 400 m, 800 m and 1,500 m (the operational band, the whole map).
# Usage (PowerShell tool, from the repo root; one run, about 90 s):
#   & tools/unreal/run_strategic_shots.ps1 -Out D:\Contention\work\330\shots
# Off screen, low priority, 60 fps cap (ContentionCapture.ps1). The camera looks north from the ADC line and the HUD is drawn
# into the stills (Shot showui). Fog is on: no symbol for the EDP side until it is spotted (the first seconds).
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [string]$Name = "strategic",
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
# Where the camera looks at each height: on the ADC line (y 20 to 100, x 200 to 820), wider as the camera rises. The far step
# cannot show the whole 1,024 m map: the operational band sees about 1,400 x 800 m (hud.md 3, 11).
$steps = @(@(90, 520, 70), @(150, 520, 70), @(200, 520, 70), @(400, 420, 70), @(800, 520, 90), @(1500, 520, 200))
$at = @("46=Contention.CameraPreset off")
$names = @()
$t = 46.5
foreach ($s in $steps) {
    $at += "$t=Contention.CameraLook $($s[1]) $($s[2]) -90"
    $t += 0.3
    $at += "$t=Contention.CameraHeight $($s[0])"
    $t += 2.0
    $at += "$t=Shot showui"
    $t += 1.0
    $names += "zoom_$($s[0])m"
}
$run = Invoke-ContentionCapture -Out $Out -Name $Name -Schedule $at -ShotNames $names -Seconds ([int]($t + 3)) `
    -GameArgs @("-UseFixedTimeStep", "-FPS=60", "-ContentionScenario=slice") -LogPattern "Error:|fps" -Engine $Engine
Write-Output "stills: $($run.Stills.Count) ($($names -join ', '))"
# Fog off (every living enemy counts as spotted): own symbols selected (squads 0, 1 and 12) at the far step, then the EDP line.
$at2 = @("46=Contention.CameraPreset off", "46.3=Contention.CameraLook 520 200 -90", "46.6=Contention.CameraHeight 1500", "46.9=Contention.Select 0 1 12",
    "49=Shot showui", "50=Contention.Select", "50.3=Contention.CameraLook 520 800 -90", "52.5=Shot showui")
$run2 = Invoke-ContentionCapture -Out $Out -Name "$Name`_nofog" -Schedule $at2 -ShotNames @("nofog_1500m_selected", "nofog_1500m_edp") -Seconds 56 `
    -GameArgs @("-UseFixedTimeStep", "-FPS=60", "-ContentionScenario=slice", "-ContentionNoFog") -LogPattern "Error:|fps" -Engine $Engine
Write-Output "stills: $($run2.Stills.Count) (nofog_1500m_selected, nofog_1500m_edp)"
