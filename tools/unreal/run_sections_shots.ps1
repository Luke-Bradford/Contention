# Destruction B (#616): the building section pieces on the walls, forced (Contention.SectionMark, look-dev: no fight), so the
# scorch (1) and the hole piece (2) can be looked at on every face at the game camera's distances. village_house_1 is building 3
# of data/maps/greybox_01/map.json; its faces are 0 south, 1 east, 2 north, 3 west in file order.
# Usage: & tools/unreal/run_sections_shots.ps1 -Out D:\Contention\work\616\sections
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [string]$Name = "sections",
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$schedule = @(
    "46=Contention.CameraHeight 14", "46.3=Contention.CameraLook 487 456 -90", "48=Shot showui",
    "49=Contention.SectionMark 3 0 1", "49.2=Contention.SectionMark 3 0 2", "50=Contention.SectionMark 3 1 2", "50.2=Contention.SectionMark 3 2 1",
    "52=Shot showui",
    "53=Contention.CameraHeight 40", "53.3=Contention.CameraLook 487 466 -90", "55=Shot showui",
    "56=Contention.CameraHeight 150", "56.3=Contention.CameraLook 487 466 -90", "58=Shot showui"
)
$names = @("before_close", "after_close", "after_40", "after_150")
$null = Invoke-ContentionCapture -Out $Out -Name $Name -Schedule $schedule -ShotNames $names -Seconds 62 `
    -GameArgs @("-ContentionScenario=slice", "-ContentionNoFog") -LogPattern "SectionMark|Map view: building village_house_1|Error:" -Engine $Engine
