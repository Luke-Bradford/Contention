# The run-20 building models on the slice map (#683): the farm at 150 m and a street-level frame with the models on and off
# (Contention.BuildingModels 0 redraws the procedural buildings in the same run, so the pairs share light and framing), then one
# village house through the damage states (Contention.BuildingState <index> <state>: the swap from the model to the ruin
# kit's states, same footprint). Off screen through ContentionCapture.ps1 (the #461 launcher), battle map, HUD hidden.
# Usage (PowerShell tool, from the repo root; about 2 min):
#   & tools/unreal/run_buildings_r20_shots.ps1 -Out D:\Contention\work\683\extra
# Shots: farm_150_model, street_model, street_procedural, farm_150_procedural, house1_s0 .. house1_s4 (building index 3 =
# village_house_1, 40 m, pitch -52, looking north).
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [string[]]$Extra = @(),
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$farm = @("Contention.CameraLook 200 385 -90", "Contention.CameraHeight 150", "Contention.CameraPitch -52")
$street = @("Contention.CameraLook 500 490 180", "Contention.CameraHeight 5", "Contention.CameraPitch -8")
$house = @("Contention.CameraLook 489 466 -90", "Contention.CameraHeight 40", "Contention.CameraPitch -52")
$schedule = @("2=showhud")
$t = 50.0
foreach ($c in $farm) { $schedule += "$t=$c"; $t += 0.3 }
$schedule += "56=Shot"
$t = 57.0
foreach ($c in $street) { $schedule += "$t=$c"; $t += 0.3 }
$schedule += "63=Shot", "64=Contention.BuildingModels 0", "67=Shot"
$t = 68.0
foreach ($c in $farm) { $schedule += "$t=$c"; $t += 0.3 }
$schedule += "74=Shot", "75=Contention.BuildingModels 1"
$t = 76.0
foreach ($c in $house) { $schedule += "$t=$c"; $t += 0.3 }
$schedule += "81=Shot"
$at = 82.0
foreach ($s in 1..4) { $schedule += "$at=Contention.BuildingState 3 $s"; $schedule += ("{0}=Shot" -f ($at + 3)); $at += 4 }
$names = @("farm_150_model", "street_model", "street_procedural", "farm_150_procedural", "house1_s0", "house1_s1", "house1_s2", "house1_s3", "house1_s4")
$null = Invoke-ContentionCapture -Out $Out -Name "r20" -Schedule $schedule -ShotNames $names -Seconds 105 -GameArgs $Extra `
    -LogPattern "fps|hash|building|LogMaterial|Error" -Engine $Engine
