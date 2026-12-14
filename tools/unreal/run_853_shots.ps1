# #853 evidence: ground that follows the sim's crater depth and rubble spill. Cells are given a demo offset with
# Contention.GroundDemo (the look-dev hook: this view's offsets, not sim state), as the sim's CellDamaged events would give them.
# Usage (PowerShell tool, from the worktree; about 2 min; take the editor lock first, see the lane rules):
#   & tools/unreal/run_853_shots.ps1 -Out D:\Contention\work\853\a
# Shots: before_40 (flat ground), craters_40, craters_90. The craters straddle the tile boundary at x = 512 m (cells 255 | 256)
# so a seam would show. The log lines to read: "Contention.GroundDemo: ... drawn ground at its centre" (units stand there) and
# the fps line.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [string[]]$Extra = @(),
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$craters = "253 259 -100 255 260 -30 256 259 -30 254 261 -100 257 262 -100 250 258 40 251 258 40 252 258 40"
$schedule = @(
    "2=showhud",
    "4=Contention.CameraLook 512 520 -90", "4.2=Contention.CameraHeight 40", "4.4=Contention.CameraPitch -52",
    "8=Shot",
    "9=Contention.GroundDemo $craters",
    "12=Shot",
    "13=Contention.CameraHeight 90",
    "16=Shot"
)
$null = Invoke-ContentionCapture -Out $Out -Name "s853" -Schedule $schedule -ShotNames @("before_40", "craters_40", "craters_90") `
    -Seconds 22 -GameArgs $Extra -LogPattern "fps|hash|GroundDemo|Error" -Engine $Engine
