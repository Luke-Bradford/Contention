# The Breach order on the battle map (#450, docs/design/engineers.md 13): an engineer section is staged and orders given
# through the same paths the mouse uses (Contention.BreachArm = key N, Contention.Click = the left click, whose pixel goes
# through the cursor ray), then the views that show the card, the charge prop and its countdown, the blast and the gap.
# Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_breach_shots.ps1 -Out D:\Contention\work\450\after -Scene wall            # a wall of the village (y 450)
#   & tools/unreal/run_breach_shots.ps1 -Out D:\Contention\work\450\after -Scene hedge           # a hedge line (y 300)
#   & tools/unreal/run_breach_shots.ps1 -Out D:\Contention\work\450\probe -Scene wall -Probe     # no shots: only the log, for the times
# Off screen, low priority, 60 fps cap (ContentionCapture.ps1), on the battle map (the change is about the battle), with a
# fixed 1/60 s step so the staged run plays the same way each time.
#
# Nothing here decides an outcome: when the charge is set and goes off is the sim's (the log lines "Breach: squad .. set a
# charge" and "opened a gap" give the ticks). A change to the sim or the data moves them: run -Probe, read the game times,
# and put them in the view lists below. The cursor's own hover (BREACH / NO, the facade cell) needs a mouse and is not
# captured here; its words and cells are unit-tested (Contention.Breach.*).
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("wall", "hedge")][string]$Scene = "wall",
    [switch]$Probe,
    [string[]]$Extra = @(),
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
if ($Scene -eq "wall") {
    # wall_village_sw: x 470..500 at y 450; the section stands 14 m south of it (the standoff is 20 m).
    $wx = 485; $wy = 450; $sx = 485; $sy = 436; $unit = "adc_combat_engineers"
} else {
    # hedge_s_east: x 530..725 at y 300; the section stands 14 m south of it.
    $wx = 600; $wy = 300; $sx = 600; $sy = 286; $unit = "adc_combat_engineers"
}
$shotNames = @()
$at = @("50=Contention.Order spawn $unit 0 $sx $sy")
$views = @(
    # The wall scene's times from -Probe on this branch (game seconds): order 52.85, charge set 74.8, blast 89.8.
    # The section's squad is read from the log ("Selection: squads [N]"); the demo scenario's own squads are 0..13: it is 14.
    @{ Name = "card"; Cmds = @("51=Contention.CameraLook $sx $($sy + 4) -90", "51.1=Contention.CameraHeight 28", "51.2=Contention.Select 14"); Shot = 52 },
    @{ Name = "armed_order"; Cmds = @("52.5=Contention.CameraLook $wx $wy -90", "52.6=Contention.CameraHeight 24", "52.7=Contention.BreachArm", "52.8=Contention.Click 960 540"); Shot = 54 },
    @{ Name = "placing"; Cmds = @(); Shot = 66 },
    @{ Name = "charge_countdown"; Cmds = @(); Shot = 82 },
    @{ Name = "blast"; Cmds = @(); Shot = 90.1 },
    @{ Name = "gap"; Cmds = @("91=Contention.CameraHeight 18"); Shot = 93 },
    @{ Name = "gap_debug"; Cmds = @("93.5=Contention.Overlay grid"); Shot = 94.5 }
)
foreach ($v in $views) {
    $at += $v.Cmds
    if (-not $Probe) {
        $at += "$($v.Shot)=Shot showui"
        $shotNames += $v.Name
    }
}
$run = Invoke-ContentionCapture -Out $Out -Name "breach_$Scene" -Schedule $at -ShotNames $shotNames -Seconds 100 `
    -GameArgs (@("-UseFixedTimeStep", "-FPS=60") + $Extra) `
    -LogPattern "Breach|Orders:|Selection:|Combat effects|Map view: .* breach|LogMaterial|Error:" -Engine $Engine
Write-Output "stills: $($run.Stills.Count) ($($shotNames -join ', '))"
