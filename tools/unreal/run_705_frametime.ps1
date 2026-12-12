# Frame time (uncapped fps) of the #705 views, same launcher and schedule every run, for before/after tables.
# Usage (PowerShell tool, from the repo root; ~100 s per run):
#   & tools/unreal/run_705_frametime.ps1 -Out D:\Contention\work\705\ft_before                  # level lights, 150 m then 40 m, 3 runs each
#   & tools/unreal/run_705_frametime.ps1 -Out D:\Contention\work\705\ft_after -Rig               # the #705 overcast rig
# -Look "x y yaw" picks the framing (default the village block); -Extra passes game args / ExecCmds (cvar trials).
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [switch]$Rig,
    [string]$Look = "510 520 -90",
    [int[]]$Heights = @(150, 40),
    [ValidateRange(1, 10)][int]$Repeats = 3,
    [string[]]$Extra = @(),
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
foreach ($h in $Heights) {
    $fps = @()
    foreach ($i in 1..$Repeats) {
        $at = @("44=Contention.CameraLook $Look", "44.3=Contention.CameraHeight $h", "44.6=Contention.CameraPitch -52")
        if ($Rig) { $at += "44.9=Contention.LightRig overcast" } else { $at += "44.9=Contention.ExposureLock -2.5" }
        $null = Invoke-ContentionCapture -Out "$Out\h${h}_$i" -Name "ft" -Schedule $at -Seconds 90 -MaxFps 0 -GameArgs $Extra `
            -LogPattern "Battle view done|Error:" -Engine $Engine *> $null
        $line = (Get-Content "$Out\h${h}_$i\ft.log" | Select-String "Battle view done").Line
        if ($line -notmatch "= ([0-9.]+) fps") { throw "no fps line in run $i at $h m" }
        $fps += [double]$Matches[1]
    }
    $s = $fps | Sort-Object
    Write-Output ("{0} m: runs {1}; median {2:N1} fps" -f $h, (($fps | ForEach-Object { "{0:N1}" -f $_ }) -join " / "), $s[[int][math]::Floor($s.Count / 2)])
}
