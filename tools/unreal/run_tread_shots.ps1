# Codex's Ardent track contact on the live Vale grade (#1235; tools/art/court TREAD.md, RIDE.md): the ride fit seats the hull on the
# drawn ground, the belts print into the Tread layer where a fitted shoe supports them, and the grass under a print bends. Off screen,
# BelowNormal (ContentionCapture.ps1, #461); the change is about the battle map, so these runs load brodek_vale with scenario valley.
# Take the editor lock first (Saved/Court/Editor.lock). Look only: the sim reads none of it, and every run logs its battle hashes.
# Needs M_ValeGround with Codex's tread pass (tools/unreal/import_vale_ground.py since #1235; the log says "tread pass present").
# Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_tread_shots.ps1 -Out D:\Contention\work\1235\shots -Set shots      (four runs: modes 0 and 1, 40 and 150 m)
#   & tools/unreal/run_tread_shots.ps1 -Out D:\Contention\work\1235\robust -Set robust
#   & tools/unreal/run_tread_shots.ps1 -Out D:\Contention\work\1235\frametime -Set frametime [-Rounds 3]
#   & tools/unreal/run_tread_shots.ps1 -Out D:\Contention\work\1285\shots -Set shots -Modes 1 -Heights 40 -Alloy 1 -Strike 3
#   & tools/unreal/run_tread_shots.ps1 -Out D:\Contention\work\1285\strike -Set strike [-Rounds 3] [-StrikeModes 0,1,3]
# North up (yaw -90) at the #1188 pitches (150 m at -52.78 deg, 40 m at -42.18 deg); fixed 1/60 s steps for the stills.
#
# -Set shots: one ADC tank (squad 28: the scenario has squads 0..27) spawned at Codex's start (352, 775) and driven to his end
#   (381, 790) on the fixed step; the same schedule four times: Contention.Tread 0 (before: level hull, no prints) and 1 (after),
#   each from 40 m (on the tank) and from 150 m (on (370, 785)). Every still of one name is the same tick in all four runs (the
#   Battle tick hash lines must match between the modes). The cases:
#     pivot     Contention.Face due south: the tank turns on the spot at its start (a pivot)
#     turn      1 s after the move order: swinging from south back to the drive's heading
#     roll      under way to (381, 790)
#     stop      1.5 s after Contention.Stop half way (then on again)
#     plate     0.6 s after a plate loss on each side, 106 cm aft of the hull centre and 150 cm up (Contention.PlateHit, the
#               battle's plate path)
#     hit       the enemy's fire: the hull as the sim leaves it (the scenario's forces are 150 m north; in these runs the sim
#               knocks the tank out at tick 1216, about 61 s, so every case above comes before it; the log's Vehicle damage
#               lines say when)
#     return    after the camera went to the village centre at 150 m and came back
#     fog       after Contention.Fog off and on again: the layer cleared (TREAD.md 2), new prints only from then
#     fresh     a fresh battle (Contention.Battle brodek_vale valley): nothing of the old battle's prints
#   -Modes and -Heights pick a subset (e.g. -Modes 1 -Heights 40 to time a schedule change).
#   -Diag sets Contention.TreadDiag for the run (#1279: 1 no texture upload, 2 no grass presses), for an ablation still.
#   -Alloy 1 turns on Codex's Alloy west-lane trial ground (#1284, Contention.Alloy 1: the 12.5 cm fine strip the soil trial sinks) and
#   -Strike sets Contention.TreadStrike (#1285: 1 belt-brushed stems, 2 the fine strip sunk under the retained pressure) for the run;
#   both go in the folder and still names. The "stop" case is the bank Codex checks at (357.09, 782.68), tick 840.
#   The reverse is not staged: the sim reverses a tracked hull only on a back-off from a blocked cell (vehicles.md 9.7); the
#   "Track contact: tank N reversing" log line says when one happens.
# -Set robust: Contention.TreadPages 24 (the smallest pool) with eight ADC tanks spread over the fields, each driven 120 m: the
#   pool is reused (the oldest pages' ground undisturbed again); Contention.Tread 0 then 1 (the layer made again, plants stood);
#   then a second run as player 1 (-ini LocalPlayer=1): the fleet is the enemy, and ticks the viewer does not see print nothing
#   (the "N hidden" count in the run-end line); two of player 1's own ADC tanks drive and print.
# -Set profile (#1279): the frametime set's drive40 window alone, with the CSV profiler on over it, once per -Configs entry
#   ("<Contention.Tread>:<Contention.TreadDiag>", default 0:0 and 1:0), rotated over -Rounds. Summarise with tools/unreal/tread_frames.py.
# -Set strike (#1285): -Set frametime's four windows with eight ADC tanks driven north across the Alloy west lane (x 321..419,
#   y 762..802: the fine strip the soil trial sinks), Contention.Alloy 1 in every run, once per -StrikeModes entry (Contention.TreadStrike),
#   rotated over -Rounds. Lines go to strike.txt (each window's frames, p95, GPU, game thread, draws, memory; the TreadReport lines).
# -Set frametime: uncapped, real time step; modes 0, 2 (fit only) and 1 rotated -Rounds times (shared machine: compare medians).
#   The eight tanks driving; windows of 5 wall seconds: drive40, drive150, volley40 (81 mm blasts among them), pan40 (a 60 m pan
#   over the drive), each followed by Contention.TreadReport. Lines go to frametime.txt.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("shots", "robust", "frametime", "profile", "strike")][string]$Set = "shots",
    [ValidateRange(1, 8)][int]$Rounds = 3,
    [ValidateSet(0, 1, 2)][int[]]$Modes = @(0, 1),
    [ValidateSet(40, 150)][int[]]$Heights = @(40, 150),
    [ValidatePattern("^[012]:[0-3]$")][string[]]$Configs = @("0:0", "1:0"),
    [ValidateRange(0, 3)][int]$Diag = 0,
    [ValidateRange(0, 1)][int]$Alloy = 0,
    [ValidateRange(0, 3)][int]$Strike = 0,
    [ValidateSet(0, 1, 2, 3)][int[]]$StrikeModes = @(0, 1, 3),
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

$vale = @("-ContentionMap=brodek_vale", "-ContentionScenario=valley")
$pattern = "fps|hash|Track contact|TreadReport|Vehicle damage|Contention.Order|PlateHit|Ardent plate|tread|Frame window|Error"
$inv = [System.Globalization.CultureInfo]::InvariantCulture
function F([double]$v) { return $v.ToString("0.###", $inv) }
function View([double]$t, [double]$x, [double]$y, [int]$height) {
    $pitch = if ($height -ge 150) { "-52.78" } else { "-42.18" }
    return @("$(F $t)=Contention.CameraPreset off", "$(F ($t + 0.1))=Contention.CameraLook $(F $x) $(F $y) -90",
        "$(F ($t + 0.2))=Contention.CameraHeight $height", "$(F ($t + 0.3))=Contention.CameraPitch $pitch")
}
function Order([double]$t, [int]$squad, [string]$what) {
    return @("$(F $t)=Contention.Select $squad", "$(F ($t + 0.05))=$what", "$(F ($t + 0.1))=Contention.Select")
}
# Eight ADC tanks (squads 28..35) on the fields south of the lane, each sent 120 m north-east.
$fleet = @(@(300, 640), @(360, 640), @(420, 640), @(480, 640), @(300, 700), @(360, 700), @(420, 700), @(480, 700))
function Fleet([double]$t) {
    $s = @()
    for ($k = 0; $k -lt $fleet.Count; $k++) { $s += "$(F ($t + 0.1 * $k))=Contention.Order spawn adc_mbt 0 $($fleet[$k][0]) $($fleet[$k][1])" }
    for ($k = 0; $k -lt $fleet.Count; $k++) {
        $s += Order ($t + 2 + 0.2 * $k) (28 + $k) "Contention.Move $($fleet[$k][0] + 85) $($fleet[$k][1] + 85)"
    }
    return $s
}
function Summary($log) {
    Get-Content $log | Select-String "Battle tick [0-9]+ hash|Track contact \(#1235\)|Track contact: (tank|layer)|Vehicle damage: soldier 1[2-9][0-9] |fps" |
        ForEach-Object { $_.Line -replace '^.*(Display|Warning): ', '' }
}

if ($Set -eq "shots") {
    $X0 = 352; $Y0 = 775; $X1 = 381; $Y1 = 790
    foreach ($mode in $Modes) {
        foreach ($height in $Heights) {
            # The camera: from 40 m on the tank's place for each case, from 150 m always on (370, 785).
            $look = { param($t, $x, $y) if ($height -ge 150) { View $t 370 785 150 } else { View $t $x $y 40 } }
            $s = @("2=showhud", "2.1=Contention.Tread $mode", "2.15=Contention.TreadDiag $Diag", "2.17=Contention.Alloy $Alloy", "2.18=Contention.TreadStrike $Strike",
                "2.2=Contention.PlateHitSquad 28") + (& $look 3 $X0 $Y0) +
                @("30=Contention.Order spawn adc_mbt 0 $X0 $Y0")
            $s += Order 32 28 "Contention.Face $X0 $($Y0 - 50)"   # due south: a pivot on the spot
            $s += @("35=Shot")
            $s += (Order 37 28 "Contention.Move $X1 $Y1") + @("38=Shot")   # swinging back to the east-north-east on its way
            $s += (& $look 39 362 781) + @("41=Shot")
            $s += (Order 42 28 "Contention.Stop") + @("43.5=Shot")
            $s += (Order 44 28 "Contention.Move $X1 $Y1") + (& $look 44.2 370 785)
            $s += @("46=Contention.PlateHit left -106 150 loss", "46.05=Contention.PlateHit right -106 150 loss", "46.6=Shot")
            $s += @("90=Shot")
            $s += @("92=Contention.CameraTo 2 512 512 150 -90 -52.78") + (& $look 98 366 783) + @("103=Shot")
            $s += @("104=Contention.Fog 0", "104.5=Contention.Fog 1", "105=Contention.TreadReport", "108=Shot")
            $s += @("110=Contention.TreadReport", "111=Contention.Battle brodek_vale valley") + (& $look 113 366 783) + @("118=Shot", "119=Contention.TreadReport")
            $tag = if ($Alloy -or $Strike) { "_alloy$($Alloy)_strike$Strike" } else { "" }
            $names = @("pivot", "turn", "roll", "stop", "plate", "hit", "return", "fog", "fresh") | ForEach-Object { "${_}_$($height)m_mode$mode$tag" }
            $run = Invoke-ContentionCapture -Out (Join-Path $Out "mode$($mode)_$height$tag") -Name "tread" -Schedule $s -ShotNames $names -Seconds 121 `
                -GameArgs ($vale + @("-UseFixedTimeStep", "-FPS=60")) -LogPattern $pattern -Engine $Engine
            Write-Output "== mode $mode, $height m: $($run.Stills.Count) stills"
            Summary $run.Log
        }
    }
}
if ($Set -eq "robust") {
    # Pool reuse, layer off and on, camera return at 150 m over the fleet.
    $s = @("2=showhud", "2.1=Contention.TreadPages 24") + (View 3 390 700 150) + (Fleet 30) + @("50=Shot", "60=Shot", "61=Contention.TreadReport",
        "62=Contention.Tread 0", "64=Shot", "65=Contention.Tread 1", "66=Contention.TreadReport", "75=Shot", "76=Contention.TreadReport",
        "77=Contention.TreadPages 96", "80=Contention.TreadReport")
    $run = Invoke-ContentionCapture -Out (Join-Path $Out "pool24") -Name "tread" -Schedule $s -ShotNames @("pool_a", "pool_b", "off", "on_again") `
        -Seconds 82 -GameArgs ($vale + @("-UseFixedTimeStep", "-FPS=60")) -LogPattern $pattern -Engine $Engine
    Write-Output "== pool 24: $($run.Stills.Count) stills"
    Summary $run.Log
    # The other side's view (fog on): the fleet spawned for player 0 is the enemy now (player 1 cannot order it; whatever moves it,
    # the AI or nothing, it prints only on ticks player 1 sees it), and two of player 1's own ADC tanks (squads 36, 37) are driven.
    $s = @("2=showhud") + (View 3 390 700 150) + (Fleet 30) + @("33=Contention.Order spawn adc_mbt 1 330 760", "33.1=Contention.Order spawn adc_mbt 1 450 760") +
        (Order 35 36 "Contention.Move 415 845") + (Order 35.5 37 "Contention.Move 535 845") + @("55=Shot", "56=Contention.TreadReport")
    $run = Invoke-ContentionCapture -Out (Join-Path $Out "viewer1") -Name "tread" -Schedule $s -ShotNames @("as_player1") `
        -Seconds 58 -GameArgs ($vale + @("-UseFixedTimeStep", "-FPS=60", "-ini:Game:[/Script/Contention.ContentionOrderSettings]:LocalPlayer=1")) `
        -LogPattern $pattern -Engine $Engine
    Write-Output "== player 1: $($run.Stills.Count) stills"
    Summary $run.Log
}
if ($Set -eq "frametime") {
    New-Item -ItemType Directory -Force -Path $Out | Out-Null
    function Volley([double]$t) {
        $v = @()
        foreach ($k in 0..7) {
            foreach ($d in @(@(-14, 6), @(-5, 14), @(6, 9), @(15, 18))) {
                $v += "$(F ($t + 0.5 * $k))=Contention.FxImpact mortar_81 $(F (420 + $d[0])) $(F (720 + $d[1]))"
            }
        }
        return $v
    }
    $s = @("2=showhud") + (Fleet 20) + (View 24 420 700 40) + @("30=Contention.FrameWindow 5 drive40", "35.5=Contention.TreadReport") +
        (View 36 420 700 150) + @("41=Contention.FrameWindow 5 drive150", "46.5=Contention.TreadReport") + (View 47 420 720 40) +
        @("52=Contention.FrameWindow 5 volley40") + (Volley 52) + @("57.5=Contention.TreadReport") + (View 58 360 720 40) +
        @("60=Contention.CameraTo 5 460 760 40 -90 -42.18", "60=Contention.FrameWindow 5 pan40", "65.5=Contention.TreadReport", "66=Shot")
    $lines = @()
    for ($n = 1; $n -le $Rounds; $n++) {
        $k = ($n - 1) % 3
        $modes = @(@(0, 2, 1), @(2, 1, 0), @(1, 0, 2))[$k]
        foreach ($mode in $modes) {
            $run = Invoke-ContentionCapture -Out (Join-Path $Out "mode$($mode)_$n") -Name "frametime" -Schedule (@("1=Contention.Tread $mode") + $s) `
                -ShotNames @("end40") -Seconds 68 -MaxFps 0 -GameArgs $vale -LogPattern $pattern -Engine $Engine
            $text = Get-Content $run.Log -Raw
            foreach ($w in @("drive40", "drive150", "volley40", "pan40")) {
                $re = "Frame window ${w}: \d+ frames, mean ([0-9.]+) ms \([0-9.]+ fps\), p95 ([0-9.]+) ms, worst ([0-9.]+) ms; (GPU mean ([0-9.]+) ms[^;]*|GPU n/a); " +
                    "[^;]*; (game thread mean ([0-9.]+) ms[^;]*|game thread n/a); memory [0-9]+ MiB at the start, peak ([0-9]+) MiB; draw calls mean ([0-9]+)"
                if ($text -notmatch $re) { throw "no '$w' window in $($run.Log)" }
                $gpu = if ($Matches[5]) { $Matches[5] } else { "n/a" }
                $game = if ($Matches[7]) { $Matches[7] } else { "n/a" }
                $lines += "mode $mode $w round ${n}: $($Matches[1]) ms, p95 $($Matches[2]) ms, worst $($Matches[3]) ms, GPU $gpu ms, game thread $game ms, draws $($Matches[9]), peak $($Matches[8]) MiB"
            }
            foreach ($m in [regex]::Matches($text, "Contention\.TreadReport: ([^\r\n]*)")) { $lines += "mode $mode round ${n} report: $($m.Groups[1].Value)" }
            $lines += ("mode {0} round {1}: peak memory {2:n0} MB" -f $mode, $n, $run.PeakMemoryMB)
        }
    }
    $lines | Set-Content (Join-Path $Out "frametime.txt")
    $lines
}
if ($Set -eq "profile") {
    # #1279: the drive40 case of -Set frametime with the CSV profiler on over its window (Saved/Profiling/CSV, copied to -Out as
    # <mode>_<diag>_<round>.csv, every frame's thread and GPU pass times plus the ContentionTread stats), for tools/unreal/tread_frames.py.
    # -Configs "<Contention.Tread>:<Contention.TreadDiag>" pairs, rotated over -Rounds.
    $csvDir = Join-Path (Split-Path (Split-Path $PSScriptRoot)) "Saved\Profiling\CSV"
    $s = @("2=showhud", "2.2=r.GPUCsvStatsEnabled 1") + (Fleet 20) + (View 24 420 700 40) + @("29.5=CsvProfile Start", "30=Contention.FrameWindow 5 drive40",
        "35.3=CsvProfile Stop", "35.5=Contention.TreadReport", "37=Shot")
    $lines = @()
    for ($n = 1; $n -le $Rounds; $n++) {
        $k = ($n - 1) % $Configs.Count
        $order = @($Configs[$k..($Configs.Count - 1)]) + @(if ($k -gt 0) { $Configs[0..($k - 1)] })
        foreach ($config in $order) {
            $mode, $diag = $config -split ':'
            $tag = "${mode}_${diag}_$n"
            $run = Invoke-ContentionCapture -Out (Join-Path $Out $tag) -Name "profile" -Schedule (@("1=Contention.Tread $mode", "1.1=Contention.TreadDiag $diag") + $s) `
                -ShotNames @("end40") -Seconds 39 -MaxFps 0 -GameArgs $vale -LogPattern $pattern -Engine $Engine
            # Exactly one profile from this run (the editor lock keeps any other Unreal process off the machine meanwhile): none means
            # CsvProfile Stop never wrote, more than one that something else profiled into this checkout, and either is refused.
            $csv = @(Get-ChildItem $csvDir -Filter *.csv -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -gt $run.Start })
            if ($csv.Count -ne 1) { throw "$($csv.Count) CSV profiles written during $tag (expected 1) in $csvDir" }
            $csv = $csv[0]
            Copy-Item $csv.FullName (Join-Path $Out "$tag.csv")
            $text = Get-Content $run.Log -Raw
            if ($text -match "Frame window drive40: [^\r\n]*") { $lines += "$tag $($Matches[0])" }
            foreach ($m in [regex]::Matches($text, "Contention\.TreadReport: ([^\r\n]*)")) { $lines += "$tag report: $($m.Groups[1].Value)" }
        }
    }
    $lines | Set-Content (Join-Path $Out "profile.txt")
    $lines
}
if ($Set -eq "strike") {
    New-Item -ItemType Directory -Force -Path $Out | Out-Null
    # Eight ADC tanks (squads 28..35) 15 m apart south of the west lane, each sent north across it (the fine strip, x 321..419).
    $lane = @(300, 315, 330, 345, 360, 375, 390, 405)
    $s = @("2=showhud", "2.1=Contention.Alloy 1")
    for ($k = 0; $k -lt $lane.Count; $k++) { $s += "$(F (20 + 0.1 * $k))=Contention.Order spawn adc_mbt 0 $($lane[$k]) 745" }
    for ($k = 0; $k -lt $lane.Count; $k++) { $s += Order (22 + 0.2 * $k) (28 + $k) "Contention.Move $($lane[$k] + 15) 815" }
    $v = @()
    foreach ($k in 0..7) {
        foreach ($d in @(@(-14, 6), @(-5, 14), @(6, 9), @(15, 18))) { $v += "$(F (52 + 0.5 * $k))=Contention.FxImpact mortar_81 $(F (365 + $d[0])) $(F (775 + $d[1]))" }
    }
    $s += (View 24 360 770 40) + @("30=Contention.FrameWindow 5 drive40", "35.5=Contention.TreadReport") + (View 36 360 780 150) +
        @("41=Contention.FrameWindow 5 drive150", "46.5=Contention.TreadReport") + (View 47 370 785 40) + @("52=Contention.FrameWindow 5 volley40") + $v +
        @("57.5=Contention.TreadReport") + (View 58 330 785 40) +
        @("60=Contention.CameraTo 5 410 790 40 -90 -42.18", "60=Contention.FrameWindow 5 pan40", "65.5=Contention.TreadReport", "66=Shot")
    $lines = @()
    for ($n = 1; $n -le $Rounds; $n++) {
        $k = ($n - 1) % $StrikeModes.Count
        $order = @($StrikeModes[$k..($StrikeModes.Count - 1)]) + @(if ($k -gt 0) { $StrikeModes[0..($k - 1)] })
        foreach ($mode in $order) {
            $run = Invoke-ContentionCapture -Out (Join-Path $Out "strike$($mode)_$n") -Name "strike" -Schedule (@("1=Contention.TreadStrike $mode") + $s) `
                -ShotNames @("end40_strike$mode") -Seconds 68 -MaxFps 0 -GameArgs $vale -LogPattern $pattern -Engine $Engine
            $text = Get-Content $run.Log -Raw
            foreach ($w in @("drive40", "drive150", "volley40", "pan40")) {
                # Named groups (docs/review-lessons.md 193), the window line as -Set frametime reads it.
                $re = "Frame window ${w}: (?<frames>\d+) frames, mean (?<mean>[0-9.]+) ms \([0-9.]+ fps\), p95 (?<p95>[0-9.]+) ms, worst (?<worst>[0-9.]+) ms; " +
                    "(GPU mean (?<gpu>[0-9.]+) ms[^;]*|GPU n/a); [^;]*; (game thread mean (?<game>[0-9.]+) ms[^;]*|game thread n/a); " +
                    "memory [0-9]+ MiB at the start, peak (?<peak>[0-9]+) MiB; draw calls mean (?<draws>[0-9]+)"
                if ($text -notmatch $re) { throw "no '$w' window in $($run.Log)" }
                $gpu = if ($Matches["gpu"]) { $Matches["gpu"] } else { "n/a" }
                $game = if ($Matches["game"]) { $Matches["game"] } else { "n/a" }
                $lines += "strike $mode $w round ${n}: $($Matches['frames']) frames, $($Matches['mean']) ms, p95 $($Matches['p95']) ms, worst $($Matches['worst']) ms, " +
                    "GPU $gpu ms, game thread $game ms, draws $($Matches['draws']), peak $($Matches['peak']) MiB"
            }
            foreach ($m in [regex]::Matches($text, "Contention\.TreadReport: ([^\r\n]*)")) { $lines += "strike $mode round ${n} report: $($m.Groups[1].Value)" }
            foreach ($m in [regex]::Matches($text, "Battle tick [0-9]+ hash[^\r\n]*")) { $lines += "strike $mode round ${n}: $($m.Value)" }
            $lines += ("strike {0} round {1}: peak memory {2:n0} MB" -f $mode, $n, $run.PeakMemoryMB)
        }
    }
    $lines | Set-Content (Join-Path $Out "strike.txt")
    $lines
}
