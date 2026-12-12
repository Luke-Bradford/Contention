# house_yellow captures (#744): the match camera frame, then the game camera at 150, 90 and 40 m centred on house_yellow, through the quiet launcher (#461):
# off-screen, below-normal priority, one named shot list. The same rig and cameras as run_town_edge.ps1 (#735) and the yellow views of #737, so a frame of this
# run sits beside the pass-6 frames of D:\Contention\work\737\final.
#
#   & tools/unreal/run_town_edge_house.ps1 -Out D:\Contention\work\744\shots
param([Parameter(Mandatory = $true)][string]$Out, [string]$Camera = "$PSScriptRoot\town_edge_camera.json", [string]$Engine = "D:\UE\5.8")
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$rig = "Contention.LightRig lowsun sun=90000 pitch=-27 yaw=-125 ev=14.1 angle=6 sky=4 fog=0.03 tintg=0.96 tintb=0.88 fogr=1.0 fogg=0.97 fogb=0.92 aerial=2"
$s = @("1.0=$rig", "2=showhud", "6=Shot")
$names = @("match")
foreach ($h in @(@(150, 11), @(90, 15), @(40, 19))) {
    $s += "$($h[1] - 2.5)=Contention.CameraMatch off"
    $s += "$($h[1] - 2.0)=Contention.CameraLook 28 21 -103"
    $s += "$($h[1] - 1.5)=Contention.CameraGame $($h[0])"
    $s += "$($h[1])=Shot"
    $names += "yellow_$($h[0])m"
}
$run = Invoke-ContentionCapture -Out $Out -Name "town_edge_house" -Schedule $s -Seconds 22 -Level TownEdge -ShotNames $names -MatchCamera $Camera `
    -Scalability 2 -WriteCamera -Engine $Engine -LogPattern "fps|hash|Error|warm-up|LightRig|CameraMatch"
"wall $([math]::Round($run.WallSeconds,1)) s, cpu $([math]::Round($run.CpuSeconds,1)) s, peak $($run.PeakMemoryMB) MB, exit $($run.ExitCode)"
$run.Stills
