# Map 01 ground shots (#883): the same fixed cameras before and after every ground change, off screen, one launch.
# Usage (PowerShell tool, from the repo root; about 2 min; take the editor lock first, see the lanes' rules):
#   & tools/unreal/run_ground_shots.ps1 -Out D:\Contention\work\883\before
#   & tools/unreal/run_ground_shots.ps1 -Out D:\Contention\work\883\ft_before -FrameTime -Repeats 3   # fps, uncapped, 150 m view
# Views (Contention.CameraLook x y yaw, yaw -90 = north up): whole map top-down; village, farm and field belt at the 150 m
# game camera and at 40 m (pitch -52, the 50-55 degree band); a 40 m view across the farm gate and the field edge.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [switch]$FrameTime,
    [ValidateRange(1, 10)][int]$Repeats = 3,
    [string[]]$Extra = @(),
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
if ($FrameTime) {
    $fps = @()
    foreach ($i in 1..$Repeats) {
        $at = @("46=Contention.CameraLook 510 520 -90", "46.3=Contention.CameraHeight 150", "46.6=Contention.CameraPitch -52")
        $null = Invoke-ContentionCapture -Out "$Out\ft_$i" -Name "ft_$i" -Schedule $at -Seconds 90 -MaxFps 0 -GameArgs $Extra `
            -LogPattern "Battle view done|Error:" -Engine $Engine
        $line = (Get-Content "$Out\ft_$i\ft_$i.log" | Select-String "Battle view done").Line
        if ($line -notmatch "= ([0-9.]+) fps") { throw "no fps line in run $i" }
        $fps += [double]$Matches[1]
        Write-Output ("run {0}: {1:N1} fps" -f $i, $fps[-1])
    }
    $s = $fps | Sort-Object
    Write-Output ("median {0:N1} fps of {1} (min {2:N1}, max {3:N1})" -f $s[[int][math]::Floor($s.Count / 2)], $s.Count, $s[0], $s[-1])
    return
}
$schedule = @(
    "2=showhud",
    "50=Contention.CameraLook 512 512 -90", "50.3=Contention.CameraHeight 1100", "50.6=Contention.CameraPitch -90", "56=Shot",
    "57=Contention.CameraLook 510 520 -90", "57.3=Contention.CameraHeight 150", "57.6=Contention.CameraPitch -52", "62=Shot",
    "63=Contention.CameraHeight 40", "67=Shot",
    "68=Contention.CameraLook 200 410 -90", "68.3=Contention.CameraHeight 150", "73=Shot",
    "74=Contention.CameraHeight 40", "78=Shot",
    "79=Contention.CameraLook 380 220 -90", "79.3=Contention.CameraHeight 150", "84=Shot",
    "85=Contention.CameraLook 440 506 -90", "85.3=Contention.CameraHeight 40", "90=Shot"
)
$names = @("map_top", "village_150", "village_40", "farm_150", "farm_40", "fields_150", "gate_40")
$null = Invoke-ContentionCapture -Out $Out -Name "ground" -Schedule $schedule -ShotNames $names -Seconds 95 -GameArgs $Extra `
    -LogPattern "fps|hash|Map view|ground mask|LogMaterial|Error" -Engine $Engine
