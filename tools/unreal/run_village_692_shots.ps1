# The extra frames of the village capture set (#692), beside run_village_look_shots.ps1's four fixed cameras: the farm at 150 m,
# the street-level frame of #688, and the two rows of village plots at 40 m (hedges, fences, gardens, paths, sheds). Same off-screen
# launcher, battle map, HUD hidden. -OldTrees draws the dressing's own tree meshes (the BEFORE of the tree change, same run settings).
# Usage (PowerShell tool, from the repo root; about 2 min):   & tools/unreal/run_village_692_shots.ps1 -Out D:\Contention\work\692\after
# Shots: farm_150, street, plots_west_40, plots_east_40.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [switch]$OldTrees,
    [string[]]$Extra = @(),
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
if ($OldTrees) { $Extra += "-ContentionOldTrees" }
$farm = @("Contention.CameraLook 200 385 -90", "Contention.CameraHeight 150", "Contention.CameraPitch -52")
$street = @("Contention.CameraLook 500 490 180", "Contention.CameraHeight 5", "Contention.CameraPitch -8")
$west = @("Contention.CameraLook 462 480 -90", "Contention.CameraHeight 40", "Contention.CameraPitch -52")
$east = @("Contention.CameraLook 560 505 -90", "Contention.CameraHeight 40", "Contention.CameraPitch -52")
$schedule = @("2=showhud")
$t = 50.0
foreach ($c in $farm) { $schedule += "$t=$c"; $t += 0.3 }
$schedule += "56=Shot"
$t = 57.0
foreach ($c in $street) { $schedule += "$t=$c"; $t += 0.3 }
$schedule += "63=Shot"
$t = 64.0
foreach ($c in $west) { $schedule += "$t=$c"; $t += 0.3 }
$schedule += "70=Shot"
$t = 71.0
foreach ($c in $east) { $schedule += "$t=$c"; $t += 0.3 }
$schedule += "77=Shot"
$names = @("farm_150", "street", "plots_west_40", "plots_east_40")
$null = Invoke-ContentionCapture -Out $Out -Name "v692" -Schedule $schedule -ShotNames $names -Seconds 84 -GameArgs $Extra `
    -LogPattern "fps|hash|winter|LogMaterial|Error" -Engine $Engine
