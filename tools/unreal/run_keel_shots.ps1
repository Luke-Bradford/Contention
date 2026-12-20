# Codex's detached-turret ground contact (#1236; tools/art/court/KEEL.md, ContentionKeel): a brewed-up ADC tank's Wreck13 top
# thrown with the battle's launch meets the drawn Vale ground on Codex's ring, and its contacts time the dust, sound and mark.
# Off screen, BelowNormal (ContentionCapture.ps1, #461); the change is about the battle (a real brew-up, its hashes), so these runs
# load brodek_vale with scenario valley. Take the editor lock first (Saved/Court/Editor.lock). Usage (PowerShell tool, repo root):
#   & tools/unreal/run_keel_shots.ps1 -Out D:\Contention\work\1236\shots -Set shots [-Modes 0,1] [-Viewers 0] [-BrewAt 60]
#   & tools/unreal/run_keel_shots.ps1 -Out D:\Contention\work\1236\cost -Set cost [-Rounds 4]
# North up (yaw -90) at the #1188 pitches (150 m at -52.78 deg, 40 m at -42.18 deg).
#
# -Set shots (fixed 1/60 s step): the same schedule once per Contention.Keel mode (0: the older arc, the before; 1: the ring) and
#   per viewer (-Viewers 1 plays as player 1 with -ini LocalPlayer=1: the ADC tank is the enemy, and a contact the viewer does not
#   see makes no dust, sound or mark). Every run lasts to sim tick 2400 (121 s; the sim logs its hash at ticks 1200 and 2400, the
#   second after the top has come to rest): one viewer's runs must log the same hashes in every mode (presentation only).
#   Two parts:
#   slope   Contention.LookDevColumn adc_mbt 1 0 1 and Contention.LookDev 246 438: its brewed-up wreck stands at (262, 472) on the
#           mill terrace's south flank (7-9 deg, #1187); Contention.KeelReplay throws its top live at 9 s. Views at 40 m on the
#           wreck: slope_fly (in the air), slope_land (just after the first contact; -SlopeLandAt), then the camera goes 300 m away
#           and comes back for slope_return (lying still), and slope_150 from 150 m.
#   battle  #1235's drive: an ADC tank spawned at (352, 775) at 30 s (squad 28: the scenario has squads 0..27), sent to (381, 790)
#           at 32 s and back at 55 s; the scenario's forces brew it up near (381, 790) (on main at f2531b4, tick 1200: the log's
#           "Vehicle damage: soldier N (player 0) at (x, y) brewed_up (tick T)" line, T / 20 the game second; pass it as -BrewAt).
#           Left unmoved at its spawn it was knocked out instead. Views at 40 m on (381, 790): brew_fly (BrewAt + 0.6), brew_land
#           (-BrewLandAt after BrewAt), brew_rest (BrewAt + 6), and brew_150 from 150 m (BrewAt + 8.5). As player 1 the moves are
#           refused (the tank is the enemy's), so that run's battle differs; its two modes still match each other.
# -Set cost (real time, uncapped): the slope wreck's top thrown again and again, Contention.Keel 1 and 0 alternating, -Rounds times
#   each, with a Contention.FrameWindow of 4 wall seconds from 0.2 s after each throw (the flight, its contacts and the rest: the slope
#   throw rests at +3.7 s), at
#   40 m and at 150 m, while the battle runs. Lines go to cost.txt with each window's mean, p95, GPU, game thread, draws and memory,
#   and the medians per mode and height.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("shots", "cost")][string]$Set = "shots",
    [ValidateSet(0, 1)][int[]]$Modes = @(0, 1),
    [ValidateSet(0, 1)][int[]]$Viewers = @(0),
    [ValidateRange(31, 200)][double]$BrewAt = 60,
    [ValidateRange(0.5, 5)][double]$BrewLandAt = 2.4,
    [ValidateRange(0.5, 5)][double]$SlopeLandAt = 2.4,
    [ValidateRange(1, 8)][int]$Rounds = 4,
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

$vale = @("-ContentionMap=brodek_vale", "-ContentionScenario=valley")
$pattern = "fps|hash|Keel|Vehicle damage|Contention.Order|Ardent plate|Frame window|Error"
$inv = [System.Globalization.CultureInfo]::InvariantCulture
function F([double]$v) { return $v.ToString("0.###", $inv) }
function View([double]$t, [double]$x, [double]$y, [int]$height) {
    $pitch = if ($height -ge 150) { "-52.78" } else { "-42.18" }
    return @("$(F $t)=Contention.CameraPreset off", "$(F ($t + 0.1))=Contention.CameraLook $(F $x) $(F $y) -90",
        "$(F ($t + 0.2))=Contention.CameraHeight $height", "$(F ($t + 0.3))=Contention.CameraPitch $pitch")
}
# The look-dev column: its brewed-up wreck (the third, 16 m east and 34 m north of the point) at (262, 472).
$SX = 262; $SY = 472
# The sim logs its hash at fixed ticks (ContentionSimSubsystem.cpp: "if (T == 1200 || T == 2400 || T == 4800)"; 20 ticks a second):
# a shots run lasts past tick 2400.
$HashSeconds = 121
$column = @("5=Contention.LookDevColumn adc_mbt 1 0 1", "5.5=Contention.LookDev $($SX - 16) $($SY - 34)")
function Summary($log) {
    Get-Content $log | Select-String "Battle tick [0-9]+ hash|Keel turret|KeelReplay|Vehicle damage: soldier [0-9]+ \(player 0\)|fps" |
        ForEach-Object { $_.Line -replace '^.*(Display|Warning): ', '' }
}

if ($Set -eq "shots") {
    $BX = 381; $BY = 790
    foreach ($viewer in $Viewers) {
        foreach ($mode in $Modes) {
            $s = @("2=showhud", "2.1=Contention.Keel $mode") + $column + (View 6 $SX $SY 40) + @("9=Contention.KeelReplay")
            $s += @("9.6=Shot", "$(F (9 + $SlopeLandAt))=Shot")
            $s += (View 12.5 ($SX + 240) ($SY - 180) 40) + (View 14 $SX $SY 40) + @("15.5=Shot") + (View 16 $SX $SY 150) + @("18=Shot")
            $s += (View 25 $BX $BY 40) + @("30=Contention.Order spawn adc_mbt 0 352 775", "32=Contention.Select 28",
                "32.1=Contention.Move $BX $BY", "32.2=Contention.Select", "55=Contention.Select 28", "55.1=Contention.Move 352 775",
                "55.2=Contention.Select")
            $s += @("$(F ($BrewAt + 0.6))=Shot", "$(F ($BrewAt + $BrewLandAt))=Shot", "$(F ($BrewAt + 6))=Shot")
            $s += (View ($BrewAt + 6.5) $BX $BY 150) + @("$(F ($BrewAt + 8.5))=Shot")
            $names = @("slope_fly", "slope_land", "slope_return", "slope_150", "brew_fly", "brew_land", "brew_rest", "brew_150") |
                ForEach-Object { "${_}_keel$($mode)_viewer$viewer" }
            $game = $vale + @("-UseFixedTimeStep", "-FPS=60")
            if ($viewer -eq 1) { $game += "-ini:Game:[/Script/Contention.ContentionOrderSettings]:LocalPlayer=1" }
            $run = Invoke-ContentionCapture -Out (Join-Path $Out "keel$($mode)_viewer$viewer") -Name "keel" -Schedule $s -ShotNames $names `
                -Seconds ([int][math]::Max($HashSeconds, [math]::Ceiling($BrewAt + 10))) -GameArgs $game -LogPattern $pattern -Engine $Engine
            Write-Output "== Contention.Keel $mode, viewer $($viewer): $($run.Stills.Count) stills, peak $([math]::Round($run.PeakMemoryMB)) MB"
            Summary $run.Log
        }
    }
}
if ($Set -eq "cost") {
    New-Item -ItemType Directory -Force -Path $Out | Out-Null
    # Throws 6 game seconds apart (an uncapped real-time run: game time is wall time, so the 4 s windows never overlap).
    $s = @("2=showhud") + $column + (View 6 $SX $SY 40)
    $t = 10.0
    $windows = @()
    foreach ($height in @(40, 150)) {
        $s += View ($t - 1.5) $SX $SY $height
        for ($n = 1; $n -le $Rounds; $n++) {
            foreach ($mode in @(1, 0)) {
                $w = "keel$($mode)_$($height)m_$n"
                $s += @("$(F ($t - 0.5))=Contention.Keel $mode", "$(F $t)=Contention.KeelReplay", "$(F ($t + 0.2))=Contention.FrameWindow 4 $w")
                $windows += , @($w, $mode, $height)
                $t += 6
            }
        }
        $t += 2
    }
    $s += @("$(F $t)=Shot")
    $run = Invoke-ContentionCapture -Out $Out -Name "cost" -Schedule $s -ShotNames @("end") -Seconds ([int][math]::Ceiling($t + 2)) -MaxFps 0 `
        -GameArgs $vale -LogPattern $pattern -Engine $Engine
    $text = Get-Content $run.Log -Raw
    $lines = @()
    $rows = @()
    foreach ($win in $windows) {
        $w = $win[0]
        $re = "Frame window ${w}: \d+ frames, mean ([0-9.]+) ms \([0-9.]+ fps\), p95 ([0-9.]+) ms, worst ([0-9.]+) ms; (GPU mean ([0-9.]+) ms[^;]*|GPU n/a); " +
            "[^;]*; (game thread mean ([0-9.]+) ms[^;]*|game thread n/a); memory [0-9]+ MiB at the start, peak ([0-9]+) MiB; draw calls mean ([0-9]+)"
        if ($text -notmatch $re) { throw "no '$w' window in $($run.Log)" }
        $gpu = if ($Matches[5]) { [double]$Matches[5] } else { [double]::NaN }
        $gt = if ($Matches[7]) { [double]$Matches[7] } else { [double]::NaN }
        $rows += [pscustomobject]@{ Mode = $win[1]; Height = $win[2]; Mean = [double]$Matches[1]; P95 = [double]$Matches[2]; Gpu = $gpu; Game = $gt;
            Draws = [int]$Matches[9]; Peak = [int]$Matches[8] }
        $lines += "$($w): mean $($Matches[1]) ms, p95 $($Matches[2]) ms, worst $($Matches[3]) ms, GPU $gpu ms, game thread $gt ms, draws $($Matches[9]), peak $($Matches[8]) MiB"
    }
    function Median([double[]]$v) {
        $v = @($v | Where-Object { -not [double]::IsNaN($_) } | Sort-Object)
        if ($v.Count -eq 0) { return [double]::NaN }
        $m = [math]::Floor($v.Count / 2)
        if ($v.Count % 2) { return $v[$m] } else { return ($v[$m - 1] + $v[$m]) / 2 }
    }
    foreach ($height in @(40, 150)) {
        foreach ($mode in @(1, 0)) {
            $r = @($rows | Where-Object { $_.Mode -eq $mode -and $_.Height -eq $height })
            $lines += ("median keel{0} {1} m over {2} windows: mean {3:0.00} ms, p95 {4:0.00} ms, GPU {5:0.00} ms, game thread {6:0.00} ms, draws {7}, peak {8} MiB" -f
                $mode, $height, $r.Count, (Median $r.Mean), (Median $r.P95), (Median $r.Gpu), (Median $r.Game), (Median ($r.Draws | ForEach-Object { [double]$_ })),
                (Median ($r.Peak | ForEach-Object { [double]$_ })))
        }
    }
    $lines += (Summary $run.Log)
    $lines += ("peak memory {0:n0} MB" -f $run.PeakMemoryMB)
    $lines | Set-Content (Join-Path $Out "cost.txt")
    $lines
}
