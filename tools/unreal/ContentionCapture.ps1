# The one launcher for unattended capture runs (#461). Every run_*_shots.ps1 dot-sources this file and calls
# Invoke-ContentionCapture, so the way the game is started for screenshots is written once:
#   . "$PSScriptRoot\ContentionCapture.ps1"
#   $run = Invoke-ContentionCapture -Out D:\build\461\x -Name lineup -Schedule @("20=Contention.LookDev 0 0", "26=Shot showui") `
#       -Seconds 28 -LookDev -ShotNames @("lineup_20m")
#
# How a capture run starts (PO direction 2026-12-08: the engine must not open on the home server's desktop or load it):
#   -RenderOffScreen -unattended -nosplash -nosound   no window, no dialogs, no splash, no audio device
#   BelowNormal priority                                 the game, and the shader workers it starts, give way to anything else
#   t.MaxFPS <MaxFps> (default 60)                       a still needs no more; uncapped, an empty level spins a core and the GPU
# -OnScreen starts it the old way instead (a visible 1920x1080 window, normal priority, no frame cap): only to compare a
# run against the old behaviour, or when a window itself is under test.
#
# Which level:
#   default    /Game/Maps/Battle with -ContentionBattle: add -ContentionMap= / -ContentionScenario= through -GameArgs.
#              Use it only when the change is about the battle (map, dressing, fights, HUD over a battle).
#   -LookDev   /Game/Maps/LookDev (setup_lookdev_map.py) with the empty sim world `lookdev`: a flat grey pad with a 1 m /
#              10 m grid under the battle map's lighting. Model, pose and material checks go here: `Contention.LookDev 0 0`
#              stands every unit model on the pad. No map, no dressing, no forces to load.
#
# Shots are the `Shot` / `Shot showui` entries of -Schedule (the -ContentionAt list: "<game seconds>=<console command>").
# They land in Saved/Screenshots/WindowsEditor; the ones this run wrote are copied to -Out in order as
# <Name>_<nn>[_<shot name>].png (-ShotNames, one per shot, names each view), with the game log as <Name>.log.
# A run is a named list of views decided beforehand, not a tour: more than -MaxFrames (default 40) stills and burst
# frames in one schedule is refused. Raise it in the calling script, with the reason, when a proof needs more.
#
# Returns an object: Stills (the copied files), Sources (the screenshots as the game wrote them), Start, WallSeconds,
# CpuSeconds and PeakMemoryMB (the game process: wall time, CPU time, peak working set), ExitCode, Log.

function Invoke-ContentionCapture {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)][string]$Out,
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][string[]]$Schedule,
        [Parameter(Mandatory = $true)][int]$Seconds,
        [switch]$LookDev,
        [string[]]$GameArgs = @(),
        [string[]]$ShotNames = @(),
        [int]$MaxFps = 60,       # 0: no cap (measuring the real frame rate)
        [int]$MaxFrames = 40,
        [switch]$OnScreen,
        [string]$LogPattern = "fps|hash|Error",
        [string]$Engine = "D:\UE\5.8"
    )
    $ErrorActionPreference = "Stop"
    $repo = (Resolve-Path "$PSScriptRoot\..\..").Path

    # The frame budget: stills plus burst frames asked for by the schedule.
    $frames = 0
    foreach ($entry in $Schedule) {
        if ($entry -match '=\s*Shot(\s|$)') { $frames++ }
        elseif ($entry -match '=\s*Contention\.CaptureBurst\s+(\d+)') { $frames += [int]$Matches[1] }
    }
    if ($frames -gt $MaxFrames) {
        throw "capture '$Name' asks for $frames frames, over the budget of $MaxFrames (-MaxFrames): shoot a named list of views, not a tour (#461)"
    }
    if ($ShotNames.Count -gt 0 -and ($Schedule | Where-Object { $_ -match '=\s*Shot(\s|$)' }).Count -ne $ShotNames.Count) {
        throw "capture '$Name': -ShotNames has $($ShotNames.Count) names for $(($Schedule | Where-Object { $_ -match '=\s*Shot(\s|$)' }).Count) Shot entries"
    }

    $map = if ($LookDev) { "/Game/Maps/LookDev" } else { "/Game/Maps/Battle" }
    $launch = @("`"$repo\Contention.uproject`"", $map, "-game", "-windowed", "-ResX=1920", "-ResY=1080", "-ContentionBattle",
        "-ContentionSeconds=$Seconds", "-ContentionAt=`"$($Schedule -join ';')`"", "-log")
    if ($LookDev) { $launch += "-ContentionMap=lookdev" }
    if (-not $OnScreen) {
        $launch += @("-RenderOffScreen", "-unattended", "-nosplash", "-nosound")
        if ($MaxFps -gt 0) { $launch += "-ExecCmds=`"t.MaxFPS $MaxFps`"" }
    }
    $launch += $GameArgs

    New-Item -ItemType Directory -Force $Out | Out-Null
    $stillDir = Join-Path $repo "Saved\Screenshots\WindowsEditor"
    $start = Get-Date
    $game = Start-Process -PassThru -FilePath "$Engine\Engine\Binaries\Win64\UnrealEditor.exe" -ArgumentList $launch
    if (-not $OnScreen) {
        # Child processes of a BelowNormal process start BelowNormal too (the shader compile workers).
        try { $game.PriorityClass = [System.Diagnostics.ProcessPriorityClass]::BelowNormal } catch { Write-Warning "priority not set: $_" }
    }
    # Wait for the game itself only (-Wait would also wait for helper processes it leaves running), sampling its memory:
    # the counters cannot be read once it has exited.
    $peak = 0L
    $cpu = 0.0
    while (-not $game.WaitForExit(1000)) {
        try {
            $game.Refresh()
            $peak = [math]::Max($peak, $game.PeakWorkingSet64)
            $cpu = $game.TotalProcessorTime.TotalSeconds
        } catch { }  # exited between the wait and the read
    }
    $wall = ((Get-Date) - $start).TotalSeconds

    $sources = @(Get-ChildItem $stillDir -Filter *.png -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -gt $start } |
        Sort-Object LastWriteTime)
    $stills = @()
    for ($i = 0; $i -lt $sources.Count; $i++) {
        $label = if ($i -lt $ShotNames.Count) { "_$($ShotNames[$i])" } else { "" }
        $dest = Join-Path $Out ("{0}_{1:d2}{2}.png" -f $Name, ($i + 1), $label)
        Copy-Item $sources[$i].FullName $dest
        $stills += $dest
    }
    $log = Join-Path $Out "$Name.log"
    Copy-Item (Join-Path $repo "Saved\Logs\Contention.log") $log
    Select-String -Path $log -Pattern $LogPattern | Select-Object -Last 25 | ForEach-Object { Write-Host $_.Line }
    Write-Host ("{0}: {1} shots -> {2}; {3:n0} s wall, {4:n0} s CPU, peak memory {5:n0} MB{6}" -f $Name, $stills.Count, $Out,
        $wall, $cpu, ($peak / 1MB), $(if ($OnScreen) { " (on screen)" } else { " (off screen, BelowNormal, $MaxFps fps cap)" }))
    [pscustomobject]@{
        Stills = $stills; Sources = $sources; Start = $start; WallSeconds = $wall; CpuSeconds = $cpu
        PeakMemoryMB = $peak / 1MB; ExitCode = $game.ExitCode; Log = $log
    }
}
