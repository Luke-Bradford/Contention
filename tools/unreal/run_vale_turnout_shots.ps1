# Brodek Vale's field entrance and cut pasture (#1188): the material pass (the turnouts' wheel paths and broken turf in the Vale
# ground) and the plant pass (cut, long and leaning grass, regrowth by wetness, roots off traffic and the sim's trees), compared
# separately, before and after, at one real Vale gateway. Off screen, BelowNormal (ContentionCapture.ps1, #461); the change is about
# the battle map, so these runs load brodek_vale with scenario valley. Take the editor lock first (Saved/Court/Editor.lock).
# Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_vale_turnout_shots.ps1 -Out D:\Contention\work\1188\shots -Set shots
#   & tools/unreal/run_vale_turnout_shots.ps1 -Out D:\Contention\work\1188\frametime -Set frametime [-Rounds 3]
# The gateway: -X, -Y (sim metres; default strip_11's opening onto the west lane, from the "Vale turnout" log lines), looked at
# north-up (yaw -90) at Codex's pitches (150 m at -52.78 deg, 40 m at -42.18 deg).
# -Set shots: two runs, "plants" (the plant pass on) and "noplants" (-ContentionNoPasture). In each the material pass is shown on
#   then off at the same frame (Contention.ValeTraffic 1 / 0), so a pair differs only in the ground. Fixed 1/60 s steps.
#     g150_on/off, g40_on/off   still views
#     pan_on_1..3, pan_off_1..3 a 60 m pan at 40 m over 8 s, three frames a second apart, material on then off (in motion)
#     return40                  after flying to the village centre at 150 m and back (camera return: culling and streaming)
#     night40, nightfire40      a moonlit stand-in (Contention.LightRig overcast with sun, sky and EV turned down), then a brewed-up
#                               wreck beside the gateway lighting the ground
#     fire40                    the same wreck by day
#     volley40, volley150       six 81 mm blasts round the gateway every 0.5 s (Contention.FxImpact), at each height
#   Two rifle squads and an MBT are put in the field by the gateway at 10 s, so the views have units in them.
# -Set frametime: uncapped, real time step; four ways alternated -Rounds times (shared machine: compare medians, not runs):
#   before (-ContentionNoPasture -ContentionNoTurnoutGround), ground (-ContentionNoPasture), plants (-ContentionNoTurnoutGround),
#   both. Windows of 5 wall seconds: quiet150, volley150, quiet40, volley40. Lines "<way> <window> round n: <mean> ms, p95 <ms>,
#   GPU <ms>, game thread <ms>, draws <n>" and the peak memory go to frametime.txt.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("shots", "frametime")][string]$Set = "shots",
    [ValidateRange(1, 6)][int]$Rounds = 3,
    [ValidateRange(1, 1023)][double]$X = 381,
    [ValidateRange(1, 1023)][double]$Y = 786,
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

$vale = @("-ContentionMap=brodek_vale", "-ContentionScenario=valley")
$pattern = "fps|hash|Vale turnout|Vale traffic|Vale pasture|Vale ground|Vale planting|ground cover|ValeTraffic|LightRig|Frame window|Error"
$inv = [System.Globalization.CultureInfo]::InvariantCulture
function F([double]$v) { return $v.ToString("0.###", $inv) }
function View([double]$t, [double]$x, [double]$y, [int]$height) {
    $pitch = if ($height -ge 150) { "-52.78" } else { "-42.18" }
    return @("$(F $t)=Contention.CameraPreset off", "$(F ($t + 0.3))=Contention.CameraLook $(F $x) $(F $y) -90",
        "$(F ($t + 0.6))=Contention.CameraHeight $height", "$(F ($t + 0.9))=Contention.CameraPitch $pitch")
}
# Six 81 mm blasts round the gateway every 0.5 s for 4 s from $t.
function Volley([double]$t) {
    $s = @()
    foreach ($k in 0..8) {
        foreach ($d in @(@(-14, 6), @(-5, 14), @(6, 9), @(15, 18), @(-9, 24), @(10, 28))) {
            $s += "$(F ($t + 0.5 * $k))=Contention.FxImpact mortar_81 $(F ($X + $d[0])) $(F ($Y + $d[1]))"
        }
    }
    return $s
}
$units = @("10=Contention.Order spawn adc_rifle_squad 0 $(F ($X - 8)) $(F ($Y + 12))", "10.2=Contention.Order spawn adc_rifle_squad 0 $(F ($X + 9)) $(F ($Y + 16))",
    "10.4=Contention.Order spawn adc_mbt 0 $(F ($X + 2)) $(F ($Y + 22))")

if ($Set -eq "shots") {
    $s = @("2=showhud") + $units +
        (View 40 $X $Y 150) + @("46=Shot", "46.5=Contention.ValeTraffic 0", "47.5=Shot", "48=Contention.ValeTraffic 1") +
        (View 49 $X $Y 40) + @("55=Shot", "55.5=Contention.ValeTraffic 0", "56.5=Shot", "57=Contention.ValeTraffic 1") +
        @("58=Contention.CameraLook $(F ($X - 30)) $(F $Y) -90", "59=Contention.CameraTo 8 $(F ($X + 30)) $(F $Y) 40 -90 -42.18",
            "61=Shot", "62=Shot", "63=Shot",
            "68=Contention.ValeTraffic 0", "68.5=Contention.CameraLook $(F ($X - 30)) $(F $Y) -90", "69=Contention.CameraTo 8 $(F ($X + 30)) $(F $Y) 40 -90 -42.18",
            "71=Shot", "72=Shot", "73=Shot", "78=Contention.ValeTraffic 1",
            "79=Contention.CameraTo 3 512 512 150 -90 -52.78", "84=Contention.CameraTo 3 $(F $X) $(F $Y) 40 -90 -42.18", "89=Shot",
            "90=Contention.LightRig overcast sun=0.3 sky=0.04 ev=-2", "93=Shot",
            "94=Contention.FxWreck brew $(F ($X + 7)) $(F ($Y + 10))", "100=Shot", "101=Contention.LightRig off", "104=Shot") +
        (Volley 106) + @("107.6=Shot") + (View 111 $X $Y 150) + (Volley 113) + @("114.6=Shot")
    $names = @("g150_on", "g150_off", "g40_on", "g40_off", "pan_on_1", "pan_on_2", "pan_on_3", "pan_off_1", "pan_off_2", "pan_off_3",
        "return40", "night40", "nightfire40", "fire40", "volley40", "volley150")
    foreach ($way in @(@{ Name = "plants"; Extra = @() }, @{ Name = "noplants"; Extra = @("-ContentionNoPasture") })) {
        $null = Invoke-ContentionCapture -Out (Join-Path $Out $way.Name) -Name $way.Name -Schedule $s -ShotNames $names -Seconds 117 `
            -GameArgs ($vale + @("-UseFixedTimeStep", "-FPS=60") + $way.Extra) -LogPattern $pattern -Engine $Engine
    }
}
if ($Set -eq "frametime") {
    New-Item -ItemType Directory -Force -Path $Out | Out-Null
    $s = @("2=showhud") + $units + (View 40 $X $Y 150) + @("46=Contention.FrameWindow 5 quiet150", "53=Contention.FrameWindow 5 volley150") +
        (Volley 52.5) + (View 60 $X $Y 40) + @("66=Contention.FrameWindow 5 quiet40", "73=Contention.FrameWindow 5 volley40") + (Volley 72.5) +
        @("80=Shot")
    $ways = @(@{ Name = "before"; Extra = @("-ContentionNoPasture", "-ContentionNoTurnoutGround") },
        @{ Name = "ground"; Extra = @("-ContentionNoPasture") }, @{ Name = "plants"; Extra = @("-ContentionNoTurnoutGround") },
        @{ Name = "both"; Extra = @() })
    $lines = @()
    for ($n = 1; $n -le $Rounds; $n++) {
        foreach ($way in $ways) {
            $run = Invoke-ContentionCapture -Out (Join-Path $Out "$($way.Name)_$n") -Name "frametime" -Schedule $s -ShotNames @("end40") `
                -Seconds 82 -MaxFps 0 -GameArgs ($vale + $way.Extra) -LogPattern $pattern -Engine $Engine
            $text = Get-Content $run.Log -Raw
            foreach ($w in @("quiet150", "volley150", "quiet40", "volley40")) {
                $re = "Frame window ${w}: \d+ frames, mean ([0-9.]+) ms \([0-9.]+ fps\), p95 ([0-9.]+) ms, worst [0-9.]+ ms; (GPU mean ([0-9.]+) ms[^;]*|GPU n/a); " +
                    "[^;]*; (game thread mean ([0-9.]+) ms[^;]*|game thread n/a); memory [0-9]+ MiB at the start, peak ([0-9]+) MiB; draw calls mean ([0-9]+)"
                if ($text -notmatch $re) { throw "no '$w' window in $($run.Log)" }
                $gpu = if ($Matches[4]) { $Matches[4] } else { "n/a" }
                $game = if ($Matches[6]) { $Matches[6] } else { "n/a" }
                $lines += "$($way.Name) $w round ${n}: $($Matches[1]) ms, p95 $($Matches[2]) ms, GPU $gpu ms, game thread $game ms, draws $($Matches[8]), peak $($Matches[7]) MiB"
            }
            $lines += ("{0} round {1}: peak memory {2:n0} MB" -f $way.Name, $n, $run.PeakMemoryMB)
        }
    }
    $lines | Set-Content (Join-Path $Out "frametime.txt")
    $lines
}
