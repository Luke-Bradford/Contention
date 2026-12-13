# The Smoke order on the battle map (#197, docs/design/combat.md 6.8): a rifle section and an MBT are staged on open ground and
# given the order through the paths the mouse and keyboard use (Contention.SmokeArm = key B, Contention.CursorAt = the pointer,
# Contention.Click = the left click), then the views that show the armed preview, the grenade's arc, the growing cloud, the full
# cloud and the debug overlay that must sit inside it.
# Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_smoke_shots.ps1 -Out D:\Contention\work\197\after
#   & tools/unreal/run_smoke_shots.ps1 -Out D:\Contention\work\197\probe -Probe     # no shots: only the log
# Off screen, low priority (ContentionCapture.ps1), on the battle map (the change is about the battle), fixed 1/60 s step.
# Nothing here decides an outcome: the cloud is the sim's (Contention.Debug Smoke 1 draws its cells).
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [switch]$Probe,
    [string[]]$Extra = @(),
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
# Open ground south of the village wall (y 450): the section 22 m from the target point, the MBT beside it.
$tx = 485; $ty = 450
$shotNames = @()
$at = @("50=Contention.Order spawn adc_rifle_squad 0 470 428", "50.1=Contention.Order spawn adc_mbt 0 500 428")
$views = @(
    # The demo scenario's own squads are 0..13: the rifle squad is 14 and the MBT 15 (read "Selection: squads" in the log).
    @{ Name = "card"; Cmds = @("51=Contention.CameraLook 485 436 -90", "51.1=Contention.CameraHeight 40", "51.2=Contention.Select 14 15"); Shot = 52 },
    @{ Name = "armed_preview"; Cmds = @("52.2=Contention.SmokeArm", "52.3=Contention.CursorAt 960 440"); Shot = 53 },
    @{ Name = "arc"; Cmds = @("53.5=Contention.Click 960 440"); Shot = 54.3 },
    @{ Name = "growing"; Cmds = @(); Shot = 55.6 },
    @{ Name = "full"; Cmds = @(); Shot = 60 },
    @{ Name = "overlay"; Cmds = @("60.5=Contention.Debug Smoke 1"); Shot = 61 }
)
foreach ($v in $views) {
    $at += $v.Cmds
    if (-not $Probe) {
        $at += "$($v.Shot)=Shot showui"
        $shotNames += $v.Name
    }
}
$run = Invoke-ContentionCapture -Out $Out -Name "smoke" -Schedule $at -ShotNames $shotNames -Seconds 65 `
    -GameArgs (@("-UseFixedTimeStep", "-FPS=60") + $Extra) `
    -LogPattern "Smoke|smoke|Orders:|Selection:|LogMaterial|Error:" -Engine $Engine
Write-Output "stills: $($run.Stills.Count) ($($shotNames -join ', '))"
