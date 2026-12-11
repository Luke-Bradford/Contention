# TownEdge captures (#719): the match camera frame, the object-id capture from the same camera, and the game cameras at 40, 90 and 150 m
# over the same site, through the quiet launcher (#461): off-screen, below-normal priority, one named shot list.
#
#   & tools/unreal/run_town_edge.ps1 -Out D:\build\719\r1 [-Camera tools/unreal/town_edge_camera.json] [-Sun 80000] [-SunPitch -36] [-SunYaw -125] [-Ev100 14.2] [-Sky 4.8] [-RigExtra "fog=0.012"]
#
# Shots: match (6 s), game camera 150 m, 90 m, 40 m over the square (11, 15, 19 s), then the match camera again for the id capture
# (which the launcher appends: -IdRegister, flat id colours from the same eye). The light is the #705 low-sun rig: 80,000 lux at 27 degrees (the pitch the target's shadow lengths give), yaw -125: one sun that lights the camera-facing walls the target shows lit (town_edge_tables.SUN: the target's shadow azimuth cannot light them, a known departure, #733), 0.7 degree
# source, sky 1.6 (the grey-card ratio of open to shaded card: 2.54 with this sky, gate 2.5 to 4; 5.8 gave 1.81, #733), fog 0.012, EV100 14.2 fixed, no fill light; the keys are the console's own.
# Judging frames run at the High quality tier (-Scalability 2, light.md section 6).
param([Parameter(Mandatory = $true)][string]$Out, [string]$Camera = "$PSScriptRoot\town_edge_camera.json", [string]$Register = "$PSScriptRoot\town_edge_plan.json",
      [double]$Sun = 80000, [double]$SunPitch = -27, [double]$SunYaw = -125, [double]$Ev100 = 14.2, [double]$Angle = 2.5, [double]$Sky = 1.6, [string]$RigExtra = "fog=0.012", [string[]]$Extra = @(),
      [switch]$MatchOnly, [int]$Scalability = 2, [string]$Engine = "D:\UE\5.8")
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$inv = [cultureinfo]::InvariantCulture
$rig = "Contention.LightRig lowsun sun=$($Sun.ToString($inv)) pitch=$($SunPitch.ToString($inv)) yaw=$($SunYaw.ToString($inv)) ev=$($Ev100.ToString($inv)) angle=$($Angle.ToString($inv)) sky=$($Sky.ToString($inv)) $RigExtra"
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
