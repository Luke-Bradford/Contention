# The demo video (#893): renders every shot of tools/unreal/demo_video/shots.json as frames through the #461 launcher (off screen,
# below normal priority, 1920x1080, a fixed 1/30 s step so a re-render gives the same frames), then edits them into one MP4 with
# ffmpeg (demo_video_edit.py): a lower-third caption per shot, short fades, an end card, and a contact sheet.
#
# Each shot is one run of the game on a deterministic battle: the scenario and seed it names, the staging (orders and spawns at
# fixed game seconds) and the camera path in shots.json. The frames of game seconds [start, start + length] are written to
# <Out>\frames\<shot id>\frame_NNNNN.png. Nothing is edited between the sim and the frame: no dropped frames, no retiming. A slow
# motion shot captures at a higher rate (slowmo x 30 fps) and is played at 30, and its caption says so.
#
# The editor lock (Codex shares the editor): every game run takes `Saved\Court\Editor.lock` of the main checkout first (mkdir is
# atomic; waits 60 s while it exists or an UnrealEditor runs, up to 3 hours) and removes it when the run ends, also on failure.
#
# Usage (PowerShell 7, from the repo root):
#   & tools/unreal/run_demo_video.ps1 -Check                        # validate shots.json, print the shot table, run nothing
#   & tools/unreal/run_demo_video.ps1 -Shots 01_aerial,03_wedge     # render these shots only (default: all), then edit what has frames
#   & tools/unreal/run_demo_video.ps1 -EditOnly                     # edit the frames already rendered
#   & tools/unreal/run_demo_video.ps1 -NoEdit                       # render only
# Output: <Out>\contention-map01-demo.mp4, <Out>\contact_sheet.png, <Out>\frames\, <Out>\logs\<shot>.log (hash and fps lines).
# Run it from a worktree whose Content\ is the shared one (CLAUDE.md "Lanes"): the level is /Game/Maps/Battle.
[CmdletBinding()]
param(
    [string]$Out = "D:\Contention\work\893",
    [string]$ShotList = "$PSScriptRoot\demo_video\shots.json",
    [string[]]$Shots = @(),
    [switch]$Check,
    [switch]$EditOnly,
    [switch]$NoEdit,
    [string]$Engine = "D:\UE\5.8",
    [string]$LockDir = "D:\Repos\Contention\Saved\Court\Editor.lock",
    [int]$LockWaitMinutes = 180
)
$ErrorActionPreference = "Stop"
$python = "python"

function Invoke-Plan {
    # Runs demo_video_plan.py and returns its output; a non-zero exit (a bad shot list) stops here, before any run.
    param([string[]]$PlanArgs)
    $lines = & $python "$PSScriptRoot\demo_video_plan.py" @PlanArgs
    if ($LASTEXITCODE -ne 0) { throw "demo_video_plan.py $($PlanArgs -join ' ') failed (exit $LASTEXITCODE)" }
    return $lines
}

$script:LockHeld = $false   # true only between this run's successful claim and its release: it never removes a lock it did not make

function Enter-EditorLock {
    # The shared editor lock (CLAUDE.md, 2026-12-12): one UnrealEditor at a time on this machine. Returns when this run holds it.
    $deadline = (Get-Date).AddMinutes($LockWaitMinutes)
    New-Item -ItemType Directory -Force (Split-Path $LockDir -Parent) | Out-Null
    while ($true) {
        $running = @(Get-Process -Name "UnrealEditor*" -ErrorAction SilentlyContinue)
        if ($running.Count -eq 0) {
            # mkdir without -Force fails when the folder exists: that is the atomic claim.
            try { New-Item -ItemType Directory -Path $LockDir -ErrorAction Stop | Out-Null; $script:LockHeld = $true; return } catch { }
        }
        if ((Get-Date) -gt $deadline) { throw "editor lock $LockDir not free after $LockWaitMinutes minutes" }
        Start-Sleep -Seconds 60
    }
}

function Exit-EditorLock {
    if ($script:LockHeld) {
        $script:LockHeld = $false
        Remove-Item -LiteralPath $LockDir -Force -ErrorAction SilentlyContinue
    }
}

$spec = Get-Content -LiteralPath $ShotList -Raw | ConvertFrom-Json
Invoke-Plan @("check", $ShotList) | ForEach-Object { Write-Host $_ }
if ($Check) { return }
$ids = @($spec.shots | ForEach-Object { $_.id })
foreach ($s in $Shots) { if ($ids -notcontains $s) { throw "no shot '$s' in $ShotList (have: $($ids -join ', '))" } }
$todo = if ($Shots.Count -gt 0) { $ids | Where-Object { $Shots -contains $_ } } else { $ids }

$framesRoot = Join-Path $Out "frames"
$logsDir = Join-Path $Out "logs"
New-Item -ItemType Directory -Force $framesRoot, $logsDir | Out-Null
$ffmpegDir = Get-ChildItem "D:\Contention\tools\ffmpeg" -Directory -ErrorAction SilentlyContinue | Select-Object -First 1
# Checked before the long stage: a missing ffmpeg must not show only after an hour of rendering.
if (-not $NoEdit -and -not $ffmpegDir) { throw "no ffmpeg under D:\Contention\tools\ffmpeg (fetch it through the throttle proxy, see tools/unreal/demo_video_edit.py)" }

if (-not $EditOnly) {
    . "$PSScriptRoot\ContentionCapture.ps1"
    foreach ($id in $todo) {
        if ($id -notmatch '^[A-Za-z0-9_]+$') { throw "shot id '$id' is not [A-Za-z0-9_]+" }   # it becomes a folder name that is emptied below
        $frames = Join-Path $framesRoot $id
        $framesArg = $frames -replace '\\', '/'
        $info = (Invoke-Plan @("shot", $ShotList, $id, $framesArg)) | ConvertFrom-Json
        if (-not $info.schedule -or $info.frames -lt 1 -or $info.seconds -lt 1) { throw "demo_video_plan.py gave no schedule, frames or seconds for shot $id" }
        if (Test-Path -LiteralPath $frames) { Get-ChildItem -LiteralPath $frames -Filter "frame_*.png" | Remove-Item -Force }
        New-Item -ItemType Directory -Force $frames | Out-Null
        Write-Host ("== {0}: {1} frames, {2} s of game time, {3} schedule entries" -f $id, $info.frames, $info.seconds, @($info.schedule).Count)
        Enter-EditorLock
        try {
            $null = Invoke-ContentionCapture -Out $logsDir -Name $id -Schedule @($info.schedule) -Seconds $info.seconds `
                -GameArgs @($info.args) -MaxFps 0 -MaxFrames 100000 -Engine $Engine `
                -LogPattern "Battle view done|hash|Error:|LightRig|CameraTo|CameraTrack|ContentionSeed"
        } finally {
            Exit-EditorLock
        }
        $written = @(Get-ChildItem -LiteralPath $frames -Filter "frame_*.png").Count
        if ($written -lt $info.frames) { throw "shot $id wrote $written frames, the shot list asks for $($info.frames); see $logsDir\$id.log" }
        Write-Host ("   {0}: {1} frames written" -f $id, $written)
    }
}

if (-not $NoEdit) {
    $editArgs = @($ShotList, $framesRoot, $Out)
    if ($Shots.Count -gt 0) { $editArgs += @("--only", ($Shots -join ",")) }
    & $python "$PSScriptRoot\demo_video_edit.py" @editArgs
    if ($LASTEXITCODE -ne 0) { throw "demo_video_edit.py failed (exit $LASTEXITCODE)" }
}
