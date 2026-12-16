# Soldiers use cover (#908): a rifle squad halting at the east-field wall (hold_wall, y 440) with an enemy MG team in
# contact to the north, so its men go down behind the wall (sim cover state: World::soldierCoverRank, squadCoverThreat).
# Through the #461 launcher (off screen, below normal priority, 60 fps cap), on the battle map (the cover cells are map data).
# Usage (PowerShell tool, from the repo root; take the editor lock first):
#   & tools/unreal/run_cover_shots.ps1 -Out D:\Contention\work\908\a [-Seconds 100]
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [int]$Seconds = 100,
    [string]$Engine = "D:\UE\5.8",
    # "<game seconds>|<camera height m>|<name>|<look x>|<look y>"
    [string[]]$Views = @("45|30|wall_30|620|434", "60|30|wall_30b|620|434", "75|30|wall_30c|620|434", "90|60|wall_60|620|434")
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

$schedule = @(
    "4=Contention.Order spawn edp_mg_team 1 620 760",
    "5=Contention.Select 0",
    "5.6=Contention.Move 620 428"
)
$names = @()
foreach ($v in $Views) {
    $t, $h, $n, $x, $y = $v -split '\|'
    $schedule += @(("{0}=Contention.CameraLook {1} {2} -90" -f ([double]$t - 1.4), $x, $y),
        ("{0}=Contention.CameraGame {1}" -f ([double]$t - 1.2), $h), "$t=Shot showui")
    $names += $n
}
$null = Invoke-ContentionCapture -Out $Out -Name "cover" -Schedule $schedule -ShotNames $names -Seconds $Seconds `
    -GameArgs @("-ContentionMap=greybox_01", "-ContentionScenario=hold_wall") -LogPattern "Drill|Toast|Orders|Error:|fps|hash" -Engine $Engine
