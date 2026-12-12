# Close shots of the wreck row of the look-dev lineup (#634), to set beside the hand-over's state sheets
# (D:\Contention\work\assets-r13-army\evidence\states\*.jpg). Off screen, below normal priority, look-dev level (ContentionCapture.ps1).
# The lineup's wreck row is at y 38: one wreck per unit in data order, 12 m apart, from x 0 (ADC ltv, apc, ifv, mbt, then EDP).
#   & tools/unreal/run_wreck_shots.ps1 -Out D:\Contention\work\634\after_wrecks
# Shots, from 9 m up at -40 degrees, one per wreck: wreck_<unit>.png
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [string[]]$Extra = @(),
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$units = @("adc_ltv", "adc_apc", "adc_ifv", "adc_mbt", "edp_ltv", "edp_apc", "edp_ifv", "edp_mbt")
$schedule = @("3=Contention.LookDev 0 0", "3.5=Contention.CameraPreset off", "5=Contention.CameraPitch -40",
    "5.5=Contention.CameraHeight 9")
$t = 12
for ($i = 0; $i -lt $units.Count; $i++) {
    # Aim a little north of the wreck so that the framing from the south shows the whole model and its thrown turret.
    $schedule += "$t=Contention.CameraLook $(12 * $i) 41 -60"
    $schedule += "$($t + 2.5)=Shot showui"
    $t += 4
}
$null = Invoke-ContentionCapture -Out $Out -Name "wrecks" -Schedule $schedule -ShotNames ($units | ForEach-Object { "wreck_$_" }) `
    -Seconds ($t + 3) -LookDev -GameArgs $Extra -LogPattern "look-dev|Error" -Engine $Engine
