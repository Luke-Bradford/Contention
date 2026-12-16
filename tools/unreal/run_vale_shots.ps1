# Brodek Vale's fixed shots (#915): the baseline Codex asks for in docs/art/claude-brief.md, one script so every later run
# (organic map pass, #916) uses the same views. Off screen, BelowNormal, 60 fps cap (ContentionCapture.ps1); the battle
# map `brodek_vale` with scenario `valley`, HUD hidden. Take the editor lock first (Saved/Court/Editor.lock).
# Usage (PowerShell tool, from the repo root; about 2 min):
#   & tools/unreal/run_vale_shots.ps1 -Out D:\Contention\work\915\after
# Views (sim metres: the village road runs north-south at x ~ 520, the church plot is (460..490, 528..538)):
#   village_40      40 m over the shop and the bend, RTS pitch, the level's overcast light
#   street_5m       5 m, looking north up the road from the south end of the village
#   churchyard_5m   5 m, looking at the church from the road side
#   churchyard_40   40 m over the church plot and its yard
#   lowsun_150      150 m over the village, Contention.LookSun lowsun (35 degrees)
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [string[]]$Extra = @(),
    [int]$MaxFps = 60,   # 0: uncapped, to measure frame time (#934)
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$schedule = @(
    "2=showhud",
    "50=Contention.CameraPreset off", "50.3=Contention.CameraLook 510 500 -90", "50.6=Contention.CameraHeight 40", "50.9=Contention.CameraPitch -52", "56=Shot",
    "57=Contention.CameraLook 515 440 -90", "57.3=Contention.CameraHeight 5", "57.6=Contention.CameraPitch -8", "63=Shot",
    "64=Contention.CameraLook 500 560 -90", "64.3=Contention.CameraHeight 5", "64.6=Contention.CameraPitch -8", "70=Shot",
    "71=Contention.CameraLook 475 531 -90", "71.3=Contention.CameraHeight 40", "71.6=Contention.CameraPitch -52", "77=Shot",
    "78=Contention.LookSun lowsun", "78.3=Contention.CameraLook 510 510 -90", "78.6=Contention.CameraHeight 150", "78.9=Contention.CameraPitch -52", "86=Shot"
)
$names = @("village_40", "street_5m", "churchyard_5m", "churchyard_40", "lowsun_150")
$null = Invoke-ContentionCapture -Out $Out -Name "vale" -Schedule $schedule -ShotNames $names -Seconds 90 -MaxFps $MaxFps `
    -GameArgs (@("-ContentionMap=brodek_vale", "-ContentionScenario=valley") + $Extra) `
    -LogPattern "fps|hash|Map view|authored model|LookSun|LogMaterial|Error|Warning: .*model" -Engine $Engine
