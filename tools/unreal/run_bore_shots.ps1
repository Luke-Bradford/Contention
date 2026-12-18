# Codex's tank gun dust ring and muzzle gas bound to the tank main gun (#1081, Part of #904; tools/unreal/setup_bore.py builds the
# materials). Through the #461 launcher (off screen, below normal priority). Brodek Vale (the slice map, scenario valley,
# -ContentionNoAI); probe and shots on a fixed 1/60 s step so the staged fight plays the same way each run.
#
# Usage (PowerShell, under the editor lock, CLAUDE.md "Machines"):
#   & tools/unreal/run_bore_shots.ps1 -Out D:\Contention\work\1081\probe -Set probe
#   & tools/unreal/run_bore_shots.ps1 -Out D:\Contention\work\1081\after -Set shots -FireAt 50.95,58.6 -Shooter 364,360
#   & tools/unreal/run_bore_shots.ps1 -Out D:\Contention\work\1081\before -Set shots -FireAt 50.95,58.6 -Shooter 364,360 -Bore off
#   & tools/unreal/run_bore_shots.ps1 -Out D:\Contention\work\1081\budget -Set budget
#
# Staging: ten MBTs in the ploughed field strip_8 west of the village (sim x 300..419, y 330..484, hedged all round), x 320..408,
# 22 m apart. A spawned hull faces north, and a tank shown its rear dies before it fires (the first probe: five EDP tanks north of
# the ADC line, three knocked out before they fired), so the two lines meet front on: five ADC at y 460, spawned at 40 s and each
# driven 8 m south (squads 28..32: the scenario has 28), which turns them to face south, and five EDP at y 360, spawned at 50 s
# (the map's shaders are ready by 45 s), facing north. They fire at each other at once. Nothing here picks who hits whom: the sim
# rolls it. Every tank gun Shot is logged ("Tank gun: soldier N fires at tick T, game time S s, lip at (x, y), from the drawn
# barrel"), so stills can be timed on real shots (the same schedule gives the same ticks).
# -Set probe: no stills, the log only.
# -Set shots: -FireAt S1,S2 (two logged shot times, at least 4.5 s apart: the 150 m window ends before the 40 m camera move) and
#   -Shooter X,Y (the lip of the S2 shot, sim metres):
#     fire_150   S1 + Lag   the 150 m game camera over both lines: the first volley's dust rings
#     fire_40    S2 + Lag   the 40 m game camera on the S2 shooter (its blast just out)
#     hang_40    S2 + 1.8   the same view: the dust settling, the gas gone
#   -Lag (default 0.35 s, 0..1). Contention.FrameWindow measures 3 s from S1 at 150 m and from S2 at 40 m (GPU and frame time, peak
#   particles and blasts); the summary line counts blasts, profiles (rough ground) and water.
#   -Bore on (default) / off: Contention.FxBore for the whole run (off: the #904 domes and puffs from the hull's centre, the before
#   shots).
# -Set budget: the cost of ten tank guns firing together, uncapped and on the real clock (no fixed step, no staged fight): from
#   the ten staging places, each line at the other, Contention.FxFire cannon_120 (the look-dev shot: its muzzle and its impact,
#   the blast from BoreFallbackLipCm along the line, as a tank with no measured barrel). At the 150 m and then the 40 m game camera
#   over the field, -Repeats rounds of three 4.5 s windows in turn: a volley with Contention.FxBore 1, a volley with 0 (the #904
#   domes and puffs) and no volley (quiet). Each window is Contention.FrameWindow 3 s from 0.2 s after its volley: the log's
#   "Frame window h<height>_<arm>_r<round>" lines (frame and GPU time, peak particles and blasts). Stills budget_150 and budget_40:
#   0.5 s after the last ring volley at each height (what the camera had in view).
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("probe", "shots", "budget")][string]$Set = "shots",
    [ValidateRange(1, 4)][int]$Repeats = 3,
    [double[]]$FireAt = @(),
    [double[]]$Shooter = @(),
    [double]$Lag = 0.35,
    [ValidateSet("on", "off")][string]$Bore = "on",
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$inv = [cultureinfo]::InvariantCulture
function F([double]$x) { $x.ToString("0.###", $inv) }

$cvar = if ($Bore -eq "off") { 0 } else { 1 }
$xs = @(320, 342, 364, 386, 408)
$ownY = 460
$enemyY = 360
$firstSquad = 28   # scenario valley's forces are squads 0..27
$schedule = @("1=Contention.FxBore $cvar")
for ($i = 0; $i -lt $xs.Count; $i++) {
    # Each spawn and each order is one command, a tenth of a second apart; squad indices follow the spawn order.
    $x = $xs[$i]
    $schedule += "$(F (40 + 0.1 * $i))=Contention.Order spawn adc_mbt 0 $x $ownY"
    $schedule += "$(F (41 + 0.2 * $i))=Contention.Select $($firstSquad + $i)"
    $schedule += "$(F (41.1 + 0.2 * $i))=Contention.Move $x $($ownY - 8)"
    $schedule += "$(F (50 + 0.1 * $i))=Contention.Order spawn edp_mbt 1 $x $enemyY"
}
$schedule += "43=Contention.Select"   # nothing selected from here on: no rings over the tanks
$verbose = "-ExecCmds=`"log LogContention Verbose`""
if ($Set -eq "budget") {
    $budget = @()
    $t = 50.0
    $names = @()
    foreach ($h in @(150, 40)) {
        $look = if ($h -eq 150) { "364 410" } else { "364 452" }
        $budget += @("$(F ($t - 2.0))=Contention.CameraLook $look -90", "$(F ($t - 1.8))=Contention.CameraGame $h")
        for ($r = 1; $r -le $Repeats; $r++) {
            foreach ($arm in @("bore", "domes", "quiet")) {
                if ($arm -ne "quiet") {
                    $budget += "$(F $t)=Contention.FxBore $(if ($arm -eq 'bore') { 1 } else { 0 })"
                    foreach ($x in $xs) {
                        $budget += "$(F ($t + 0.1))=Contention.FxFire cannon_120 $x $ownY $x $enemyY"
                        $budget += "$(F ($t + 0.1))=Contention.FxFire cannon_120 $x $enemyY $x $ownY"
                    }
                }
                $budget += "$(F ($t + 0.3))=Contention.FrameWindow 3 h$($h)_$($arm)_r$r"
                $t += 4.5
            }
        }
        $budget += "$(F ($t - 12.9))=Shot showui"   # 0.5 s after the last volley with the rings: what the camera saw of it
        $names += "budget_$h"
        $t += 2.5
    }
    $budget = @($budget | Sort-Object { [double]($_ -split '=', 2)[0] })
    $null = Invoke-ContentionCapture -Out $Out -Name "bore_budget" -Schedule $budget -ShotNames $names -Seconds ([int][math]::Ceiling($t + 1)) `
        -MaxFps 0 -GameArgs @("-ContentionMap=brodek_vale", "-ContentionScenario=valley", "-ContentionNoAI") `
        -LogPattern "Frame window|Combat effects|LogMaterial|Error:|fps|hash" -Engine $Engine
    return
}
$gameArgs = @("-ContentionMap=brodek_vale", "-ContentionScenario=valley", "-ContentionNoAI", "-UseFixedTimeStep", "-FPS=60", $verbose)
$pattern = "Tank gun:|Combat effects|Frame window|Vehicle damage|LogMaterial|Error:|fps|hash"
if ($Set -eq "probe") {
    $schedule += @("46=Contention.CameraLook 364 410 -90", "46.5=Contention.CameraGame 150")
    $null = Invoke-ContentionCapture -Out $Out -Name "bore_probe" -Schedule $schedule -Seconds 75 -GameArgs $gameArgs `
        -LogPattern $pattern -Engine $Engine
    return
}
if ($FireAt.Count -ne 2 -or $Shooter.Count -ne 2) { throw "-Set shots needs -FireAt S1,S2 and -Shooter X,Y (from a probe's log)" }
$s1, $s2 = $FireAt
if ($s1 -lt 50 -or $s2 - $s1 -lt 4.5) { throw "-FireAt: from 50 s (the spawns), the second at least 4.5 s after the first" }
if (-not ($Lag -ge 0 -and $Lag -le 1)) { throw "-Lag: 0 to 1 s" }
$schedule += @(
    "$(F ($s1 - 1.2))=Contention.CameraLook 364 410 -90", "$(F ($s1 - 1.0))=Contention.CameraGame 150",
    "$(F $s1)=Contention.FrameWindow 3 h150_bore$cvar", "$(F ($s1 + $Lag))=Shot showui",
    "$(F ($s2 - 1.2))=Contention.CameraLook $(F $Shooter[0]) $(F $Shooter[1]) -90", "$(F ($s2 - 1.0))=Contention.CameraGame 40",
    "$(F $s2)=Contention.FrameWindow 3 h40_bore$cvar", "$(F ($s2 + $Lag))=Shot showui", "$(F ($s2 + 1.8))=Shot showui")
$schedule = @($schedule | Sort-Object { [double]($_ -split '=', 2)[0] })
$names = @("fire_150", "fire_40", "hang_40")
$run = Invoke-ContentionCapture -Out $Out -Name "bore_$Bore" -Schedule $schedule -ShotNames $names -Seconds ([int][math]::Ceiling($s2 + 4)) `
    -GameArgs $gameArgs -LogPattern $pattern -Engine $Engine
Write-Output "stills: $($run.Stills.Count) ($($names -join ', '))"
