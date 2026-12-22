# A battle's first HE rounds on grass and on the road, filmed at 20 fps from 40 m (#1382): anything a blast lays on the ground (the
# scorch decal, the crater) must be ready to draw the first time it is drawn, in the frame the round lands.
#
#   & tools/unreal/run_1382_first_rounds.ps1 -Out D:\Contention\work\1382\grass [-First road] [-From 25 -To 60]
#
# greybox_01, the slice scenario with no AI, fog off. Two guided 120 mm mortars, one per target, and a rifle squad 24 m off that sees
# both; all ADC, so nobody shoots. -First is the ground the battle's first round lands on: the other one lands 0.3 s later.
# film.txt has the frame of each "fire mission impact". The camera: tools/unreal/film/first_rounds_40.json.
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("grass", "road")][string]$First = "grass",
    [ValidateRange(0, 600)][double]$From = 25,
    [ValidateRange(1, 600)][double]$To = 60
)
$ErrorActionPreference = "Stop"
# The spawned squads come after the scenario's own: the observers, then the two mortars (their least range is 200 m).
$scenario = Get-Content "$PSScriptRoot\..\..\data\maps\greybox_01\scenario_slice.json" -Raw | ConvertFrom-Json
$mortar = @($scenario.forces).Count + 1
$targets = if ($First -eq "grass") { @("488 446", "511 446") } else { @("511 446", "488 446") }
$commands = @("5=Contention.Order spawn adc_rifle_squad 0 498 424", "5.3=Contention.Order spawn adc_guided_mortar 0 480 200",
    "5.6=Contention.Order spawn adc_guided_mortar 0 490 200", "8=Contention.Order mission $mortar $($targets[0])",
    "12=Contention.Order mission $($mortar + 1) $($targets[1])")
& "$PSScriptRoot\run_film.ps1" -Out $Out -AI none -From $From -To $To -Fps 20 -Camera "$PSScriptRoot\film\first_rounds_40.json" `
    -Commands $commands
