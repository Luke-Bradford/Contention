# Brodek Vale ground trial (#1234): Codex's Furrow delivery (Saved/Court/Furrow916Kit, tools/art/court/FURROW.md) against the
# Organic ground (the default until this trial promoted Furrow), and a rut tint trial at strip_11's turnout. Off screen, BelowNormal (ContentionCapture.ps1, #461); the
# change is about the battle map, so these runs load brodek_vale with scenario valley. Take the editor lock first
# (Saved/Court/Editor.lock). Look only: the sim reads none of it, and every run logs its battle hash.
# Needs both deliveries imported as variants beside the default maps (import_vale_ground.py with CONTENTION_VALE_GROUND_VARIANT):
#   Organic  CONTENTION_VALE_GROUND=<main checkout>/Saved/Court/Organic
#   Furrow   CONTENTION_VALE_GROUND=<main checkout>/Saved/Court/Furrow916Kit
# Both go through the same M_ValeGround (scans, traffic pass, tints) at the same size and format; only the two maps differ.
# Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_vale_furrow_shots.ps1 -Out D:\Contention\work\1234\shots -Set shots
#   & tools/unreal/run_vale_furrow_shots.ps1 -Out D:\Contention\work\1234\tint -Set tint
#   & tools/unreal/run_vale_furrow_shots.ps1 -Out D:\Contention\work\1234\frametime -Set frametime [-Rounds 4]
# North up (yaw -90) at the #1188 pitches (150 m at -52.78 deg, 40 m at -42.18 deg); fixed 1/60 s steps for the stills.
#
# A pair is two stills one or two frames apart (16-33 ms; the sim steps every 50 ms): the first with one setting, then the switch
# and the second still in the next frame, then the switch back. Every pair's two stills are taken from the same camera, tick and
# units. Both deliveries' maps are held fully resident (Contention.ValeGround hold) while the pairs are taken: a map swapped in
# mid-run is otherwise still streaming in. The camera-return views come after the hold has ended, so they show the streamer.
# -Set shots: one run, the traffic pass on, the material's tints; <view>_organic and <view>_furrow:
#     g150, g40            the turnout at (381, 786)
#     pan1..pan3           a 60 m pan at 40 m over 8 s, a pair at each of three points (in motion)
#     blast40, blast150    81 mm blasts on each side of the verge, the lane side (393, 796) and the field side (370, 776), 0.6 s after
#     soil40, soil150      the southeast corner of the ploughed field strip_12 (463, 670)
#     fallow40, fallow150  the fallow field strip_11, south of the lane (335, 745)
#     puddle_w, puddle_e   the lane's puddles west (362, 787) and east (425, 800) of the turnout at 40 m (report, not redrawn)
#     return_furrow, return_organic   each delivery drawn alone, the camera flown to the village centre at 150 m and back to the
#                          turnout at 40 m (compare with g40_*)
#   Two rifle squads and an MBT stand by the gateway from 10 s, where #1188 put them.
# -Set tint: one run on the default ground (Organic when it was taken; Furrow since #1234) at the turnout; per light and height three stills: the traffic pass with the
#   material's tints (old), with the trial tints RutTint (0.48, 0.42, 0.37) and ApronTint (1.14, 1.07, 0.98) (new), and the
#   pass off (off, for the rut contrast). Lights: the level's own (overcast), Contention.LightRig lowsun (16 deg) and noon
#   (lowsun at 60 deg, EV 13.5). The 40 m view has the lane's wet wheel marks and the dry field in one frame.
# -Set frametime: uncapped, real time step; Organic and Furrow (-ContentionValeGround) alternated -Rounds times (shared machine:
#   compare medians, not runs). Windows of 5 wall seconds: quiet150, volley150, quiet40, volley40, each followed by a
#   Contention.ValeGround report (the maps' resident mips and memory, the RHI's texture memory). Lines go to frametime.txt.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("shots", "tint", "frametime")][string]$Set = "shots",
    [ValidateRange(1, 8)][int]$Rounds = 4,
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

$X = 381; $Y = 786 # strip_11's gateway onto the west lane (#1188's "Vale turnout" log line)
$vale = @("-ContentionMap=brodek_vale", "-ContentionScenario=valley")
$pattern = "fps|hash|Vale ground|ValeGround|Vale traffic|LightRig|Frame window|Error"
$inv = [System.Globalization.CultureInfo]::InvariantCulture
function F([double]$v) { return $v.ToString("0.###", $inv) }
function View([double]$t, [double]$x, [double]$y, [int]$height) {
    $pitch = if ($height -ge 150) { "-52.78" } else { "-42.18" }
    return @("$(F $t)=Contention.CameraPreset off", "$(F ($t + 0.3))=Contention.CameraLook $(F $x) $(F $y) -90",
        "$(F ($t + 0.6))=Contention.CameraHeight $height", "$(F ($t + 0.9))=Contention.CameraPitch $pitch")
}
# A pair at $t: a still with $a set, then $b set and a still in the next frame (0.02 s is more than one 1/60 s step, so the switch
# never lands in the first still's frame), then $a again after the second still's frame.
function Pair([double]$t, [string]$a, [string]$b) {
    return @("$(F $t)=Shot", "$(F ($t + 0.02))=$b", "$(F ($t + 0.02))=Shot", "$(F ($t + 0.05))=$a")
}
function Blasts([double]$t) {
    return @("$(F $t)=Contention.FxImpact mortar_81 393 796", "$(F $t)=Contention.FxImpact mortar_81 370 776")
}
# #1188's units and places, so these views can be laid beside its stills.
$units = @("10=Contention.Order spawn adc_rifle_squad 0 $(F ($X - 8)) $(F ($Y + 12))", "10.2=Contention.Order spawn adc_rifle_squad 0 $(F ($X + 9)) $(F ($Y + 16))",
    "10.4=Contention.Order spawn adc_mbt 0 $(F ($X + 2)) $(F ($Y + 22))")

if ($Set -eq "shots") {
    $org = "Contention.ValeGround Organic"; $fur = "Contention.ValeGround Furrow"
    # Both held resident from 3 s to 123 s; Organic drawn from 4 s. One view every 8 s: 5 s to settle after the camera moves.
    $s = @("2=showhud", "3=Contention.ValeGround hold Organic 120", "3.1=Contention.ValeGround hold Furrow 120", "4=$org") + $units
    $names = @()
    $t = 30
    foreach ($v in @(@("g150", $X, $Y, 150), @("g40", $X, $Y, 40), @("soil40", 463, 670, 40), @("soil150", 463, 670, 150),
            @("fallow40", 335, 745, 40), @("fallow150", 335, 745, 150), @("puddle_w", 362, 787, 40), @("puddle_e", 425, 800, 40))) {
        $s += (View $t $v[1] $v[2] $v[3]) + (Pair ($t + 6) $org $fur)
        $names += @("$($v[0])_organic", "$($v[0])_furrow")
        $t += 8
    }
    # The pan: from 30 m west to 30 m east of the gateway at 40 m over 8 s, a pair at 2, 4 and 6 s.
    $s += @("$(F $t)=Contention.CameraLook $(F ($X - 30)) $(F $Y) -90", "$(F ($t + 0.5))=Contention.CameraHeight 40", "$(F ($t + 0.8))=Contention.CameraPitch -42.18",
        "$(F ($t + 2))=Contention.CameraTo 8 $(F ($X + 30)) $(F $Y) 40 -90 -42.18") + (Pair ($t + 4) $org $fur) + (Pair ($t + 6) $org $fur) + (Pair ($t + 8) $org $fur)
    $names += @("pan1_organic", "pan1_furrow", "pan2_organic", "pan2_furrow", "pan3_organic", "pan3_furrow")
    $t += 12
    # Blasts on each side of the verge, a pair 0.6 s after, at 40 m then 150 m.
    $s += (View $t $X $Y 40) + (Blasts ($t + 5)) + (Pair ($t + 5.6) $org $fur)
    $t += 10
    $s += (View $t $X $Y 150) + (Blasts ($t + 5)) + (Pair ($t + 5.6) $org $fur)
    $names += @("blast40_organic", "blast40_furrow", "blast150_organic", "blast150_furrow")
    $t += 10 # 126 s: the hold (3 s + 120 s) has ended
    # Camera return, each delivery drawn alone: draw it, settle, fly to the village centre at 150 m and back to the turnout at 40 m.
    foreach ($r in @(@("return_furrow", $fur), @("return_organic", $org))) {
        $s += (View $t $X $Y 40) + @("$(F ($t + 1))=$($r[1])", "$(F ($t + 5))=Contention.CameraTo 3 512 512 150 -90 -52.78",
            "$(F ($t + 10))=Contention.CameraTo 3 $(F $X) $(F $Y) 40 -90 -42.18", "$(F ($t + 15))=Shot", "$(F ($t + 15.5))=Contention.ValeGround")
        $names += $r[0]
        $t += 17
    }
    $null = Invoke-ContentionCapture -Out $Out -Name "furrow" -Schedule $s -ShotNames $names -Seconds ([int]$t + 2) `
        -GameArgs ($vale + @("-UseFixedTimeStep", "-FPS=60")) -LogPattern $pattern -Engine $Engine
}
if ($Set -eq "tint") {
    $s = @("2=showhud") + $units
    $names = @()
    $t = 30
    foreach ($light in @(@("overcast", "Contention.LightRig off"), @("lowsun", "Contention.LightRig lowsun"), @("noon", "Contention.LightRig lowsun pitch=-60 ev=13.5"))) {
        foreach ($h in @(40, 150)) {
            $s += (View $t $X $Y $h) + @("$(F ($t + 1))=$($light[1])",
                "$(F ($t + 1.5))=Contention.ValeGroundTint RutTint 0.62 0.56 0.5", "$(F ($t + 1.6))=Contention.ValeGroundTint ApronTint 1.08 1.03 0.96",
                "$(F ($t + 6))=Shot",
                "$(F ($t + 6.02))=Contention.ValeGroundTint RutTint 0.48 0.42 0.37", "$(F ($t + 6.02))=Contention.ValeGroundTint ApronTint 1.14 1.07 0.98",
                "$(F ($t + 6.02))=Shot", "$(F ($t + 6.05))=Contention.ValeTraffic 0", "$(F ($t + 6.05))=Shot", "$(F ($t + 6.1))=Contention.ValeTraffic 1")
            $names += @("$($light[0])$($h)_old", "$($light[0])$($h)_new", "$($light[0])$($h)_off")
            $t += 8
        }
    }
    $null = Invoke-ContentionCapture -Out $Out -Name "tint" -Schedule $s -ShotNames $names -Seconds ([int]$t + 2) `
        -GameArgs ($vale + @("-UseFixedTimeStep", "-FPS=60")) -LogPattern $pattern -Engine $Engine
}
if ($Set -eq "frametime") {
    New-Item -ItemType Directory -Force -Path $Out | Out-Null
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
        $ways = if ($n % 2) { @("Organic", "Furrow") } else { @("Furrow", "Organic") }
        foreach ($way in $ways) {
            $run = Invoke-ContentionCapture -Out (Join-Path $Out "$($way)_$n") -Name "frametime" -Schedule $s -ShotNames @("end40") `
                -Seconds 82 -MaxFps 0 -GameArgs ($vale + @("-ContentionValeGround=$way")) -LogPattern $pattern -Engine $Engine
            $text = Get-Content $run.Log -Raw
            if ($text -notmatch "Map view: Vale ground maps $way \(-ContentionValeGround\)") { throw "$($run.Log) did not draw $way" }
            foreach ($w in @("quiet150", "volley150", "quiet40", "volley40")) {
                $re = "Frame window ${w}: \d+ frames, mean ([0-9.]+) ms \([0-9.]+ fps\), p95 ([0-9.]+) ms, worst [0-9.]+ ms; (GPU mean ([0-9.]+) ms[^;]*|GPU n/a); " +
                    "[^;]*; (game thread mean ([0-9.]+) ms[^;]*|game thread n/a); memory [0-9]+ MiB at the start, peak ([0-9]+) MiB; draw calls mean ([0-9]+)"
                if ($text -notmatch $re) { throw "no '$w' window in $($run.Log)" }
                $gpu = if ($Matches[4]) { $Matches[4] } else { "n/a" }
                $game = if ($Matches[6]) { $Matches[6] } else { "n/a" }
                $lines += "$way $w round ${n}: $($Matches[1]) ms, p95 $($Matches[2]) ms, GPU $gpu ms, game thread $game ms, draws $($Matches[8]), peak $($Matches[7]) MiB"
            }
            foreach ($m in [regex]::Matches($text, "Contention\.ValeGround: (maps [^\r\n]*)")) { $lines += "$way round ${n} report: $($m.Groups[1].Value)" }
            $lines += ("{0} round {1}: peak memory {2:n0} MB" -f $way, $n, $run.PeakMemoryMB)
        }
    }
    $lines | Set-Content (Join-Path $Out "frametime.txt")
    $lines
}
