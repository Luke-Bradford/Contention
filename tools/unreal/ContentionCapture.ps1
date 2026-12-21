# The one launcher for unattended capture runs (#461). Every run_*_shots.ps1 dot-sources this file and calls
# Invoke-ContentionCapture, so the way the game is started for screenshots is written once:
#   . "$PSScriptRoot\ContentionCapture.ps1"
#   $run = Invoke-ContentionCapture -Out D:\Contention\work\461\x -Name lineup -Schedule @("20=Contention.LookDev 0 0", "26=Shot showui") `
#       -Seconds 28 -LookDev -ShotNames @("lineup_20m")
#
# How a capture run starts (PO direction 2026-12-08: the engine must not open on the home server's desktop or load it):
#   -RenderOffScreen -unattended -nosplash -nosound   no window, no dialogs, no splash, no audio device
#   BelowNormal priority                                 the game is born BelowNormal (this shell drops to it for the launch:
#                                                        Windows hands that class to child processes), so it and whatever it
#                                                        starts give way to anything else
#   t.MaxFPS <MaxFps> (default 60)                       a still needs no more; uncapped, an empty level spins a core and the GPU.
#                                                        A caller's own -ExecCmds="..." in -GameArgs is merged into the same switch.
# -OnScreen starts it the old way instead (a visible 1920x1080 window, normal priority, no frame cap): only to compare a
# run against the old behaviour, or when a window itself is under test.
#
# Which level:
#   default    /Game/Maps/Battle with -ContentionBattle: add -ContentionMap= / -ContentionScenario= through -GameArgs.
#              Use it only when the change is about the battle (map, dressing, fights, HUD over a battle).
#   -LookDev   /Game/Maps/LookDev (setup_lookdev_map.py) with the empty sim world `lookdev`: a flat grey pad with a 1 m /
#              10 m grid under the battle map's lighting. Model, pose and material checks go here: `Contention.LookDev 0 0`
#              stands every unit model on the pad. No map, no dressing, no forces to load.
#   -Level X   /Game/Maps/<X> with the same empty sim world, for a look-dev level of its own (Street: #462,
#              setup_street_map.py).
#
# Shots are the `Shot` / `Shot showui` entries of -Schedule (the -ContentionAt list: "<game seconds>=<console command>").
# They land in Saved/Screenshots/WindowsEditor; the ones this run wrote are copied to -Out in order as
# <Name>_<nn>[_<shot name>].png (-ShotNames, one per shot, names each view), with the game log as <Name>.log.
# A run is a named list of views decided beforehand, not a tour: more than -MaxFrames (default 40) stills and burst
# frames in one schedule is refused. Raise it in the calling script, with the reason, when a proof needs more.
#
# The run fails (throws, after copying the log and what shots there are, numbered but unnamed) if the game exits with
# an error or writes a different number of stills than the schedule asked for: a missing shot must never shift the
# names onto the wrong pictures.
#
# Scene-gate flags (#725; the photoreal-art skill's engine captures, light and match camera gates). All off by default: a run
# without them is the run it always was (same schedule, same settings).
#   -LightPreset overcast|lowsun   applies the #705 light rig (Contention.LightRig) at game second 1.0, on any level that has a sun,
#                                  sky light, height fog and an unbound post-process volume (tools/unreal/scene_light.py adds them to a map)
#   -ExposureEv <ev100>            fixes the exposure (Contention.ExposureLock) at 1.2 s; after a preset it overrides the preset's own EV
#   -Scalability 0..4              sg.* quality groups low, medium, high, epic, cinematic (r.ScreenPercentage is left alone); camera.json records sg.ShadowQuality as the level
#   -MatchCamera <camera.json>     freezes the eye at a solved match camera (Contention.CameraMatch file) at 1.4 s
#   -WriteCamera                   writes <Out>\camera.json 0.3 s before the first shot: transform, FOV, size, screen percentage, scalability,
#                                  EV100 and light preset of the frame the shot takes
#   -BufferViews base,roughness,normal,lighting   each Shot becomes a HighResShot that also dumps the buffer targets; written next to the
#                                  still as <name>_<view>.png (base colour sRGB, roughness grey, world normal as colour, lighting-only
#                                  view). Shots need 2 s of clear schedule after them (the lighting-only view is taken 1 s later)
#   -IdRegister <register.json>    after the last shot, one more still named `ids` with Contention.IdCapture (every registered object in its
#                                  flat id colour, no sky, fog or post process; <Out>\ids.json lists the colours) for tools/art/match_report.py
# Every scheduled picture is its own engine tick (the game holds a second picture over to the next frame), and each still's log line
# says how many frames of warm-up it had ("capture after N frames of warm-up"). For the real game camera use `Contention.CameraGame <height>`
# in the schedule: the zoom bands' own pitch, never a pitch override.
#
# -ResX / -ResY set the game's window (default 1920x1080; a film, #1321, runs at 1280x720).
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
        [ValidatePattern('^[A-Za-z0-9_]*$')][string]$Level = "",
        [string[]]$GameArgs = @(),
        [string[]]$ShotNames = @(),
        [int]$MaxFps = 60,       # 0: no cap (measuring the real frame rate)
        [int]$MaxFrames = 40,
        [switch]$OnScreen,
        [string]$LogPattern = "fps|hash|Error",
        [string]$Engine = "D:\UE\5.8",
        [ValidateSet("", "overcast", "lowsun")][string]$LightPreset = "",
        [double]$ExposureEv = [double]::NaN,
        [ValidateRange(-1, 4)][int]$Scalability = -1,
        [string]$MatchCamera = "",
        [switch]$WriteCamera,
        [ValidateSet("base", "roughness", "normal", "lighting")][string[]]$BufferViews = @(),
        [string]$IdRegister = "",
        [ValidateRange(320, 7680)][int]$ResX = 1920,
        [ValidateRange(180, 4320)][int]$ResY = 1080
    )
    $ErrorActionPreference = "Stop"
    $repo = (Resolve-Path "$PSScriptRoot\..\..").Path

    # Scene-gate flags (#725): more schedule entries, ahead of and after the caller's own.
    # Paths reach the game inside the -ContentionAt list, which splits on ';' and whose commands split on spaces: letters, digits and
    # \ / : . _ - only.
    foreach ($pair in @(@("-MatchCamera", $MatchCamera), @("-IdRegister", $IdRegister), @("-Out", $Out))) {
        if ($pair[1] -ne "" -and $pair[1] -notmatch '^[A-Za-z0-9_:/\\.\-]+$') {
            if ($pair[0] -eq "-Out" -and -not ($WriteCamera -or $IdRegister -ne "")) { continue }
            throw "capture '$Name': $($pair[0]) '$($pair[1])' has a space or another character that cannot go on the game's command line (letters, digits and \ / : . _ - only)"
        }
    }
    $Schedule = @($Schedule)
    $ShotNames = @($ShotNames)
    $shotTimes = @($Schedule | Where-Object { $_ -match '=\s*Shot(\s|$)' } | ForEach-Object { [double]($_ -split '=', 2)[0] })
    $pre = @()
    if ($LightPreset -ne "") { $pre += "1.0=Contention.LightRig $LightPreset" }
    if (-not [double]::IsNaN($ExposureEv)) { $pre += ("1.2=Contention.ExposureLock {0}" -f $ExposureEv.ToString([cultureinfo]::InvariantCulture)) }
    if ($MatchCamera -ne "") {
        if (-not (Test-Path $MatchCamera)) { throw "capture '$Name': -MatchCamera file $MatchCamera does not exist" }
        $resolved = (Resolve-Path $MatchCamera).Path
        # The resolved path is what reaches the game (a relative one can resolve into a folder with a space): checked again.
        if ($resolved -notmatch '^[A-Za-z0-9_:/\\.\-]+$') { throw "capture '$Name': -MatchCamera resolves to '$resolved', which has a space or another character that cannot go on the game's command line" }
        $pre += "1.4=Contention.CameraMatch file $($resolved -replace '\\', '/')"
    }
    if (($pre.Count -gt 0) -and $shotTimes.Count -gt 0 -and (($shotTimes | Measure-Object -Minimum).Minimum -lt 4.0)) {
        throw "capture '$Name': a light, exposure or match-camera flag is set and a shot is before 4 s (the settings need warm-up frames: shoot at 6 s or later)"
    }
    if ($WriteCamera -and $shotTimes.Count -gt 0) {
        $pre += ("{0}=Contention.CameraWrite {1}" -f (([double](($shotTimes | Measure-Object -Minimum).Minimum) - 0.3).ToString([cultureinfo]::InvariantCulture)),
            ((Join-Path $Out "camera.json") -replace '\\', '/'))
    }
    $Schedule = @($pre) + $Schedule
    if ($BufferViews.Count -gt 0) {
        # Each Shot becomes a HighResShot that dumps the buffer targets, and a lighting-only one a second later.
        $withLighting = $BufferViews -contains "lighting"
        $new = @("0.9=r.SaveEXR.CompressionQuality 0")
        $names = @()
        foreach ($entry in $Schedule) {
            if ($entry -match '^\s*([0-9.]+)\s*=\s*Shot(\s|$)') {
                $t = [double]$Matches[1]
                $new += ("{0}=HighResShot 1 0 0 0 0 0 1 1" -f $t.ToString([cultureinfo]::InvariantCulture))
                if ($withLighting) {
                    $new += ("{0}=viewmode lightingonly" -f ($t + 0.5).ToString([cultureinfo]::InvariantCulture))
                    $new += ("{0}=HighResShot 1" -f ($t + 1.0).ToString([cultureinfo]::InvariantCulture))
                    $new += ("{0}=viewmode lit" -f ($t + 1.5).ToString([cultureinfo]::InvariantCulture))
                }
            } else { $new += $entry }
        }
        $Schedule = $new
        $Seconds = [math]::Max($Seconds, [int][math]::Ceiling((($Schedule | ForEach-Object { [double]($_ -split '=', 2)[0] } | Measure-Object -Maximum).Maximum) + 3.0))
    }
    if ($IdRegister -ne "") {
        if (-not (Test-Path $IdRegister)) { throw "capture '$Name': -IdRegister file $IdRegister does not exist" }
        $times = @($Schedule | ForEach-Object { [double]($_ -split '=', 2)[0] })
        $last = ($times | Measure-Object -Maximum).Maximum
        $resolvedRegister = (Resolve-Path $IdRegister).Path
        if ($resolvedRegister -notmatch '^[A-Za-z0-9_:/\\.\-]+$') { throw "capture '$Name': -IdRegister resolves to '$resolvedRegister', which has a space or another character that cannot go on the game's command line" }
        $Schedule += ("{0}=Contention.IdCapture {1} {2}" -f ($last + 1.5).ToString([cultureinfo]::InvariantCulture),
            ($resolvedRegister -replace '\\', '/'), ((Join-Path $Out "ids.json") -replace '\\', '/'))
        $Schedule += ("{0}=Shot" -f ($last + 3.0).ToString([cultureinfo]::InvariantCulture))
        $ShotNames += "ids"
        $Seconds = [math]::Max($Seconds, [int][math]::Ceiling($last + 6.0))
    }

    # The frame budget: stills plus burst frames asked for by the schedule.
    $frames = 0
    $bufferShots = 0
    foreach ($entry in $Schedule) {
        if ($entry -match '=\s*Shot(\s|$)') { $frames++ }
        elseif ($entry -match '=\s*HighResShot\s+1\s+0 0 0 0 0 1 1') { $frames++; $bufferShots++ }
        elseif ($entry -match '=\s*HighResShot') { $frames++ }
        elseif ($entry -match '=\s*Contention\.CaptureBurst\s+(\d+)') { $frames += [int]$Matches[1] }
    }
    if ($frames -gt $MaxFrames) {
        throw "capture '$Name' asks for $frames frames, over the budget of $MaxFrames (-MaxFrames): shoot a named list of views, not a tour (#461)"
    }
    # Stills the schedule writes: every Shot, and in buffer mode every HighResShot too (each writes its picture).
    $hrStills = @($Schedule | Where-Object { $_ -match '=\s*HighResShot' }).Count
    $expected = @($Schedule | Where-Object { $_ -match '=\s*Shot(\s|$)' }).Count
    if ($BufferViews.Count -gt 0) { $expected += $hrStills }
    $nameCount = if ($BufferViews.Count -gt 0) { $expected - $hrStills + $bufferShots } else { $expected }
    if ($ShotNames.Count -gt 0 -and $nameCount -ne $ShotNames.Count) {
        throw "capture '$Name': -ShotNames has $($ShotNames.Count) names for $nameCount Shot entries"
    }

    if ($Level -ne "") { $LookDev = $true }
    $map = if ($Level -ne "") { "/Game/Maps/$Level" } elseif ($LookDev) { "/Game/Maps/LookDev" } else { "/Game/Maps/Battle" }
    # The level must have been built (they are made by script, never committed): a missing one would only show as a
    # run on the engine's default map, a minute later.
    $mapFile = Join-Path $repo ("Content" + ($map -replace '^/Game', '' -replace '/', '\') + ".umap")
    if (-not (Test-Path $mapFile)) {
        throw "capture '$Name': level $map is not built ($mapFile missing); run its tools/unreal/setup_*_map.py first"
    }
    $launch = @("`"$repo\Contention.uproject`"", $map, "-game", "-windowed", "-ResX=$ResX", "-ResY=$ResY", "-ContentionBattle",
        "-ContentionSeconds=$Seconds", "-ContentionAt=`"$($Schedule -join ';')`"", "-log")
    if ($LookDev) { $launch += "-ContentionMap=lookdev" }
    # One -ExecCmds switch: the engine reads a single one, so the frame cap and a caller's commands share it.
    $execCmds = @()
    if (-not $OnScreen) {
        $launch += @("-RenderOffScreen", "-unattended", "-nosplash", "-nosound")
        if ($MaxFps -gt 0) { $execCmds += "t.MaxFPS $MaxFps" }
    }
    if ($Scalability -ge 0) {
        # The ten quality groups (0 low .. 3 epic, 4 cinematic).
        foreach ($group in @("ViewDistance", "AntiAliasing", "Shadow", "GlobalIllumination", "Reflection", "PostProcess", "Texture", "Effects", "Foliage", "Shading")) {
            $execCmds += "sg.${group}Quality $Scalability"
        }
    }
    foreach ($arg in $GameArgs) {
        if ($arg -match '^-ExecCmds=(.*)$') { $execCmds += $Matches[1].Trim('"') } else { $launch += $arg }
    }
    if ($execCmds.Count -gt 0) { $launch += "-ExecCmds=`"$($execCmds -join ',')`"" }

    New-Item -ItemType Directory -Force $Out | Out-Null
    $stillDir = Join-Path $repo "Saved\Screenshots\WindowsEditor"
    # The game saves sg.* changes made from the console into its user settings when it exits, so a -Scalability run would
    # leave every later run, game and playtest of this checkout at that level (#721: a cinematic run made the next runs
    # cinematic). The file is kept and put back after such a run; with no file before, the one the run wrote is removed.
    $userSettings = Join-Path $repo "Saved\Config\WindowsEditor\GameUserSettings.ini"
    $savedSettings = $null
    if ($Scalability -ge 0 -and (Test-Path $userSettings)) { $savedSettings = [System.IO.File]::ReadAllBytes($userSettings) }
    $start = Get-Date
    # The restore is in a finally, so a throw between the launch and the game's exit still puts the file back (if the game is
    # still running then, its own save on exit comes later and wins; the next -Scalability run restores from that).
    try {
        # A process created by a BelowNormal parent is BelowNormal from its first instruction (CreateProcess hands down
        # the Idle and BelowNormal classes), so this shell drops to it for the launch: nothing the game starts early can
        # run at normal priority. Setting the class after the start would leave that window open.
        $self = [System.Diagnostics.Process]::GetCurrentProcess()
        $ownPriority = $self.PriorityClass
        try {
            if (-not $OnScreen) { $self.PriorityClass = [System.Diagnostics.ProcessPriorityClass]::BelowNormal }
            $game = Start-Process -PassThru -FilePath "$Engine\Engine\Binaries\Win64\UnrealEditor.exe" -ArgumentList $launch
        } finally {
            $self.PriorityClass = $ownPriority
        }
        $priority = "unknown"
        try { $priority = $game.PriorityClass } catch { }  # reported on the summary line, so a wrong class shows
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
    } finally {
        if ($Scalability -ge 0) {
            if ($null -ne $savedSettings) { [System.IO.File]::WriteAllBytes($userSettings, $savedSettings) }
            elseif (Test-Path $userSettings) { Remove-Item $userSettings }
        }
    }
    $wall = ((Get-Date) - $start).TotalSeconds

    $sources = @(Get-ChildItem $stillDir -Filter *.png -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -gt $start } |
        Sort-Object LastWriteTime)
    $stills = @()
    $complete = $sources.Count -eq $expected
    # The name of each still in the order the game writes them. Buffer mode writes a beauty HighResShot and, with the lighting view, a
    # lighting-only one per shot, then the id capture.
    $sequence = @()
    if ($BufferViews.Count -gt 0) {
        $k = 0
        foreach ($entry in @($Schedule | Sort-Object { [double]($_ -split '=', 2)[0] })) {
            if ($entry -match '=\s*HighResShot 1 0 0 0 0 0 1 1') { $sequence += $(if ($k -lt $ShotNames.Count) { $ShotNames[$k] } else { "" }); $k++ }
            elseif ($entry -match '=\s*HighResShot 1$') { $sequence += $(if ($k -le $ShotNames.Count -and $k -gt 0) { "$($ShotNames[$k - 1])_lighting" } else { "" }) }
            elseif ($entry -match '=\s*Shot(\s|$)') { $sequence += $(if ($k -lt $ShotNames.Count) { $ShotNames[$k] } else { "" }); $k++ }
        }
    } else { $sequence = $ShotNames }
    for ($i = 0; $i -lt $sources.Count; $i++) {
        # Names only when every shot is there: with one missing, each later name would sit on the wrong picture.
        $label = if ($complete -and $i -lt $sequence.Count -and $sequence[$i] -ne "") { "_$($sequence[$i])" } else { "" }
        $dest = Join-Path $Out ("{0}_{1:d2}{2}.png" -f $Name, ($i + 1), $label)
        Copy-Item $sources[$i].FullName $dest
        $stills += $dest
    }
    if ($BufferViews.Count -gt 0 -and $complete) {
        # The buffer targets of each beauty dump (the ones that are not the lighting-only still), as pictures next to it.
        $kinds = @{ base = "BaseColor"; roughness = "Roughness"; normal = "WorldNormal" }
        for ($i = 0; $i -lt $sources.Count; $i++) {
            if ($sequence[$i] -like "*_lighting") { continue }
            $stem = [System.IO.Path]::GetFileNameWithoutExtension($sources[$i].Name)
            foreach ($view in @($BufferViews | Where-Object { $kinds.ContainsKey($_) })) {
                $exr = Join-Path $stillDir "${stem}_$($kinds[$view]).exr"
                $png = $stills[$i] -replace '\.png$', "_$view.png"
                if (Test-Path $exr) { & python "$PSScriptRoot\buffer_pngs.py" $exr $png $view } else { Write-Warning "no $view buffer for $stem" }
            }
        }
    }
    if ($BufferViews.Count -gt 0) {
        Get-ChildItem $stillDir -Filter "HighresScreenshot*" -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -gt $start } | Remove-Item -ErrorAction SilentlyContinue
    }
    $log = Join-Path $Out "$Name.log"
    Copy-Item (Join-Path $repo "Saved\Logs\Contention.log") $log
    Select-String -Path $log -Pattern $LogPattern | Select-Object -Last 25 | ForEach-Object { Write-Host $_.Line }
    Write-Host ("{0}: {1} shots -> {2}; {3:n0} s wall, {4:n0} s CPU, peak memory {5:n0} MB{6}" -f $Name, $stills.Count, $Out,
        $wall, $cpu, ($peak / 1MB), $(if ($OnScreen) { " (on screen, $priority)" } else { " (off screen, $priority, $MaxFps fps cap)" }))
    if ($game.ExitCode -ne 0) { throw "capture '$Name': the game exited with code $($game.ExitCode); see $log" }
    if (-not $complete) {
        throw "capture '$Name': the schedule has $expected Shot entries but the game wrote $($sources.Count) stills; copied unnamed, see $log"
    }
    [pscustomobject]@{
        Stills = $stills; Sources = $sources; Start = $start; WallSeconds = $wall; CpuSeconds = $cpu
        PeakMemoryMB = $peak / 1MB; ExitCode = $game.ExitCode; Log = $log
    }
}
