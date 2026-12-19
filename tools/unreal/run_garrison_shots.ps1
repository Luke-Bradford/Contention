# Garrison order, men at their windows, card labels, toasts, roof badge and the enemy marker on the slice map (#228,
# docs/design/buildings.md 13). A rifle squad of player 0 is spawned south of village_house_1 (building 3) and sent in; an
# enemy rifle squad of player 1 is spawned and sent into village_church (building 5) with Contention.Order garrison (look-dev:
# the server has no AI to do it). Views at 150 m and 40 m while entering, once garrisoned, leaving, and the church with fog on (the
# enemy marker shows only for a spotted man) and off. Slice scenario, off screen, below normal priority, 60 fps cap
# (ContentionCapture.ps1, #461).
# -Building farmhouse (#708) sends the squad into the farmhouse (building 0) instead, to check the men at a second model's
# windows; the views and the church shots are the same.
# Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_garrison_shots.ps1 -Out D:\Contention\work\228\a [-Name garrison] [-Building village_house_1|farmhouse]
# The game log (<Name>.log in -Out) has "Orders: squads ... garrison ... at <pace> pace" and "Garrison: squad N is in building B"
# lines with their ticks. On a building drawn by a model with window sockets, every change of the men inside logs
# "Garrison windows: building B (SM_...): N men at U of P panes (F free), S sharing" (#1202: S stays 0 while F > 0 as men come in).
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [string]$Name = "garrison",
    [ValidateSet("village_house_1", "farmhouse")][string]$Building = "village_house_1",
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$X = 487; $Y = 466      # village_house_1, building 3
if ($Building -eq "farmhouse") { $X = 184; $Y = 402 }   # farmhouse, building 0 (its polygon's centre, the house's south wall at 400)
$CX = 480; $CY = 528    # village_church, building 5
$scenario = Get-Content (Join-Path $PSScriptRoot "..\..\data\maps\greybox_01\scenario_slice.json") -Raw | ConvertFrom-Json
$rifle = @($scenario.forces).Count   # the first spawned squad: after the scenario's own
$enemy = $rifle + 1
$at = @("5=Contention.Order spawn adc_rifle_squad 0 $X $($Y - 14)", "5.3=Contention.Order spawn edp_rifle_squad 1 $CX $($CY - 20)",
    "20=Contention.Select $rifle", "20.5=Contention.Garrison $X $Y", "20.8=Contention.Order garrison $enemy $CX $CY",
    "21=Contention.CameraPreset rts150", "21.3=Contention.CameraLook $X $Y -90", "21.6=Contention.CursorAt 100 100")
$names = @()
$t = 24.0
$shot = {
    param($cmds, $name)
    foreach ($c in $cmds) { $script:at += "$($script:t)=$c"; $script:t += 0.3 }
    $script:t += 1.0
    $script:at += "$($script:t)=Shot showui"
    $script:names += $name
    $script:t += 1.0
}
& $shot @() "entering_150m"
& $shot @("Contention.CameraPreset off", "Contention.CameraHeight 40", "Contention.CameraPitch -48") "entering_40m"
$t = 34.6    # the entered toast lasts 6 s (ToastSeconds); the squad was all in at about 33.7 s in the first run
& $shot @() "toast_entered_40m"
$t = 38.0
& $shot @("Contention.CameraPreset off", "Contention.CameraHeight 40", "Contention.CameraPitch -48") "garrisoned_40m"
& $shot @("Contention.CameraLook $X $Y 90", "Contention.CameraPitch -30") "garrisoned_40m_from_north"
& $shot @("Contention.CameraPreset rts150", "Contention.CameraLook $X $Y 90") "garrisoned_150m_from_north"
& $shot @("Contention.CameraPreset off", "Contention.CameraHeight 40", "Contention.CameraPitch -48", "Contention.CameraLook $X $Y -90",
    "Contention.Select $rifle", "Contention.Move $X $($Y - 30)") "exiting_40m"
& $shot @("Contention.CameraPreset rts150", "Contention.CameraLook $CX $CY 90") "enemy_church_150m"
& $shot @("Contention.Fog 1") "enemy_church_fog_150m"
$null = Invoke-ContentionCapture -Out $Out -Name $Name -Schedule $at -ShotNames $names -Seconds ([int]($t + 3)) `
    -GameArgs @("-ContentionScenario=slice", "-ContentionNoFog") -LogPattern "Orders|Garrison|Building|Error:|fps" -Engine $Engine
