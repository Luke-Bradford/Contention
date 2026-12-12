# Close-up screenshots of map 01's props (#307: vehicles, sheds, piles, bales, garden fences), for before/after checks.
# Usage (from the repo root):  & tools/unreal/run_prop_shots.ps1 -Out D:\Contention\work\307\after [-Extra "-ContentionOverlay=cells"]
# The run is off screen, at low priority and capped at 60 fps (ContentionCapture.ps1). The shots are copied as
# prop_<nn>_<view>.png, with the game log as prop.log. The views (seconds of game time; the first ~45 s are shader
# preparation):
#   1 village, 100 m at 45 degrees (Contention.CameraPreset ref100)   2 farm yard: tractor, trailer, car, woodpiles
#   3 village street: bus shelter, burnt car, parked cars              4 west gardens: shed, fence, woodpile
#   5 hay bales in the south-west field                                6 east gardens: fences, shed, woodpile, car
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [string[]]$Extra = @(),
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$schedule = @(
    "48=Contention.CameraLook 512 470 -90", "48.5=Contention.CameraPreset ref100", "52=Shot showui",
    "53=Contention.CameraLook 205 392 -60", "53.5=Contention.CameraHeight 40", "57=Shot showui",
    "58=Contention.CameraLook 512 462 -90", "58.5=Contention.CameraHeight 35", "62=Shot showui",
    "63=Contention.CameraLook 466 488 -45", "63.5=Contention.CameraHeight 30", "67=Shot showui",
    "68=Contention.CameraLook 362 236 -90", "68.5=Contention.CameraHeight 22", "72=Shot showui",
    "73=Contention.CameraLook 565 520 -90", "73.5=Contention.CameraHeight 60", "77=Shot showui"
)
$names = @("village_ref100", "farm_yard", "village_street", "west_gardens", "hay_bales", "east_gardens")
$null = Invoke-ContentionCapture -Out $Out -Name "prop" -Schedule $schedule -ShotNames $names -Seconds 80 -GameArgs $Extra `
    -LogPattern "fps|hash|props|prop mesh|Error" -Engine $Engine
