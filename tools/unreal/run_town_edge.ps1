# TownEdge captures (#719): the match camera frame, the object-id capture from the same camera, and the game cameras at 40, 90 and 150 m
# over the same site, through the quiet launcher (#461): off-screen, below-normal priority, one named shot list.
#
#   & tools/unreal/run_town_edge.ps1 -Out D:\Contention\work\719\r1 [-Camera tools/unreal/town_edge_camera.json] [-Sun 80000] [-SunPitch -36] [-SunYaw -125] [-Ev100 14.2] [-Sky 4.8] [-RigExtra "fog=0.012"]
#
# Shots: match (6 s), game camera 150 m, 90 m, 40 m over the square (11, 15, 19 s), then the match camera again for the id capture
# (which the launcher appends: -IdRegister, flat id colours from the same eye).
# Light (#735, #748): the rig is town_edge_tables.py's SUN and LIGHT, printed by town_edge_rig.py as the console's own `Contention.LightRig lowsun key=number ...` line
# (one source: the level's saved rig, every capture and the card meter read the same table). -Rig replaces the line for a tuning run, e.g.
# -Rig (python tools/unreal/town_edge_rig.py <key>=<number>). The target's lit-to-shaded ratios and the game's: tools/unreal/town_edge_ratios.py.
# Judging frames run at the High quality tier (-Scalability 2, light.md section 6).
param([Parameter(Mandatory = $true)][string]$Out, [string]$Camera = "", [string]$Register = "",
      [string]$Rig = "", [string[]]$Extra = @(),
      [switch]$MatchOnly, [int]$Scalability = 2, [string]$Engine = "D:\UE\5.8")
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
if ($Camera -eq "") { $Camera = "$PSScriptRoot\town_edge_camera.json" }      # not in the param block: $PSScriptRoot is empty there when the script is started with -File
if ($Register -eq "") { $Register = "$PSScriptRoot\town_edge_plan.json" }
$rig = if ($Rig -ne "") { $Rig } else { (python "$PSScriptRoot\town_edge_rig.py") }
if ($LASTEXITCODE -ne 0 -or $rig -notmatch '^Contention\.LightRig lowsun ') { throw "town_edge_rig.py gave no rig line (exit $LASTEXITCODE): '$rig'" }
$cam = ((Resolve-Path $Camera).Path) -replace '\\', '/'
$s = @("1.0=$rig", "2=showhud")
$names = @("match")
$s += "6=Shot"
if (-not $MatchOnly) {
    # the game camera at three heights over the middle of the square (sim metres) looking up the avenue, as the zoom bands pitch it
    foreach ($h in @(@(150, 11), @(90, 15), @(40, 19))) {
        $s += "$($h[1] - 2.5)=Contention.CameraMatch off"
        $s += "$($h[1] - 2.0)=Contention.CameraLook 42 72 -103"
        $s += "$($h[1] - 1.5)=Contention.CameraGame $($h[0])"
        $s += "$($h[1])=Shot"
        $names += "game_$($h[0])m"
    }
    $s += "21=Contention.CameraMatch file $cam"
}
$run = Invoke-ContentionCapture -Out $Out -Name "town_edge" -Schedule $s -Seconds 26 -Level TownEdge -ShotNames $names -MatchCamera $Camera `
    -Scalability $Scalability -WriteCamera -IdRegister $Register -GameArgs $Extra -Engine $Engine -LogPattern "fps|hash|Error|warm-up|LightRig|CameraMatch|IdCapture"
"wall $([math]::Round($run.WallSeconds,1)) s, cpu $([math]::Round($run.CpuSeconds,1)) s, peak $($run.PeakMemoryMB) MB, exit $($run.ExitCode)"
$run.Stills
