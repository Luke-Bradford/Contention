# Look-dev shots of the vehicle models (#379). The models are checked on the look-dev level (a flat pad, no battle:
# setup_lookdev_map.py); only -Set slice loads the battle. Every run is off screen, at low priority and capped at
# 60 fps (ContentionCapture.ps1). Copies the screenshots to an output folder as <set>_<nn>_<view>.png with the game
# log (<set>.log). Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_vehicle_shots.ps1 -Out D:\Contention\work\379\after [-Set lineup|slice|both] [-Extra "-arg"]
# -Set lineup (the default; look-dev level): the Contention.LookDev lineup (every vehicle with a model per faction, then
#   the same vehicles destroyed).
#   1 lineup ~30 m   2 lineup 100 m (ref100)   3 lineup 150 m (rts150)   4 first faction's row close
#   5 second faction's row close   6 wreck row close   7 first vehicle close side-on
#   8 the same after Contention.LookDevDrive 0.6 12 (wheels turned, gun up)
# -Set slice (battle): the real slice vehicles at their start zone on map 01 (the first ~45 s are shader preparation).
#   1 ADC start zone ref100   2 the same, rts150
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("lineup", "slice", "both")][string]$Set = "lineup",
    [string[]]$Extra = @(),
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
if ($Set -in @("lineup", "both")) {
    # The lineup from the pad's origin: soldiers at y 0, the factions' vehicle rows at y 10 and y 24, wrecks at y 38;
    # x 0 to ~36 (wrecks to ~84).
    $schedule = @(
        "3=Contention.LookDev 0 0", "3.5=Contention.CameraPreset off", "4=Contention.CameraLook 18 20 -75",
        "4.5=Contention.CameraHeight 30", "5=Contention.CameraPitch -40", "12=Shot showui",
        "13=Contention.CameraPreset ref100", "18=Shot showui",
        "19=Contention.CameraPreset rts150", "24=Shot showui",
        "25=Contention.CameraPreset off", "25.5=Contention.CameraLook 10 11 -60", "26=Contention.CameraHeight 9",
        "26.5=Contention.CameraPitch -22", "31=Shot showui",
        "32=Contention.CameraLook 10 25 -60", "37=Shot showui",
        "38=Contention.CameraLook 10 39 -60", "43=Shot showui",
        "44=Contention.CameraLook 0 8 -88", "44.5=Contention.CameraHeight 7", "45=Contention.CameraPitch -12",
        "50=Shot showui", "51=Contention.LookDevDrive 0.6 12", "53=Shot showui")
    $names = @("lineup_30m", "lineup_ref100", "lineup_rts150", "row_first_faction", "row_second_faction", "row_wrecks",
        "first_vehicle_side", "first_vehicle_driven")
    $null = Invoke-ContentionCapture -Out $Out -Name "lineup" -Schedule $schedule -ShotNames $names -Seconds 55 -LookDev `
        -GameArgs $Extra -LogPattern "fps|drawn with|look-dev|Error" -Engine $Engine
}
if ($Set -in @("slice", "both")) {
    $schedule = @(
        "44=Contention.CameraLook 512 80 -90", "44.5=Contention.CameraPreset ref100", "50=Shot showui",
        "51=Contention.CameraPreset rts150", "56=Shot showui")
    $null = Invoke-ContentionCapture -Out $Out -Name "slice" -Schedule $schedule -ShotNames @("adc_zone_ref100", "adc_zone_rts150") `
        -Seconds 58 -GameArgs (@("-ContentionScenario=slice", "-ContentionNoFog") + $Extra) `
        -LogPattern "fps|hash|drawn with|Error" -Engine $Engine
}
