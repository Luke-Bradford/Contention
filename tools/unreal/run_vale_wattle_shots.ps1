# Brodek Vale with Codex's Wattle916Kit (#1230, tools/art/court/WATTLE.md): the laid hedges and their sheared breach pieces, before
# (-ContentionOldWattle: the dressing set's hedge mass, and sticks and leaves on a breach, as on main) and after, and the frame cost.
# Off screen, BelowNormal (ContentionCapture.ps1, #461); the change is about the battle map, so these runs load brodek_vale with
# scenario valley. Take the editor lock first (Saved/Court/Editor.lock).
# Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_vale_wattle_shots.ps1 -Out D:\Contention\work\1230\probe -Set probe
#   & tools/unreal/run_vale_wattle_shots.ps1 -Out D:\Contention\work\1230\shots -Set shots
#   & tools/unreal/run_vale_wattle_shots.ps1 -Out D:\Contention\work\1230\frametime -Set frametime [-Rounds 3]
# Views (sim metres) at Codex's pitches (150 m at -52.78 deg, 40 m at -42.18 deg):
#   oblique_40/150   hedge_39's west run (442..506, y 497), looked at from the south-west (yaw -50): a section seen at an angle
#   slope_40/150     -SlopeX/-SlopeY: the hedge section whose ground line stands highest above the drawn ground (the "hedge mass" log
#                    line names it), north up
#   gap_40/150       the 3 m gap between hedge_44 and hedge_45 at (492, 594.5), a gap the map has (not a breach), north up
#   open_40          hedge_39's three-cell opening (cells 245..247, 248) just after the engineers' charge, north up
#   cross_40_1/2     the engineer section moving north through it (Contention.Move 493 517 fast, the order of docs/art/vale-hedge.md)
#   open_150         the opening from 150 m after the crossing
#   slope_low        the slope section again, 12 m up at -15 deg: where a floating foot would show
# The section is spawned at (493, 483) at 10 s, selected (-Squad, the valley scenario's 28 forces are squads 0..27) and ordered to
# breach (493, 497) at 12.5 s, as an armed left click (Contention.Breach). When the charge goes off is the sim's: -Set probe logs the
# "Breach" lines; put the blast's game second in -BlastAt. Fixed 1/60 s steps, so both runs see the same frames, and the sim hash lines
# of the two runs must be equal (the kit is presentation only: cover, sight and targeting are the sim's).
# -Set frametime: uncapped, real time step, before and after alternated -Rounds times (shared machine: compare medians, not runs).
#   Windows of 5 wall seconds: hedges150 (the densest hedge country, 375 450 at 150 m), hedges40 (hedge_39 at 40 m), gap40 (the
#   opening at 40 m after the crossing). Lines "<way> <window> round n: <mean> ms, p95 <ms>, GPU <ms>, game thread <ms>, draws <n>,
#   primitives <n>, peak <MiB>" go to frametime.txt.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("probe", "shots", "frametime")][string]$Set = "shots",
    [ValidateRange(1, 6)][int]$Rounds = 3,
    [ValidateRange(0, 200)][int]$Squad = 28,
    [ValidateRange(14, 200)][double]$BlastAt = 47,
    [ValidateRange(1, 1023)][double]$SlopeX = 420,
    [ValidateRange(1, 1023)][double]$SlopeY = 497,
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

$vale = @("-ContentionMap=brodek_vale", "-ContentionScenario=valley")
$pattern = "fps|hash|Vale Wattle|hedge mass|Breach|breach|Selection|Contention.Order|Contention.Move|Frame window|Error"
$inv = [System.Globalization.CultureInfo]::InvariantCulture
function F([double]$v) { return $v.ToString("0.###", $inv) }
function View([double]$t, [double]$x, [double]$y, [int]$height, [double]$yaw = -90, [string]$pitch = "") {
    if ($pitch -eq "") { $pitch = if ($height -ge 150) { "-52.78" } else { "-42.18" } }
    return @("$(F $t)=Contention.CameraPreset off", "$(F ($t + 0.3))=Contention.CameraLook $(F $x) $(F $y) $(F $yaw)",
        "$(F ($t + 0.6))=Contention.CameraHeight $height", "$(F ($t + 0.9))=Contention.CameraPitch $pitch")
}
# The engineer section and its breach of hedge_39 (docs/art/vale-hedge.md: spawned at (493, 483), the charge at (493, 497)).
$breach = @("10=Contention.Order spawn adc_combat_engineers 0 493 483", "12=Contention.Select $Squad", "12.5=Contention.Breach 493 497")
# Through the opening, fast, one second after the blast (the order of vale-hedge.md, there at tick 873 after the gap at 851).
$move = @("$(F ($BlastAt + 1.1))=Contention.Move 493 517 fast")
$ways = @(@{ Name = "after"; Extra = @() }, @{ Name = "before"; Extra = @("-ContentionOldWattle") })

if ($Set -eq "probe") {
    $s = @("2=showhud") + $breach + (View 13 493 497 40) + $move + @("$(F ($BlastAt + 14))=Shot showui")
    $run = Invoke-ContentionCapture -Out $Out -Name "probe" -Schedule $s -ShotNames @("probe") -Seconds ([int]($BlastAt + 17)) `
        -GameArgs ($vale + @("-UseFixedTimeStep", "-FPS=60")) -LogPattern $pattern -Engine $Engine
    Write-Output "log: $($run.Log)"
}
if ($Set -eq "shots") {
    if ($BlastAt -lt 42) { throw "-BlastAt ${BlastAt}: the still views need 13..42 s before the blast" }
    $s = @("2=showhud") + $breach +
        (View 13 470 497 40 -50) + @("17=Shot") + (View 18 470 497 150 -50) + @("22=Shot") +
        (View 23 $SlopeX $SlopeY 40) + @("27=Shot") + (View 28 $SlopeX $SlopeY 150) + @("32=Shot") +
        (View 33 492 594.5 40) + @("37=Shot") + (View 38 492 594.5 150) + @("42=Shot") +
        (View ($BlastAt - 4) 493 497 40) + @("$(F ($BlastAt + 0.8))=Shot") + $move +
        @("$(F ($BlastAt + 7))=Shot", "$(F ($BlastAt + 9))=Shot") +
        (View ($BlastAt + 11) 493 497 150) + @("$(F ($BlastAt + 15))=Shot") +
        (View ($BlastAt + 16) $SlopeX $SlopeY 12 -90 "-15") + @("$(F ($BlastAt + 20))=Shot")
    $names = @("oblique_40", "oblique_150", "slope_40", "slope_150", "gap_40", "gap_150", "open_40", "cross_40_1", "cross_40_2", "open_150",
        "slope_low")
    foreach ($way in $ways) {
        $null = Invoke-ContentionCapture -Out (Join-Path $Out $way.Name) -Name $way.Name -Schedule $s -ShotNames $names `
            -Seconds ([int]($BlastAt + 23)) -GameArgs ($vale + @("-UseFixedTimeStep", "-FPS=60") + $way.Extra) -LogPattern $pattern -Engine $Engine
    }
}
if ($Set -eq "frametime") {
    New-Item -ItemType Directory -Force -Path $Out | Out-Null
    # Real time: the blast's game second is not fixed, so the gap window waits well past it.
    $s = @("2=showhud") + $breach + (View 14 375 450 150) + @("20=Contention.FrameWindow 5 hedges150") +
        (View 27 470 497 40 -50) + @("33=Contention.FrameWindow 5 hedges40") +
        (View ($BlastAt + 20) 493 497 40) + @("$(F ($BlastAt + 26))=Contention.FrameWindow 5 gap40", "$(F ($BlastAt + 33))=Shot")
    $lines = @()
    for ($n = 1; $n -le $Rounds; $n++) {
        foreach ($way in @($ways[1], $ways[0])) {
            $run = Invoke-ContentionCapture -Out (Join-Path $Out "$($way.Name)_$n") -Name "frametime" -Schedule $s -ShotNames @("end40") `
                -Seconds ([int]($BlastAt + 36)) -MaxFps 0 -GameArgs ($vale + $way.Extra) -LogPattern $pattern -Engine $Engine
            $text = Get-Content $run.Log -Raw
            foreach ($w in @("hedges150", "hedges40", "gap40")) {
                $re = "Frame window ${w}: \d+ frames, mean ([0-9.]+) ms \([0-9.]+ fps\), p95 ([0-9.]+) ms, worst [0-9.]+ ms; (GPU mean ([0-9.]+) ms[^;]*|GPU n/a); " +
                    "[^;]*; (game thread mean ([0-9.]+) ms[^;]*|game thread n/a); memory [0-9]+ MiB at the start, peak ([0-9]+) MiB; " +
                    "draw calls mean ([0-9]+), worst [0-9]+, primitives mean ([0-9]+)"
                if ($text -notmatch $re) { throw "no '$w' window in $($run.Log)" }
                $gpu = if ($Matches[4]) { $Matches[4] } else { "n/a" }
                $game = if ($Matches[6]) { $Matches[6] } else { "n/a" }
                $lines += "$($way.Name) $w round ${n}: $($Matches[1]) ms, p95 $($Matches[2]) ms, GPU $gpu ms, game thread $game ms, draws $($Matches[8]), primitives $($Matches[9]), peak $($Matches[7]) MiB"
            }
            $lines += ("{0} round {1}: peak memory {2:n0} MB" -f $way.Name, $n, $run.PeakMemoryMB)
        }
    }
    $lines | Set-Content (Join-Path $Out "frametime.txt")
    $lines
}
