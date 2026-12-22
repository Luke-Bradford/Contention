# Film a fight (#1321, ADR-0013): a dense frame sequence of a whole battle for the lead to judge in play, with its sim event log,
# contact sheets and an mp4. One command for any map and scenario:
#
#   & tools/unreal/run_film.ps1 -Out D:\Contention\work\1321\slice                 # the slice battle, AI vs AI, minutes 1-5, auto-director
#   & tools/unreal/run_film.ps1 -Out D:\Contention\work\1321\crossing -Scenario crossing -AI none -From 0 -To 125 `
#       -Camera tools/unreal/film/crossing_lane.json                               # the crossing test, no orders, the camera on the lane
#   ... -Switches -ContentionAdvanceTo=510,500   more game switches (here: every squad ordered to that point on tick 0)
#   ... -Commands '5=Contention.Order spawn adc_rifle_squad 0 488 446'   console commands at game seconds, to stage a fight (#1345)
#   ... -CheckHash        also runs the same battle without the film and checks the sim hashes are the same (the film never drives it)
#   ... -NoShots          the shot effects hidden (Contention.FxShots 0: muzzle flashes, gun smoke, impacts, tracers, muzzle lights)
#                         from the start: the same frames without them, for film_diff.py (#1344)
#
# Output in -Out: frame_NNNNN.png (one per frame, -Fps a sim second, default 5), film.txt (one line per frame: frame, sim tick, sim time,
# camera, the sim events since the frame before; header and end lines start with '#', the end line has the sim hash), sheets\sheet_NN.png
# (4 x 4 frames per 10 s of sim time, with the stretch's events listed under them), film.mp4 (if ffmpeg is found), film.log (the
# game's log), and with -CheckHash nofilm.log.
# If the match ends inside the film, frames go on for 3 s of game time (the sim has stopped; the shot that ended it plays out),
# marked "after the match ended" in film.txt, and the run ends there.
#
# The run: the battle map through the #461 launcher (ContentionCapture.ps1: off screen, below normal priority), -ResX x -ResY (default
# 1280x720), a fixed 1/30 s step (-UseFixedTimeStep -FPS=30) so every run of the same battle steps the same sim ticks, no frame cap
# (the run is as fast as the frames are drawn and saved). The sim runs as in play: -AI both is -ContentionAI=0,1 (both sides played by
# the commander AI; in a scenario with a victory block), none is -ContentionNoAI, enemy is the game's default (the AI plays side 1), 0 or
# 1 names one side. Fog of war is off (both sides drawn) unless -Fog. The HUD is out of the frames unless -Hud.
#
# The camera: -Camera <file.json> is a camera script (timed keys: a point or a squad to follow by force index, height 20-150 m, pitch,
# cut or ease; the format is ContentionFilm::ParseCameraScript in Source/Contention/Public/ContentionFilm.h). Without one the
# auto-director cuts to the most recent notable sim event (a kill, a building damaged, a fire mission landing, a hit that hurt a vehicle,
# a breach) and holds each for 4 s; before the first one it follows the squad nearest the enemy (re-chosen every 4 s).
#
# The editor lock (CLAUDE.md, shared machine): every game run takes Saved\Court\Editor.lock of the main checkout first (found with
# git rev-parse --git-common-dir; -LockDir or CONTENTION_EDITOR_LOCK overrides it; mkdir is atomic; waits 60 s while it exists or an
# UnrealEditor runs, up to -LockWaitMinutes) and removes it when the run ends, also on failure. Only a lock this run made is removed.
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidatePattern('^[A-Za-z0-9_\-]+$')][string]$Map = "greybox_01",
    [ValidatePattern('^[A-Za-z0-9_\-]+$')][string]$Scenario = "slice",
    [ValidateSet("both", "none", "enemy", "0", "1")][string]$AI = "both",
    [ValidateRange(0, 999999999)][long]$Seed = 1,
    [ValidateRange(0, 36000)][double]$From = 60,
    [ValidateRange(1, 36000)][double]$To = 300,
    [ValidateSet(1, 2, 4, 5, 10, 20)][int]$Fps = 5,
    [ValidateRange(320, 3840)][int]$ResX = 1280,
    [ValidateRange(180, 2160)][int]$ResY = 720,
    [string]$Camera = "",
    [switch]$Hud,
    [switch]$Fog,
    [switch]$CheckHash,
    [switch]$NoShots,
    [switch]$NoSheets,
    [string[]]$Switches = @(),
    [string[]]$Commands = @(),
    [string]$Engine = "D:\UE\5.8",
    [string]$LockDir = "",
    [int]$LockWaitMinutes = 180
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
if ($LockDir -eq "") {
    # The shared lock lives in the main checkout (the one every worktree shares: git's common dir is its .git), or where
    # CONTENTION_EDITOR_LOCK says.
    if ($env:CONTENTION_EDITOR_LOCK) { $LockDir = $env:CONTENTION_EDITOR_LOCK }
    else {
        $common = & git -C $PSScriptRoot rev-parse --path-format=absolute --git-common-dir
        if ($LASTEXITCODE -ne 0 -or -not $common) { throw "cannot find the main checkout (git rev-parse --git-common-dir); pass -LockDir or set CONTENTION_EDITOR_LOCK" }
        $LockDir = Join-Path (Split-Path ($common.Trim() -replace '/', '\') -Parent) "Saved\Court\Editor.lock"
    }
}

if ($To -le $From) { throw "-To ($To) must be after -From ($From)" }
New-Item -ItemType Directory -Force $Out | Out-Null
$Out = (Resolve-Path $Out).Path
# Paths reach the game on its command line, which splits on spaces: letters, digits and \ / : . _ - only.
$safe = '^[A-Za-z0-9_:/\\.\-]+$'
if ($Out -notmatch $safe) { throw "-Out '$Out' has a space or another character that cannot go on the game's command line" }
$gameArgs = @("-UseFixedTimeStep", "-FPS=30", "-ContentionMap=$Map", "-ContentionScenario=$Scenario", "-ContentionSeed=$Seed")
switch ($AI) {
    "both" { $gameArgs += "-ContentionAI=0,1" }
    "none" { $gameArgs += "-ContentionNoAI" }
    "0" { $gameArgs += "-ContentionAI=0" }
    "1" { $gameArgs += "-ContentionAI=1" }
}
if (-not $Fog) { $gameArgs += "-ContentionNoFog" }
# More game switches (staging such as -ContentionAdvanceTo=510,500, which orders every squad there on tick 0): one -Contention
# switch each, no spaces or quotes; the -CheckHash run gets them too.
foreach ($sw in $Switches) {
    if ($sw -notmatch '^-Contention[A-Za-z]+(=[A-Za-z0-9_.,:/\-]+)?$') { throw "-Switches '$sw': want -Contention<Switch>[=value] (letters, digits and _ . , : / - in the value)" }
    if ($sw -match '^-ContentionFilm') { throw "-Switches '$sw': the film's own switches come from this script's parameters" }
    $gameArgs += $sw
}
$inv = [cultureinfo]::InvariantCulture
$filmArgs = @("-ContentionFilm=$($Out -replace '\\', '/')", ("-ContentionFilmFrom={0}" -f $From.ToString($inv)),
    ("-ContentionFilmTo={0}" -f $To.ToString($inv)), "-ContentionFilmFps=$Fps")
if ($Camera -ne "") {
    if (-not (Test-Path -LiteralPath $Camera)) { throw "-Camera $Camera does not exist" }
    $cameraPath = (Resolve-Path -LiteralPath $Camera).Path
    if ($cameraPath -notmatch $safe) { throw "-Camera resolves to '$cameraPath', which cannot go on the game's command line" }
    $filmArgs += "-ContentionFilmCamera=$($cameraPath -replace '\\', '/')"
}
if ($Hud) { $filmArgs += "-ContentionFilmHud" }
# The HUD starts shown; `showhud` turns it off so a frame is the scene alone (as the demo video's shots, #893).
# @(...) around the if: a one-item array from an if comes back a string, and += would then glue commands together.
$schedule = @(if ($Hud) { "0.5=stat none" } else { "0.5=showhud" })
foreach ($c in $Commands) {
    # Each is one "<game seconds>=<console command>" of the -ContentionAt list, which splits on ';' and is quoted on the command line.
    if ($c -notmatch '^\d+(\.\d+)?=Contention\.[A-Za-z]+( [A-Za-z0-9_.\-]+)*$') { throw "-Commands '$c': want <game seconds>=Contention.<Command> [arguments] (letters, digits and _ . - in an argument)" }
    $schedule += $c
}
if ($NoShots) { $schedule += "0.6=Contention.FxShots 0" }
# Game seconds of the run: through To, the 3 s tail if the match ends just before To (ContentionFilm.h MatchTailSeconds),
# and a moment more so the last frame is written and the end line logged. The game quits early once the film is done.
$seconds = [int][math]::Ceiling($To) + 3 + 2
$pattern = "Film|Battle end|Battle tick|Battle started|Match ended|Battle view done|LogContention: Error"

$script:LockHeld = $false
function Enter-EditorLock {
    $deadline = (Get-Date).AddMinutes($LockWaitMinutes)
    New-Item -ItemType Directory -Force (Split-Path $LockDir -Parent) | Out-Null
    while ($true) {
        if (@(Get-Process -Name "UnrealEditor*" -ErrorAction SilentlyContinue).Count -eq 0) {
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
function Invoke-Battle([string]$Name, [string[]]$Extra) {
    Enter-EditorLock
    try {
        return Invoke-ContentionCapture -Out $Out -Name $Name -Schedule $schedule -Seconds $seconds -GameArgs ($gameArgs + $Extra) `
            -MaxFps 0 -ResX $ResX -ResY $ResY -Engine $Engine -LogPattern $pattern
    } finally {
        Exit-EditorLock
    }
}
function Get-Hashes([string]$Log) {
    # "tick -> hash" from the "Battle tick N hash H" lines (every sim minute) and the "Battle end: tick N hash H" line.
    $hashes = [ordered]@{}   # not $map: PowerShell names are case-insensitive and -Map is a parameter
    foreach ($line in (Get-Content -LiteralPath $Log)) {
        if ($line -match 'Battle (?:tick|end: tick) (?<tick>\d+) hash (?<hash>[0-9a-f]{16})') { $hashes[$Matches.tick] = $Matches.hash }
    }
    return $hashes
}

# A new film replaces the old one in this folder.
Get-ChildItem -LiteralPath $Out -Filter "frame_*.png" -ErrorAction SilentlyContinue | Remove-Item -Force
Remove-Item -LiteralPath (Join-Path $Out "film.txt"), (Join-Path $Out "film.mp4") -ErrorAction SilentlyContinue

Write-Host ("== film: {0} / {1}, AI {2}, seed {3}, {4}-{5} s at {6} fps, {7}x{8}, camera {9}" -f $Map, $Scenario, $AI, $Seed, $From, $To,
    $Fps, $ResX, $ResY, $(if ($Camera) { $Camera } else { "auto-director" }))
$run = Invoke-Battle "film" $filmArgs
$filmTxt = Join-Path $Out "film.txt"
if (-not (Test-Path -LiteralPath $filmTxt)) {
    # A bad film switch or camera script: the game logs why and quits at once (its exit code can still be 0).
    $why = Select-String -LiteralPath $run.Log -Pattern 'LogContention: Error: Film: (?<why>.*)$' | Select-Object -Last 1
    throw "the game wrote no film.txt in $Out$(if ($why) { ": $($why.Matches[0].Groups['why'].Value)" }); see $($run.Log)"
}
# A scheduled command the console did not know (a typo, or two glued together) would leave a film that looks fine (#1344).
$bad = Select-String -LiteralPath $run.Log -Pattern "Command not recognized" | Select-Object -First 1
if ($bad) { throw "a scheduled command was not run: $($bad.Line); see $($run.Log)" }
$lines = @(Get-Content -LiteralPath $filmTxt | Where-Object { $_ -notmatch '^#' -and $_.Trim() -ne "" })
$frames = @(Get-ChildItem -LiteralPath $Out -Filter "frame_*.png")
$endLine = Get-Content -LiteralPath $filmTxt | Where-Object { $_ -match '^# end' } | Select-Object -Last 1
if ($frames.Count -ne $lines.Count) { throw "film.txt lists $($lines.Count) frames but $($frames.Count) frame_*.png were written; see $($run.Log)" }
if (-not $endLine) { throw "film.txt has no end line (the film did not finish); see $($run.Log)" }
Write-Host $endLine
Write-Host ("cost: {0} frames in {1:n0} s wall ({2:n2} s a frame), {3:n0} s CPU, peak memory {4:n0} MB" -f $frames.Count, $run.WallSeconds,
    ($run.WallSeconds / [math]::Max(1, $frames.Count)), $run.CpuSeconds, $run.PeakMemoryMB)

if ($CheckHash) {
    # The same battle without the film: the sim must step to the same states (the film reads the sim, never drives it).
    $plain = Invoke-Battle "nofilm" @()
    $a = Get-Hashes $run.Log
    $b = Get-Hashes $plain.Log
    $common = @($a.Keys | Where-Object { $b.Contains($_) })
    if ($common.Count -eq 0) { throw "no sim tick has a hash in both runs; see $($run.Log) and $($plain.Log)" }
    $diff = @($common | Where-Object { $a[$_] -ne $b[$_] })
    foreach ($t in $common) { Write-Host ("  tick {0}: film {1}, without {2}{3}" -f $t, $a[$t], $b[$t], $(if ($a[$t] -ne $b[$t]) { "  DIFFERENT" } else { "" })) }
    if ($diff.Count -gt 0) { throw "the film changed the sim: hashes differ at ticks $($diff -join ', ')" }
    Write-Host "hash check: the same at $($common.Count) ticks with and without the film"
}

if (-not $NoSheets) {
    & python "$PSScriptRoot\film_sheets.py" $Out
    if ($LASTEXITCODE -ne 0) { throw "film_sheets.py failed (exit $LASTEXITCODE)" }
}
