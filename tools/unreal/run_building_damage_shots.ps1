# Building damage states on the battle map (#297, docs/design/buildings.md 19.1): one building drawn in each state 0..4
# (Contention.BuildingState, look-dev: the drawing is forced, the sim is not touched) at the RTS camera's 150 m framing and
# at 40 m, plus one shot inside the burst the sim's BuildingDamaged event brings.
# Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_building_damage_shots.ps1 -Out D:\Contention\work\297\after                      # village_house_1 (index 3)
#   & tools/unreal/run_building_damage_shots.ps1 -Out D:\Contention\work\297\church -Building 5 -X 480 -Y 528
# Off screen, low priority, 60 fps cap (ContentionCapture.ps1), on the battle map (the change is about the battle), with a
# fixed 1/60 s step. -Building is the sim's building index (map.json order), -X/-Y its centre in sim metres.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateRange(0, 64)][int]$Building = 3,
    [ValidateRange(0, 2000)][double]$X = 487,
    [ValidateRange(0, 2000)][double]$Y = 466,
    [string]$Name = "house",
    [string[]]$Extra = @(),
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$at = @("46=Contention.CameraPreset rts150", "46.3=Contention.CameraLook $X $Y -90")
$shotNames = @()
$t = 50.0
foreach ($state in 0..4) {
    $at += "$t=Contention.BuildingState $Building $state"
    if ($state -ge 1) {
        # the burst: a second and a half after the swap, the dust still over the footprint
        $at += "$($t + 1.5)=Shot"
        $shotNames += "s${state}_150m_burst"
    }
    $at += "$($t + 10)=Shot"
    $shotNames += "s${state}_150m"
    $at += @("$($t + 10.4)=Contention.CameraPreset off", "$($t + 10.6)=Contention.CameraHeight 40", "$($t + 10.8)=Contention.CameraPitch -48",
        "$($t + 12.3)=Shot", "$($t + 12.7)=Contention.CameraPreset rts150", "$($t + 12.9)=Contention.CameraLook $X $Y -90")
    $shotNames += "s${state}_40m"
    $t += 15.0
}
$run = Invoke-ContentionCapture -Out $Out -Name "${Name}_damage" -Schedule $at -ShotNames $shotNames -Seconds ([int]($t + 2)) `
    -GameArgs (@("-UseFixedTimeStep", "-FPS=60") + $Extra) -LogPattern "Map view: building|Combat effects|LogMaterial|Error:|fps"  -Engine $Engine
Write-Output "stills: $($run.Stills.Count) ($($shotNames -join ', '))"
