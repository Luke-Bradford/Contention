# Codex's Alloy west-lane trial on the live Vale grade (#1284; tools/art/court ALLOY.md): the lane's landform on a fine strip of
# the ground near the camera, the trial ground material over the lane's chunks and the ADC paint, against the #1235 track contact.
# Off screen, BelowNormal (ContentionCapture.ps1, #461); the change is about the battle map, so these runs load brodek_vale with
# scenario valley. Take the editor lock first (Saved/Court/Editor.lock). Look only: the sim reads none of it, and every run logs its
# battle hashes (equal between the modes of one set: the fixed-step sets run the same ticks).
# Needs tools/unreal/setup_vale_alloy.py run once (Content/Environment/Vale/alloy_lane.bin, M_ValeGround_Alloy, M_Vehicle_adc_Alloy).
# Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_vale_alloy_shots.ps1 -Out D:\Contention\work\1284\shots -Set shots [-Modes 0,3] [-Heights 40,150]
#   & tools/unreal/run_vale_alloy_shots.ps1 -Out D:\Contention\work\1284\light -Set light
#   & tools/unreal/run_vale_alloy_shots.ps1 -Out D:\Contention\work\1284\fallback -Set fallback
#   & tools/unreal/run_vale_alloy_shots.ps1 -Out D:\Contention\work\1284\edge -Set edge
#   & tools/unreal/run_vale_alloy_shots.ps1 -Out D:\Contention\work\1284\frametime -Set frametime [-Rounds 3]
# A mode is the Contention.Alloy bits (1 ground, 2 ADC paint) with an optional suffix: s8 draws the fine strip at 25 cm
# (Contention.AlloySteps 8) instead of Codex's 12.5 cm; n draws it finely at any distance (Contention.AlloyNearM 1000), for the
# 150 m silhouette against the normal-only default there.
# North up (yaw -90) at the #1188 pitches (150 m at -52.78 deg, 40 m at -42.18 deg); fixed 1/60 s steps for the stills.
#
# -Set shots: the #1235 drive. One ADC tank (squad 28) spawned at Codex's start (352, 775) and driven to (381, 790); stills
#   drive (under way), pan (half way through a 4 s camera pan along the lane), parked (stopped at the end: the stationary
#   contact), volley (0.4 s after four 81 mm blasts beside the lane) and wet (the lane's wettest stretch in the trial strip,
#   (340, 779) on moisture.bin). From 40 m each still looks at its own place; from 150 m always at (370, 785). The sim knocks
#   the tank out at tick 1216 (about 61 s; #1235), so every still comes before it; the runs last 62 s, past the tick 1200 hash.
# -Set light: the parked tank from 40 m, the lane's right fork east of it and the wheel shadows, under the map's own light,
#   Codex's original light (sun pitch -28, yaw -27) and his cross-light (yaw 68), modes 0 and 3.
# -Set fallback: mode 3 with alloy_lane.bin moved aside for the run (restored after, also on failure): the log must say
#   "Alloy lane trial unavailable" and the ground stays the default one (the paint needs no profile and still switches).
# -Set edge: modes 0 and 3 from 150 m on the east and south borders of Codex's RootArea (240..496 m east, 672..928 m north), where the
#   trial's meadow meets the default ground.
# -Set frametime: uncapped, real time step; modes 0 and 3 (or -FrameModes) rotated -Rounds times (shared machine: compare
#   medians). Three ADC tanks driving the lane; windows of 5 wall seconds (4 for the pans): drive40, pan40, volley40, drive150,
#   pan150, each followed by Contention.Alloy (its report: fine or normal-only, tiles, triangles, builds, worst tile ms). Lines go
#   to frametime.txt.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("shots", "light", "fallback", "edge", "frametime")][string]$Set = "shots",
    [ValidateRange(1, 8)][int]$Rounds = 3,
    [ValidatePattern("^[0-3](s8|n)?\z")][string[]]$Modes = @("0", "3"),
    [ValidatePattern("^[0-3](s8|n)?\z")][string[]]$FrameModes = @("0", "3"),
    [ValidateSet(40, 150)][int[]]$Heights = @(40, 150),
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

$vale = @("-ContentionMap=brodek_vale", "-ContentionScenario=valley")
$pattern = "fps|hash|Alloy|Track contact|Vehicle damage|Frame window|Error"
$inv = [System.Globalization.CultureInfo]::InvariantCulture
function F([double]$v) { return $v.ToString("0.###", $inv) }
function View([double]$t, [double]$x, [double]$y, [int]$height) {
    $pitch = if ($height -ge 150) { "-52.78" } else { "-42.18" }
    return @("$(F $t)=Contention.CameraPreset off", "$(F ($t + 0.1))=Contention.CameraLook $(F $x) $(F $y) -90",
        "$(F ($t + 0.2))=Contention.CameraHeight $height", "$(F ($t + 0.3))=Contention.CameraPitch $pitch")
}
function Pan([double]$t, [double]$x, [double]$y, [int]$height) {
    $pitch = if ($height -ge 150) { "-52.78" } else { "-42.18" }
    return "$(F $t)=Contention.CameraTo 4 $(F $x) $(F $y) $height -90 $pitch"
}
function Order([double]$t, [int]$squad, [string]$what) {
    return @("$(F $t)=Contention.Select $squad", "$(F ($t + 0.05))=$what", "$(F ($t + 0.1))=Contention.Select")
}
# A mode string's console commands, from game second $t: the switches first, then the trial on.
function Mode([double]$t, [string]$mode) {
    $s = @()
    if ($mode -match "s8$") { $s += "$(F $t)=Contention.AlloySteps 8" }
    if ($mode -match "n$") { $s += "$(F $t)=Contention.AlloyNearM 1000" }
    return $s + @("$(F ($t + 0.05))=Contention.Alloy $($mode.Substring(0, 1))")
}
function Volley([double]$t, [double]$x, [double]$y) {
    $v = @()
    foreach ($d in @(@(-9, -7), @(-3, 8), @(6, -6), @(11, 7))) { $v += "$(F $t)=Contention.FxImpact mortar_81 $(F ($x + $d[0])) $(F ($y + $d[1]))" }
    return $v
}
function Summary($log) {
    Get-Content $log | Select-String "Battle tick [0-9]+ hash|Alloy|Vehicle damage: soldier 1[2-9][0-9] |fps" |
        ForEach-Object { $_.Line -replace '^.*(Display|Warning): ', '' }
}
$X0 = 352; $Y0 = 775; $X1 = 381; $Y1 = 790

if ($Set -eq "shots") {
    foreach ($mode in $Modes) {
        foreach ($height in $Heights) {
            $look = { param($t, $x, $y) if ($height -ge 150) { View $t 370 785 150 } else { View $t $x $y 40 } }
            $s = @("2=showhud") + (Mode 2.1 $mode) + (& $look 3 $X0 $Y0) + @("30=Contention.Order spawn adc_mbt 0 $X0 $Y0")
            $s += (Order 33 28 "Contention.Move $X1 $Y1") + (& $look 34 362 781) + @("37=Shot")
            # The pan: along the lane from behind the tank to past its end, the still half way.
            $from = if ($height -ge 150) { @(340, 772) } else { @(345, 772) }
            $to = if ($height -ge 150) { @(400, 798) } else { @(395, 797) }
            $s += (View 38 $from[0] $from[1] $height) + @(Pan 39 $to[0] $to[1] $height) + @("41=Shot")
            $s += (& $look 44 $X1 $Y1) + @("48=Shot", "48.5=Contention.Alloy")
            $s += (& $look 49 368 786) + (Volley 51 368 786) + @("51.4=Shot")
            $s += (& $look 52 340 779) + @("55=Shot", "56=Contention.Alloy")
            $names = @("drive", "pan", "parked", "volley", "wet") | ForEach-Object { "${_}_$($height)m_mode$mode" }
            $run = Invoke-ContentionCapture -Out (Join-Path $Out "mode$($mode)_$height") -Name "alloy" -Schedule $s -ShotNames $names -Seconds 62 `
                -GameArgs ($vale + @("-UseFixedTimeStep", "-FPS=60")) -LogPattern $pattern -Engine $Engine
            Write-Output "== mode $mode, $height m: $($run.Stills.Count) stills"
            Summary $run.Log
        }
    }
}
if ($Set -eq "light") {
    foreach ($mode in $Modes) {
        $s = @("2=showhud") + (Mode 2.1 $mode) + (View 3 $X0 $Y0 40) + @("30=Contention.Order spawn adc_mbt 0 $X0 $Y0") +
            (Order 33 28 "Contention.Move $X1 $Y1") + (View 44 ($X1 + 6) $Y1 40) + @("48=Shot",
                "49=Contention.LightRig lowsun pitch=-28 yaw=-27", "51=Shot",
                "52=Contention.LightRig lowsun pitch=-28 yaw=68", "54=Shot", "55=Contention.Alloy")
        $names = @("maplight", "original", "cross") | ForEach-Object { "fork_${_}_40m_mode$mode" }
        $run = Invoke-ContentionCapture -Out (Join-Path $Out "mode$mode") -Name "alloy" -Schedule $s -ShotNames $names -Seconds 62 `
            -GameArgs ($vale + @("-UseFixedTimeStep", "-FPS=60")) -LogPattern $pattern -Engine $Engine
        Write-Output "== light, mode ${mode}: $($run.Stills.Count) stills"
        Summary $run.Log
    }
}
if ($Set -eq "fallback") {
    $bin = Join-Path (Split-Path (Split-Path $PSScriptRoot)) "Content\Environment\Vale\alloy_lane.bin"
    $aside = "$bin.aside"
    if (-not (Test-Path $bin)) { throw "$bin missing: run tools/unreal/setup_vale_alloy.py first" }
    if (Test-Path $aside) { throw "$aside exists: restore it by hand first" }
    Move-Item $bin $aside
    try {
        $s = @("2=showhud") + (Mode 2.1 "3") + (View 3 $X0 $Y0 40) + @("30=Contention.Order spawn adc_mbt 0 $X0 $Y0") +
            (Order 33 28 "Contention.Move $X1 $Y1") + (View 44 $X1 $Y1 40) + @("48=Shot", "48.5=Contention.Alloy")
        $run = Invoke-ContentionCapture -Out (Join-Path $Out "absent") -Name "alloy" -Schedule $s -ShotNames @("parked_40m_absent") -Seconds 62 `
            -GameArgs ($vale + @("-UseFixedTimeStep", "-FPS=60")) -LogPattern $pattern -Engine $Engine
        Write-Output "== kit absent: $($run.Stills.Count) stills"
        Summary $run.Log
    }
    finally { Move-Item $aside $bin }
}
if ($Set -eq "edge") {
    foreach ($mode in $Modes) {
        $s = @("2=showhud") + (Mode 2.1 $mode) + (View 3 496 790 150) + @("30=Shot") + (View 31 380 672 150) + @("34=Shot", "35=Contention.Alloy")
        $names = @("east", "south") | ForEach-Object { "${_}_150m_mode$mode" }
        $run = Invoke-ContentionCapture -Out (Join-Path $Out "mode$mode") -Name "alloy" -Schedule $s -ShotNames $names `
            -Seconds 36 -GameArgs ($vale + @("-UseFixedTimeStep", "-FPS=60")) -LogPattern $pattern -Engine $Engine
        Write-Output "== edge, mode ${mode}: $($run.Stills.Count) stills"
        Summary $run.Log
    }
}
if ($Set -eq "frametime") {
    New-Item -ItemType Directory -Force -Path $Out | Out-Null
    # Three ADC tanks (squads 28..30) on the lane's west end, sent along it to its east end in the trial strip.
    $s = @("2=showhud") + (View 3 360 780 40)
    foreach ($k in 0..2) { $s += "$(F (20 + 0.1 * $k))=Contention.Order spawn adc_mbt 0 $(326 + 8 * $k) $(764 + 4 * $k)" }
    foreach ($k in 0..2) { $s += Order (22 + 0.2 * $k) (28 + $k) "Contention.Move $(404 + 4 * $k) $(797 + 1 * $k)" }
    $s += (View 24 350 776 40) + @("26=Contention.FrameWindow 5 drive40", "31.5=Contention.Alloy")
    $s += (View 32 340 772 40) + @(Pan 33 395 797 40) + @("33=Contention.FrameWindow 4 pan40", "37.5=Contention.Alloy")
    $s += (View 38 368 786 40) + @("40=Contention.FrameWindow 5 volley40")
    foreach ($k in 0..7) { $s += Volley (40 + 0.5 * $k) 368 786 }
    $s += @("45.5=Contention.Alloy") + (View 46 370 785 150) + @("48=Contention.FrameWindow 5 drive150", "53.5=Contention.Alloy")
    $s += (View 54 340 772 150) + @(Pan 55 400 798 150) + @("55=Contention.FrameWindow 4 pan150", "59.5=Contention.Alloy", "60=Shot")
    $windows = @("drive40", "pan40", "volley40", "drive150", "pan150")
    $lines = @()
    for ($n = 1; $n -le $Rounds; $n++) {
        $k = ($n - 1) % $FrameModes.Count
        $order = @($FrameModes[$k..($FrameModes.Count - 1)]) + @(if ($k -gt 0) { $FrameModes[0..($k - 1)] })
        foreach ($mode in $order) {
            $run = Invoke-ContentionCapture -Out (Join-Path $Out "mode$($mode)_$n") -Name "frametime" -Schedule (@(Mode 2.1 $mode) + $s) `
                -ShotNames @("end150") -Seconds 62 -MaxFps 0 -GameArgs $vale -LogPattern $pattern -Engine $Engine
            $text = Get-Content $run.Log -Raw
            foreach ($w in $windows) {
                # Named groups (review lessons 193): a new group cannot shift the others.
                $re = "Frame window ${w}: \d+ frames, mean (?<mean>[0-9.]+) ms \([0-9.]+ fps\), p95 (?<p95>[0-9.]+) ms, worst (?<worst>[0-9.]+) ms; " +
                    "(GPU mean (?<gpu>[0-9.]+) ms[^;]*|GPU n/a); [^;]*; (game thread mean (?<game>[0-9.]+) ms[^;]*|game thread n/a); " +
                    "memory [0-9]+ MiB at the start, peak (?<peak>[0-9]+) MiB; draw calls mean (?<draws>[0-9]+)"
                if ($text -notmatch $re) { throw "no '$w' window in $($run.Log)" }
                $gpu = if ($Matches.gpu) { $Matches.gpu } else { "n/a" }
                $game = if ($Matches.game) { $Matches.game } else { "n/a" }
                $lines += "mode $mode $w round ${n}: $($Matches.mean) ms, p95 $($Matches.p95) ms, worst $($Matches.worst) ms, GPU $gpu ms, game thread $game ms, draws $($Matches.draws), peak $($Matches.peak) MiB"
            }
            foreach ($m in [regex]::Matches($text, "Contention\.Alloy ground: ([^\r\n]*)")) { $lines += "mode $mode round ${n} report: $($m.Groups[1].Value)" }
            $lines += ("mode {0} round {1}: peak memory {2:n0} MB" -f $mode, $n, $run.PeakMemoryMB)
        }
    }
    $lines | Set-Content (Join-Path $Out "frametime.txt")
    $lines
}
