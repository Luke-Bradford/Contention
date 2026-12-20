# A holed upper floor on Codex's village_house_1 model (#1228), without a fight: Contention.SectionDemo 3 1 draws the demo sections
# (three holed, two breached per face, on its first two faces) all on the sim's storey 1, then the game camera looks at the house
# from 40 m on each side. Before #1228 those openings stood on the sim's 3.5 m storey, over the model's 2.84 m one; after it they
# map onto the model's upper window band (ContentionModelStoreys). Off screen, below normal priority (ContentionCapture.ps1, #461).
# Usage (PowerShell tool, from the repo root): & tools/unreal/run_model_storeys_1228.ps1 -Out D:\Contention\work\1228\after
param([Parameter(Mandatory = $true)][string]$Out, [string]$Name = "storeys", [string]$Engine = "D:\UE\5.8")
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
# village_house_1 is building 3 on greybox_01 (map.json order); it spans x 478..498, y 462..470. Yaw -90 looks north (from the
# south), 90 south, 0 east (from the west), 180 west (from the east).
$house1 = "488 466"
$at = @("6=Contention.SectionDemo 3 1")
$names = @()
$t = 9.0
foreach ($view in @(@(-90, "south"), @(90, "north"), @(180, "east"), @(0, "west"))) {
    $at += @("$($t - 2)=Contention.CameraGame 40", "$($t - 1.8)=Contention.CameraLook $house1 $($view[0])", "$t=Shot")
    $names += "house1_storey1_40m_from_$($view[1])"
    $t += 2.5
}
$null = Invoke-ContentionCapture -Out $Out -Name $Name -Schedule $at -ShotNames $names -Seconds ([int][math]::Ceiling($t + 2)) `
    -GameArgs @("-ContentionNoFog") -LogPattern "SectionDemo|Destruction fx|Model storeys|Battle view done|Error:" -Engine $Engine
Get-Content (Join-Path $Out "$Name.log") | Select-String "SectionDemo|Model storeys"
