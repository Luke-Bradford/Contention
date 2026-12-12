# The slice map's village look shots (#665): four fixed cameras on map 01's village block, kept in this one script so
# every later run (before, after, any tuning trial) uses the same views. Off screen, BelowNormal, 60 fps cap
# (ContentionCapture.ps1), the battle map with the village's buildings as they stand.
# Usage (PowerShell tool, from the repo root; about 2 min):
#   & tools/unreal/run_village_look_shots.ps1 -Out D:\Contention\work\665\after
#   & tools/unreal/run_village_look_shots.ps1 -Out D:\Contention\work\665\ft -FrameTime -Repeats 3   # fps, uncapped, 150 m view
# Views (Contention.CameraLook 510 520, yaw -90 = north up; pitch -52, in the 50-55 degree band of the issue):
#   overcast_150   150 m, the level's own overcast light         overcast_40   40 m, same
#   lowsun_40      40 m, Contention.LookSun lowsun (35 degrees)   lowsun_150    150 m, same
# The light switch is made mid-run (framing is not repeatable between launches, light is), and the sky light is given
# 6 s to recapture before the first low-sun shot. The HUD is hidden (showhud) so the pictures are scene only.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [switch]$FrameTime,
    [ValidateRange(1, 10)][int]$Repeats = 3,
    [string[]]$Extra = @(),
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$look = "510 520 -90"
if ($FrameTime) {
    # Same schedule every run: camera placed at 46 s, the fps line of "Battle view done" covers the whole run.
    $fps = @()
    foreach ($i in 1..$Repeats) {
        $at = @("46=Contention.CameraLook $look", "46.3=Contention.CameraHeight 150", "46.6=Contention.CameraPitch -52")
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
    "50=Contention.CameraLook $look", "50.3=Contention.CameraHeight 150", "50.6=Contention.CameraPitch -52", "56=Shot",
    "57=Contention.CameraHeight 40", "62=Shot",
    "63=Contention.LookSun lowsun", "70=Shot",
    "71=Contention.CameraHeight 150", "76=Shot"
)
$names = @("overcast_150", "overcast_40", "lowsun_40", "lowsun_150")
$null = Invoke-ContentionCapture -Out $Out -Name "village" -Schedule $schedule -ShotNames $names -Seconds 80 -GameArgs $Extra `
    -LogPattern "fps|hash|Map view|LookSun|LogMaterial|Error" -Engine $Engine
