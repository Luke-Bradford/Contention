# Runs the battle map in -game, takes the standard set of look screenshots, and copies them to an output folder.
# For changes to the battle map's look (ground, lighting, dressing): a model, pose or material check belongs on the
# look-dev level instead (run_unit_shots.ps1 -Set lineup, run_vehicle_shots.ps1; ContentionCapture.ps1 says why).
# Usage (from the repo root):  & tools/unreal/run_shots.ps1 -Out D:\Contention\work\222\before [-Extra "-ContentionOverlay=cells"]
# (-Extra is extra game arguments, one array element each; this is a local developer tool.)
# The run is off screen, at low priority and capped at 60 fps (ContentionCapture.ps1): the "fps" on the log's summary
# line is the capped rate, not a measurement. The shots are copied as shot_<nn>_<view>.png, with the game log as
# shot.log (the hash lines). The views (seconds of game time; the first ~45 s are shader preparation):
#   1 default camera (tactical, the player's forces)   2 village from the south, 120 m
#   3 low-angle horizon up the road (12 m, pitch -5)  4 farm, 90 m
#   5 edge of the north-west wood, 40 m                6 stat unit over the village (frame and GPU ms)
#   7 reference framing over the village (#269: Contention.CameraPreset ref100, 100 m at 45 degrees)
#   8 reference framing where the farm track crosses the west hedge (ruts, gateway, verges, stubble)
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [string[]]$Extra = @(),
    [int]$Seconds = 92,  # 82 s before #269 added shots 7 and 8 (5 s each)
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$schedule = @(
    "50=Shot showui",
    "51=Contention.CameraLook 512 430 -90", "51.5=Contention.CameraHeight 120", "55=Shot showui",
    "56=Contention.CameraLook 512 410 -90", "56.5=Contention.CameraHeight 12", "57=Contention.CameraPitch -5",
    "60=Shot showui",
    "61=Contention.CameraPitch off", "61.5=Contention.CameraLook 206 360 -60", "62=Contention.CameraHeight 90",
    "65=Shot showui",
    "66=Contention.CameraLook 200 690 -20", "66.5=Contention.CameraHeight 40", "70=Shot showui",
    "71=Contention.CameraLook 512 470 -90", "71.5=Contention.CameraHeight 90", "72=stat unit", "76=Shot showui",
    "77=stat unit", "77.5=Contention.CameraLook 512 500 -90", "78=Contention.CameraPreset ref100", "82=Shot showui",
    "83=Contention.CameraLook 300 425 -90", "83.5=Contention.CameraPreset ref100", "88=Shot showui"
)
$names = @("default", "village_120m", "road_horizon", "farm_90m", "wood_edge_40m", "village_stat_unit", "village_ref100",
    "hedge_gateway_ref100")
$null = Invoke-ContentionCapture -Out $Out -Name "shot" -Schedule $schedule -ShotNames $names -Seconds $Seconds -GameArgs $Extra `
    -LogPattern "fps|hash|Map view|Dressing|Error" -Engine $Engine
