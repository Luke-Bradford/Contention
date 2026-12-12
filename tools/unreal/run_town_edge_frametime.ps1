# Frame time of TownEdge (#719): the match camera and the game camera at 150 m, each held for 20 s with the frame cap off, quiet launcher.
#   & tools/unreal/run_town_edge_frametime.ps1 -Out D:\Contention\work\719\frametime
# The launcher's log line "Battle view done: N frames in S s wall clock = F fps" is the number (it includes the first seconds of warm-up).
param([Parameter(Mandatory = $true)][string]$Out, [string]$Camera = "$PSScriptRoot\town_edge_camera.json", [string]$Engine = "D:\UE\5.8")
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$rigLine = (python "$PSScriptRoot\town_edge_rig.py")   # the scene's rig, one source (#748)
if ($LASTEXITCODE -ne 0 -or $rigLine -notmatch '^Contention\.LightRig lowsun ') { throw "town_edge_rig.py gave no rig line (exit $LASTEXITCODE): '$rigLine'" }
$rig = "1.0=" + $rigLine
foreach ($view in @("match", "game150")) {
    $s = @($rig, "2=showhud")
    if ($view -eq "game150") { $s += @("1.4=Contention.CameraLook 42 72 -103", "1.6=Contention.CameraGame 150") }
    $run = Invoke-ContentionCapture -Out "$Out\$view" -Name "frametime_$view" -Schedule $s -Seconds 22 -Level TownEdge -MaxFps 0 -Scalability 2 `
        -MatchCamera $(if ($view -eq "match") { $Camera } else { "" }) -Engine $Engine -LogPattern "Battle view done"
    "$view : " + ((Get-Content $run.Log | Select-String "Battle view done" | ForEach-Object { $_.Line }) -join " ")
}
