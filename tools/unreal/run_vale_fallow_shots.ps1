# Brodek Vale ground trial (#1283): Codex's Fallow delivery (Saved/Court/Fallow916Kit, tools/art/court/FALLOW.md) against the default
# ground (Furrow916Kit since #1234). Fallow is Codex's Silt maps (wet wheel tracks on the lanes) with the five idle strips (strip_3, 7,
# 11, 16, 20) redrawn, so against Furrow those two things differ in the two maps (the moisture channel is the same); everything else,
# the material, the scans, the traffic and track passes and moisture.bin, is the same. Off screen, BelowNormal (ContentionCapture.ps1,
# #461); the change is about the battle map, so these runs load brodek_vale with scenario valley. Take the editor lock first
# (Saved/Court/Editor.lock). Look only: the sim reads none of it, and every run logs its battle hashes.
# Needs Fallow imported as a variant beside the default maps (import_vale_ground.py, checked against tools/art/court/fallow_release.json):
#   CONTENTION_VALE_GROUND=<main checkout>/Saved/Court/Fallow916Kit  CONTENTION_VALE_GROUND_VARIANT=Fallow
# Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_vale_fallow_shots.ps1 -Out D:\Contention\work\1283\plots -Set plots
#   & tools/unreal/run_vale_fallow_shots.ps1 -Out D:\Contention\work\1283\lane -Set lane
#   & tools/unreal/run_vale_fallow_shots.ps1 -Out D:\Contention\work\1283\battle -Set battle
#   & tools/unreal/run_vale_fallow_shots.ps1 -Out D:\Contention\work\1283\frametime -Set frametime [-Rounds 4] [-Variant Furrow]
# North up (yaw -90) at the #1188 pitches (150 m at -52.78 deg, 40 m at -42.18 deg); fixed 1/60 s steps for the stills.
#
# A pair (as #1234) is two stills one or two frames apart: the default ground, then Contention.ValeGround Fallow and a still in the
# next frame, then the default again. Both deliveries are held fully resident (Contention.ValeGround hold) for the whole run.
# -Set plots: the five idle strips, each from 150 m and 40 m on its most inland point (furthest from its edges), under the
#   Contention.LightRig overcast and lowsun (16 deg) presets (each locks the exposure), a pair per view: <plot>_<h>_<light>_<ground>.
#   An ADC tank drives 40 m west to east through the 40 m view of strips 3, 7, 11 and 20 from 12 s, so the track layer (#1235) has
#   prints there; strip_16 has none (the scenario's EDP line stands 40 m north of it). Two runs on the same timeline: tread1
#   (Contention.Tread 1, the default: both heights) and tread0 (Contention.Tread 0: hull level, no prints; the 40 m views only, the
#   150 m slots are kept empty so every still lands on the same tick as in tread1).
# -Set lane: the west lane cameras of #1234 and #1235 under the level's own light, a pair each: g150 and g40 on the turnout (381, 786)
#   with #1188's units, t40 on the stopped tank at (362, 781) and t150 on (370, 785). The tank is #1235's: spawned at Codex's start
#   (352, 775) at 9 s, before the units, turned due south at 32 s, driven toward (381, 790), stopped at 42 s.
# -Set battle: the same fitted tank, stopped on its approach, 40 m, Fallow drawn (-ContentionValeGround=Fallow), level light; per
#   render setting a 1.5 s frame window and a still, 2.2 s after the change (TSR history and shadow pages settle): base (the project's
#   epic values; r.ScreenPercentage 0 is the engine's automatic scale, about 73 % at 1080p), shadow (virtual shadow maps one
#   resolution step finer, r.Shadow.Virtual.ResolutionLodBiasDirectional -2.5, and the engine's cinematic 16 rays x 8 samples),
#   history (TSR history at 200 % of the screen, the engine's epic value; the project keeps 100 %, #721), native
#   (r.ScreenPercentage 100), all three, noaa (r.AntiAliasingMethod 0: no temporal AA, the raw aliasing; a diagnosis still, not a
#   setting to ship), base2 (all restored). The cvars' values at the start are logged (a cvar typed alone).
# -Set frametime: as #1234: uncapped, real time step; default and Fallow (-ContentionValeGround; -Variant names another imported
#   variant, e.g. Furrow, whose maps are the default's bytes: a control for the variant path itself) alternated -Rounds times (shared
#   machine: compare medians). Windows of 5 wall seconds at the turnout: quiet150, volley150, quiet40, volley40, each followed by a
#   Contention.ValeGround report. Lines go to frametime.txt.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("plots", "lane", "battle", "frametime")][string]$Set = "plots",
    [ValidateRange(1, 8)][int]$Rounds = 4,
    [ValidatePattern("^[A-Za-z0-9]{1,24}\z")][string]$Variant = "Fallow",
    [ValidateSet("tread1", "tread0")][string[]]$Runs = @("tread1", "tread0"),
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

$X = 381; $Y = 786 # strip_11's gateway onto the west lane (#1188's "Vale turnout" log line)
$vale = @("-ContentionMap=brodek_vale", "-ContentionScenario=valley")
$pattern = "fps|hash|Vale ground|ValeGround|LightRig|Contention.Tread|Track contact: layer|Vehicle damage|Frame window|r\.[A-Za-z.]+ = |Error"
$inv = [System.Globalization.CultureInfo]::InvariantCulture
function F([double]$v) { return $v.ToString("0.###", $inv) }
function View([double]$t, [double]$x, [double]$y, [int]$height) {
    $pitch = if ($height -ge 150) { "-52.78" } else { "-42.18" }
    return @("$(F $t)=Contention.CameraPreset off", "$(F ($t + 0.3))=Contention.CameraLook $(F $x) $(F $y) -90",
        "$(F ($t + 0.6))=Contention.CameraHeight $height", "$(F ($t + 0.9))=Contention.CameraPitch $pitch")
}
$def = "Contention.ValeGround default"; $fal = "Contention.ValeGround Fallow"
# A pair at $t: a still on the default ground, then Fallow and a still in the next frame (0.02 s is more than one 1/60 s step, so the
# switch never lands in the first still's frame), then the default again after the second still's frame.
function Pair([double]$t) {
    return @("$(F $t)=Shot", "$(F ($t + 0.02))=$fal", "$(F ($t + 0.02))=Shot", "$(F ($t + 0.05))=$def")
}
function Order([double]$t, [int]$squad, [string]$what) {
    return @("$(F $t)=Contention.Select $squad", "$(F ($t + 0.05))=$what", "$(F ($t + 0.1))=Contention.Select")
}
$hold = @("3=Contention.ValeGround hold default 600", "3.1=Contention.ValeGround hold Fallow 600", "4=$def")
function Summary($log) {
    Get-Content $log | Select-String "Battle tick [0-9]+ hash|Track contact: layer|Vehicle damage: soldier|r\.[A-Za-z.]+ = |fps" |
        ForEach-Object { $_.Line -replace '^.*(Display|Warning|Log): ', '' }
}

# The idle strips' most inland points (2 m grid, distance to the strip's edge in data/maps/brodek_vale/map.json: 51, 36, 38, 39, 46 m).
$plots = @(@("strip3", 721, 254), @("strip7", 257, 377), @("strip11", 341, 721), @("strip16", 534, 901), @("strip20", 974, 669))

if ($Set -eq "plots") {
    foreach ($runName in $Runs) {
        $mode = if ($runName -eq "tread1") { 1 } else { 0 }
        $s = @("2=showhud", "2.1=Contention.Tread $mode") + $hold
        # Tanks (squads 28..31: the scenario has 0..27) 20 m west of the plot's point, driven 40 m east.
        $squad = 28
        $k = 0
        foreach ($p in $plots) {
            if ($p[0] -eq "strip16") { continue }
            $s += "$(F (10 + 0.2 * $k))=Contention.Order spawn adc_mbt 0 $($p[1] - 20) $($p[2])"
            $s += Order (12 + 0.3 * $k) $squad "Contention.Move $($p[1] + 20) $($p[2])"
            $squad++; $k++
        }
        # Two names per Pair, one per Shot. Invoke-ContentionCapture refuses a run whose -ShotNames count differs from the schedule's
        # Shot entries, and names nothing if the game wrote fewer stills, so a missed still cannot misname the files.
        $names = @()
        $t = 30
        foreach ($light in @("overcast", "lowsun")) {
            $s += "$(F ($t - 1))=Contention.LightRig $light"
            foreach ($p in $plots) {
                foreach ($h in @(150, 40)) {
                    if ($mode -eq 1 -or $h -eq 40) {
                        $s += (View $t $p[1] $p[2] $h) + (Pair ($t + 5))
                        $names += @("$($p[0])_$($h)_$($light)_default", "$($p[0])_$($h)_$($light)_fallow")
                    }
                    $t += 7
                }
            }
        }
        $s += @("$(F $t)=Contention.TreadReport")
        $run = Invoke-ContentionCapture -Out (Join-Path $Out $runName) -Name $runName -Schedule $s -ShotNames $names -Seconds ([int]$t + 2) `
            -GameArgs ($vale + @("-UseFixedTimeStep", "-FPS=60")) -LogPattern $pattern -Engine $Engine
        Write-Output "== plots $runName ($($run.WallSeconds) s wall): $($run.Stills.Count) stills"
        Summary $run.Log
    }
}

# #1235's tank: spawned at Codex's start, a pivot due south, then on toward (381, 790) and stopped at 42 s.
$X0 = 352; $Y0 = 775; $X1 = 381; $Y1 = 790
$tank = @("30=Contention.Order spawn adc_mbt 0 $X0 $Y0") + (Order 32 28 "Contention.Face $X0 $($Y0 - 50)") + (Order 37 28 "Contention.Move $X1 $Y1") +
    (Order 42 28 "Contention.Stop")

if ($Set -eq "lane") {
    # #1188's units by the gateway, as in #1234.
    $units = @("10=Contention.Order spawn adc_rifle_squad 0 $(F ($X - 8)) $(F ($Y + 12))", "10.2=Contention.Order spawn adc_rifle_squad 0 $(F ($X + 9)) $(F ($Y + 16))",
        "10.4=Contention.Order spawn adc_mbt 0 $(F ($X + 2)) $(F ($Y + 22))")
    # The tank is spawned first (9 s), so it is squad 28 as in the battle set; ordering a squad spawned after #1188's units by its
    # assumed index (31) moved nothing (the run's track report said 0 printed).
    $laneTank = @("9=Contention.Order spawn adc_mbt 0 $X0 $Y0") + (Order 32 28 "Contention.Face $X0 $($Y0 - 50)") + (Order 37 28 "Contention.Move $X1 $Y1") +
        (Order 42 28 "Contention.Stop")
    $s = @("2=showhud") + $hold + $units + $laneTank
    $names = @()
    $t = 38
    foreach ($v in @(@("t40", 362, 781, 40), @("t150", 370, 785, 150), @("g150", $X, $Y, 150), @("g40", $X, $Y, 40))) {
        $s += (View $t $v[1] $v[2] $v[3]) + (Pair ($t + 6))
        $names += @("$($v[0])_default", "$($v[0])_fallow")
        $t += 7
    }
    $s += @("$(F $t)=Contention.TreadReport")
    $run = Invoke-ContentionCapture -Out $Out -Name "lane" -Schedule $s -ShotNames $names -Seconds ([int]$t + 2) `
        -GameArgs ($vale + @("-UseFixedTimeStep", "-FPS=60")) -LogPattern $pattern -Engine $Engine
    Write-Output "== lane ($($run.WallSeconds) s wall): $($run.Stills.Count) stills"
    Summary $run.Log
}

if ($Set -eq "battle") {
    $cvars = @("r.ScreenPercentage", "r.AntiAliasingMethod", "r.TSR.History.ScreenPercentage", "r.Shadow.Virtual.ResolutionLodBiasDirectional",
        "r.Shadow.Virtual.SMRT.RayCountDirectional", "r.Shadow.Virtual.SMRT.SamplesPerRayDirectional", "sg.ShadowQuality", "sg.AntiAliasingQuality")
    $s = @("2=showhud") + (View 3 362 781 40) + $tank
    for ($k = 0; $k -lt $cvars.Count; $k++) { $s += "$(F (5 + 0.1 * $k))=$($cvars[$k])" }
    # Settings as [name, commands]. $base is the project's epic level (Config/DefaultScalability.ini) with TSR and the engine's automatic
    # screen percentage (r.ScreenPercentage 0); the run logs the values it started with, to check that. Each setting is applied at t,
    # measured over a 1.5 wall-second Contention.FrameWindow from t + 0.5 (on the fixed step the game clock never runs ahead of the wall
    # clock, so the window has closed by t + 2), and shot at t + 2.2, outside the window; the next setting's commands undo it.
    # The last still comes before the sim knocks the tank out (tick 1216, 60.8 s, in #1235's runs).
    $base = @("r.Shadow.Virtual.ResolutionLodBiasDirectional -1.5", "r.Shadow.Virtual.SMRT.RayCountDirectional 4",
        "r.Shadow.Virtual.SMRT.SamplesPerRayDirectional 4", "r.TSR.History.ScreenPercentage 100", "r.AntiAliasingMethod 4", "r.ScreenPercentage 0")
    $shadow = @("r.Shadow.Virtual.ResolutionLodBiasDirectional -2.5", "r.Shadow.Virtual.SMRT.RayCountDirectional 16", "r.Shadow.Virtual.SMRT.SamplesPerRayDirectional 8")
    $history = @("r.TSR.History.ScreenPercentage 200")
    $native = @("r.ScreenPercentage 100")
    $settings = @(@("base", @()), @("shadow", $shadow), @("history", $history), @("native", $native), @("all", ($shadow + $history + $native)),
        @("noaa", @("r.AntiAliasingMethod 0")), @("base2", @()))
    $names = @()
    $t = 43
    foreach ($cfg in $settings) {
        # The project's values first, then this setting's a few frames later (no two values of one cvar in the same frame).
        if ($cfg[0] -ne "base") {
            foreach ($c in $base) { $s += "$(F $t)=$c" }
            foreach ($c in $cfg[1]) { $s += "$(F ($t + 0.05))=$c" }
        }
        $s += @("$(F ($t + 0.5))=Contention.FrameWindow 1.5 $($cfg[0])", "$(F ($t + 2.2))=Shot")
        $names += "battle_$($cfg[0])"
        $t += 2.5
    }
    $run = Invoke-ContentionCapture -Out $Out -Name "battle" -Schedule $s -ShotNames $names -Seconds ([int]$t + 2) `
        -GameArgs ($vale + @("-UseFixedTimeStep", "-FPS=60", "-ContentionValeGround=Fallow")) -LogPattern $pattern -Engine $Engine
    Write-Output "== battle ($($run.WallSeconds) s wall): $($run.Stills.Count) stills"
    Summary $run.Log
    Get-Content $run.Log | Select-String "Frame window " | ForEach-Object { $_.Line -replace '^.*Display: ', '' }
}

if ($Set -eq "frametime") {
    New-Item -ItemType Directory -Force -Path $Out | Out-Null
    $units = @("10=Contention.Order spawn adc_rifle_squad 0 $(F ($X - 8)) $(F ($Y + 12))", "10.2=Contention.Order spawn adc_rifle_squad 0 $(F ($X + 9)) $(F ($Y + 16))",
        "10.4=Contention.Order spawn adc_mbt 0 $(F ($X + 2)) $(F ($Y + 22))")
    function Volley([double]$t) {
        $v = @()
        foreach ($k in 0..8) {
            foreach ($d in @(@(-14, 6), @(-5, 14), @(6, 9), @(15, 18), @(-9, 24), @(10, 28))) { # #1188's volley
                $v += "$(F ($t + 0.5 * $k))=Contention.FxImpact mortar_81 $(F ($X + $d[0])) $(F ($Y + $d[1]))"
            }
        }
        return $v
    }
    $s = @("2=showhud") + $units + (View 40 $X $Y 150) + @("46=Contention.FrameWindow 5 quiet150", "51.5=Contention.ValeGround",
        "53=Contention.FrameWindow 5 volley150") + (Volley 52.5) + @("58.5=Contention.ValeGround") + (View 60 $X $Y 40) +
        @("66=Contention.FrameWindow 5 quiet40", "71.5=Contention.ValeGround", "73=Contention.FrameWindow 5 volley40") + (Volley 72.5) +
        @("78.5=Contention.ValeGround", "80=Shot")
    $lines = @()
    for ($n = 1; $n -le $Rounds; $n++) {
        # Alternate which goes first, so neither always follows the other's warm caches.
        $ways = if ($n % 2) { @("default", $Variant) } else { @($Variant, "default") }
        foreach ($way in $ways) {
            $run = Invoke-ContentionCapture -Out (Join-Path $Out "$($way)_$n") -Name "frametime" -Schedule $s -ShotNames @("end40") `
                -Seconds 82 -MaxFps 0 -GameArgs ($vale + @("-ContentionValeGround=$way")) -LogPattern $pattern -Engine $Engine
            $text = Get-Content $run.Log -Raw
            if ($text -notmatch "Map view: Vale ground maps $way \(-ContentionValeGround\)") { throw "$($run.Log) did not draw $way" }
            foreach ($w in @("quiet150", "volley150", "quiet40", "volley40")) {
                # Named groups, so a group added to the pattern cannot shift the others.
                $re = "Frame window ${w}: \d+ frames, mean (?<mean>[0-9.]+) ms \([0-9.]+ fps\), p95 (?<p95>[0-9.]+) ms, worst [0-9.]+ ms; " +
                    "(?:GPU mean (?<gpu>[0-9.]+) ms[^;]*|GPU n/a); [^;]*; (?:game thread mean (?<game>[0-9.]+) ms[^;]*|game thread n/a); " +
                    "memory [0-9]+ MiB at the start, peak (?<peak>[0-9]+) MiB; draw calls mean (?<draws>[0-9]+)"
                if ($text -notmatch $re) { throw "no '$w' window in $($run.Log)" }
                $gpu = if ($Matches["gpu"]) { $Matches["gpu"] } else { "n/a" }
                $game = if ($Matches["game"]) { $Matches["game"] } else { "n/a" }
                $lines += "$way $w round ${n}: $($Matches['mean']) ms, p95 $($Matches['p95']) ms, GPU $gpu ms, game thread $game ms, draws $($Matches['draws']), peak $($Matches['peak']) MiB"
            }
            foreach ($m in [regex]::Matches($text, "Contention\.ValeGround: (maps [^\r\n]*)")) { $lines += "$way round ${n} report: $($m.Groups[1].Value)" }
            $lines += ("{0} round {1}: peak memory {2:n0} MB" -f $way, $n, $run.PeakMemoryMB)
        }
    }
    $lines | Set-Content (Join-Path $Out "frametime.txt")
    $lines
}
