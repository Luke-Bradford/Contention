# One mortar mission on a rifle squad halted in the open, filmed at 20 fps from 40 m or 80 m (#1345): what a blast does to men who are
# up, without a firefight that has them flat already.
#
#   & tools/unreal/run_1345_squad.ps1 -Out D:\Contention\work\1345\squad_40 [-Height 80] [-From 25 -To 45]
#
# greybox_01, the slice scenario with no AI, fog off. A guided 120 mm mortar and its target are both ADC: the squad sees the ground it
# stands on, so the round is observed and lands close, and nobody shoots at it first. The camera: tools/unreal/film/mortar_squad_<Height>.json.
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet(40, 80)][int]$Height = 40,
    [ValidateRange(0, 600)][double]$From = 25,
    [ValidateRange(1, 600)][double]$To = 45,
    [ValidateSet(1, 2, 4, 5, 10, 20)][int]$Fps = 20
)
$ErrorActionPreference = "Stop"
# The spawned squads come after the scenario's own: the target first, then the mortar (246 m south: its least range is 200 m).
$scenario = Get-Content "$PSScriptRoot\..\..\data\maps\greybox_01\scenario_slice.json" -Raw | ConvertFrom-Json
$mortar = @($scenario.forces).Count + 1
$commands = @("5=Contention.Order spawn adc_rifle_squad 0 488 446", "5.3=Contention.Order spawn adc_guided_mortar 0 480 200",
    "8=Contention.Order mission $mortar 488 446")
& "$PSScriptRoot\run_film.ps1" -Out $Out -AI none -From $From -To $To -Fps $Fps -Camera "$PSScriptRoot\film\mortar_squad_$Height.json" `
    -Commands $commands -Switches "-ContentionFxRead"
