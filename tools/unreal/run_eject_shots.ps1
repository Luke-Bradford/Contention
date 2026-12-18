# Codex's surface bursts (Eject904) bound to HE hits on dry soil and asphalt (#1116, Part of #904; tools/unreal/setup_eject.py
# builds the assets under /Game/Fx/Eject). Through the #461 launcher (off screen, below normal priority). Brodek Vale (the slice
# map, scenario valley). The shelling is Contention.FxImpact (look-dev: the weapon's blast at a sim point, through the same
# Blast() as a sim hit), so the same points land every run; the game logs one "Contention.Eject <weapon> at (x, y): <cue or the
# reason it kept the Niagara dirt>" line per HE hit, and the summary counts road and verge bursts and each refusal.
#
# Usage (PowerShell, under the editor lock, CLAUDE.md "Machines"):
#   & tools/unreal/run_eject_shots.ps1 -Out D:\Contention\work\1116\probe -Set probe
#   & tools/unreal/run_eject_shots.ps1 -Out D:\Contention\work\1116\live -Set live
#   & tools/unreal/run_eject_shots.ps1 -Out D:\Contention\work\1116\after -Set shots
#   & tools/unreal/run_eject_shots.ps1 -Out D:\Contention\work\1116\before -Set shots -Eject off
#   & tools/unreal/run_eject_shots.ps1 -Out D:\Contention\work\1116\lookdev -Set shots -Plane off
#   & tools/unreal/run_eject_shots.ps1 -Out D:\Contention\work\1116\budget150 -Set budget -Heights 150
#   & tools/unreal/run_eject_shots.ps1 -Out D:\Contention\work\1116\budget40 -Set budget -Heights 40
#
# -Set probe: no stills, the log only. One mortar_81 hit every 5 m along the main road's centre line (map.json main_road) and on
#   each open-field candidate below, 0.1 s apart from 50 s (the map's shaders are ready by 45 s): which points pass the surface,
#   patch, armour and plane checks (EJECT.md 4 m and 8 m rings, the landings). Every 50 hits Contention.FxEject 0 then 1 drops
#   the live bursts, so the 64-burst cap never refuses a probe point.
# -Set live: the sim's own HE through the same binding (Blast() from the sim's impact events, not Contention.FxImpact): an EDP
#   heavy mortar section spawned at -MortarAt X,Y at 30 s (default 400,650: open ground 252 m north of the default field point;
#   squad 28, as the valley scenario has 0..27) is ordered to fire a mission on -Field at 35 s; the 150 m camera watches it. No stills: the log's "Contention.Eject" lines for the rounds
#   that land (where the sim scattered them, on whatever ground) and the summary.
# -Set shots: a shelling on the field (-Field X,Y) and on the road (-Road X,Y): five mortar_81 hits in a 12 m pattern around each
#   point (road hits along the road: -RoadDir X,Y, a unit direction), 1.5 s apart at the 40 m game camera, then the same five as
#   one salvo (0.2 s apart) at the 150 m camera. Stills, per target (field, road):
#     <target>_40_burst   0.5 s after the pattern's first hit       <target>_40_settled   3 s after its last (every burst settled,
#     <target>_150_burst  1.0 s after the salvo's first hit         <target>_150_settled  4 s after it                   2.625 s)
#   -Eject on (default) / off: Contention.FxEject for the whole run (off: today's Niagara dirt, dust and debris: the before shots).
#   Every arm first fires one warm-up hit 60 m up the road (in view at 150 m, dropped before the first still).
#   -Plane on (default) / off: Contention.FxEjectPlane (off, look-dev: a hit the plane checks refuse takes the burst anyway, to
#   judge the tolerances on the map's real ground; the log still names the check that refused it).
# -Set budget: the cost of 30 HE hits in a mixed spread around the field point (its pattern and a 5 x 5 grid 25 m apart: ground
#   some bursts take and some refuse), the camera on the field point at 150 m and then 40 m, uncapped and on the real clock:
#   -Repeats rounds of four 6 s windows in turn: eject (the 30 hits with Contention.FxEject 1), settled (no hits: the eject
#   volley's bursts lying settled, as they stay for the scorch's life), niagara (FxEject 0, which drops the live bursts, and the
#   30 hits all Niagara) and quiet (no hits). Each window is Contention.FrameWindow 4 s from its start (the first hit): the log's
#   "Frame window h<height>_<arm>_r<round>" lines (frame and GPU time, peak particles, blasts and surface bursts). Stills
#   budget_150 and budget_40: 1 s into one more ejecting volley after each height's windows (its bursts dropped 3 s later).
#   -Heights 150 and/or 40 (required) and -Repeats (default 3): the schedule rides the command line, so at 3 repeats run one
#   height per session (-Heights 150, then -Heights 40); the script refuses a schedule over 15,000 characters.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("probe", "live", "shots", "budget")][string]$Set = "shots",
    [ValidateRange(1, 4)][int]$Repeats = 3,
    [ValidateSet("150", "40")][string[]]$Heights = @(),
    [double[]]$Field = @(430, 400),
    [double[]]$Road = @(512.5, 230.5),
    [double[]]$RoadDir = @(0.159, 0.987),
    [double[]]$MortarAt = @(400, 650),
    [ValidateSet("on", "off")][string]$Eject = "on",
    [ValidateSet("on", "off")][string]$Plane = "on",
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$inv = [cultureinfo]::InvariantCulture
function F([double]$x) { $x.ToString("0.###", $inv) }
if ($Field.Count -ne 2 -or $Road.Count -ne 2 -or $RoadDir.Count -ne 2) { throw "-Field, -Road and -RoadDir are X,Y pairs" }
# Brodek Vale is 1024 m square (map.json size_m); a pattern reaches 12 m from its point.
foreach ($v in @($Field) + @($Road)) {
    if (-not ($v -ge 12 -and $v -le 1012)) { throw "-Field and -Road: sim metres, 12 to 1012 (the pattern stays on the map)" }
}
$dirLen = [math]::Sqrt($RoadDir[0] * $RoadDir[0] + $RoadDir[1] * $RoadDir[1])
if (-not ($dirLen -ge 0.9 -and $dirLen -le 1.1)) { throw "-RoadDir: a unit direction (length 0.9 to 1.1)" }

# Open-field candidates for the probe (sim metres); the probe adds the main road's centre line from map.json.
$fieldPoints = @(@(430, 400), @(380, 400), @(330, 420), @(400, 450), @(560, 300), @(600, 500), @(440, 600), @(560, 700), @(420, 250))

# A shelling pattern: the point, then four hits about 12 m out (along and across the road for the road pattern).
function Pattern([double[]]$At, [double[]]$Along) {
    $ax, $ay = $Along
    $cx, $cy = - $ay, $ax
    $offs = @(@(0, 0), @(10, 1.5), @(-9, -1), @(4, 0.8), @(-4, -0.5))
    $pts = @()
    foreach ($o in $offs) { $pts += , @(($At[0] + $o[0] * $ax + $o[1] * $cx), ($At[1] + $o[0] * $ay + $o[1] * $cy)) }
    return , $pts
}
$fieldHits = Pattern $Field @(0.8, 0.6)
$roadHits = Pattern $Road $RoadDir
function Hit([double]$t, [double[]]$p) { "$(F $t)=Contention.FxImpact mortar_81 $(F $p[0]) $(F $p[1])" }

$pattern = "Contention.Eject|Contention.FxImpact|Combat effects|surface bursts|Frame window|LogMaterial|Error:|fps|hash"
$base = @("-ContentionMap=brodek_vale", "-ContentionScenario=valley")

if ($Set -eq "probe") {
    $mapFile = Join-Path $PSScriptRoot "..\..\data\maps\brodek_vale\map.json"
    $mainRoad = @((Get-Content -Raw $mapFile | ConvertFrom-Json).terrain | Where-Object { $_.id -eq "main_road" })
    if ($mainRoad.Count -ne 1 -or $mainRoad[0].line.Count -lt 2) { throw "${mapFile}: no main_road line" }
    $points = @()
    $line = $mainRoad[0].line
    for ($k = 0; $k + 1 -lt $line.Count; $k++) {
        $ax, $ay = [double]$line[$k][0], [double]$line[$k][1]
        $dx, $dy = ([double]$line[$k + 1][0] - $ax), ([double]$line[$k + 1][1] - $ay)
        $len = [math]::Sqrt($dx * $dx + $dy * $dy)
        for ($d = 0.0; $d -lt $len; $d += 5.0) { $points += , @(($ax + $dx * $d / $len), ($ay + $dy * $d / $len)) }
    }
    $points += $fieldPoints
    $schedule = @("46=Contention.CameraLook 470 400 -90", "46.5=Contention.CameraGame 150")
    $t = 50.0
    for ($i = 0; $i -lt $points.Count; $i++) {
        if ($i -gt 0 -and $i % 50 -eq 0) { $schedule += @("$(F $t)=Contention.FxEject 0", "$(F ($t + 0.3))=Contention.FxEject 1"); $t += 0.6 }
        $schedule += Hit $t $points[$i]
        $t += 0.1
    }
    Write-Output "probe: $($points.Count) points"
    $null = Invoke-ContentionCapture -Out $Out -Name "eject_probe" -Schedule $schedule -Seconds ([int][math]::Ceiling($t + 5)) `
        -GameArgs ($base + "-ContentionNoAI") -LogPattern $pattern -Engine $Engine
    return
}

if ($Set -eq "live") {
    if ($MortarAt.Count -ne 2 -or -not ($MortarAt[0] -ge 0 -and $MortarAt[0] -le 1024 -and $MortarAt[1] -ge 0 -and $MortarAt[1] -le 1024)) {
        throw "-MortarAt: an X,Y pair on the map (0 to 1024)"
    }
    $from = $MortarAt
    $schedule = @("28=Contention.CameraLook $(F $Field[0]) $(F $Field[1]) -90", "28.2=Contention.CameraGame 150",
        "30=Contention.Order spawn edp_mortar_team 1 $(F $from[0]) $(F $from[1])", "35=Contention.Order mission 28 $(F $Field[0]) $(F $Field[1])")
    $null = Invoke-ContentionCapture -Out $Out -Name "eject_live" -Schedule $schedule -Seconds 150 -GameArgs ($base + "-ContentionNoAI") `
        -LogPattern "$pattern|Order|mission" -Engine $Engine
    return
}

if ($Set -eq "budget") {
    if ($Heights.Count -eq 0) { throw "-Set budget: pass -Heights 150 or -Heights 40 (one height per run at 3 repeats)" }
    # 30 hits in the 150 m view: the field pattern (5) and a 5 x 5 grid 25 m apart around it (25): the ground there is mixed, so
    # some take the burst and the rest keep the Niagara dirt (the log says which).
    $spread = @($fieldHits)
    foreach ($gx in -2..2) { foreach ($gy in -2..2) { $spread += , @(($Field[0] + 25 * $gx), ($Field[1] + 25 * $gy)) } }
    $budget = @()
    $names = @()
    $t = 50.0
    foreach ($h in $Heights) {
        $budget += @("$(F ($t - 2.0))=Contention.CameraLook $(F $Field[0]) $(F $Field[1]) -90", "$(F ($t - 1.8))=Contention.CameraGame $h")
        for ($r = 1; $r -le $Repeats; $r++) {
            foreach ($arm in @("eject", "settled", "niagara", "quiet")) {
                # FxEject 0 drops the live bursts: the niagara and quiet windows have none of the eject volley's left.
                if ($arm -eq "eject" -or $arm -eq "niagara") {
                    $budget += "$(F ($t - 0.1))=Contention.FxEject $(if ($arm -eq 'eject') { 1 } else { 0 })"
                    $i = 0
                    foreach ($p in $spread) { $budget += Hit ($t + 0.1 * [math]::Floor($i / 3)) $p; $i++ }
                }
                $budget += "$(F $t)=Contention.FrameWindow 4 h$($h)_$($arm)_r$r"
                $t += 6.0
            }
        }
        # The still from one more ejecting volley, outside every window (a Shot inside one is a hitch in its numbers).
        $budget += "$(F ($t - 0.1))=Contention.FxEject 1"
        $i = 0
        foreach ($p in $spread) { $budget += Hit ($t + 0.1 * [math]::Floor($i / 3)) $p; $i++ }
        $budget += @("$(F ($t + 1.0))=Shot showui", "$(F ($t + 3.0))=Contention.FxEject 0", "$(F ($t + 3.5))=Contention.FxEject 1")
        $names += "budget_$h"
        $t += 8.5
    }
    $budget = @($budget | Sort-Object { [double]($_ -split '=', 2)[0] })
    # The schedule goes on the game's command line, which stops near 16,000 characters here: one height per run at 3 repeats.
    $chars = ($budget -join ';').Length
    if ($chars -gt 15000) { throw "budget schedule is $chars characters (cap 15000): pass one height (-Heights 150, then -Heights 40) or fewer -Repeats" }
    $null = Invoke-ContentionCapture -Out $Out -Name "eject_budget_$($Heights -join '_')" -Schedule $budget -ShotNames $names -Seconds ([int][math]::Ceiling($t + 1)) `
        -MaxFps 0 -GameArgs ($base + "-ContentionNoAI") -LogPattern $pattern -Engine $Engine
    return
}

$cvar = if ($Eject -eq "off") { 0 } else { 1 }
$planeCvar = if ($Plane -eq "off") { 0 } else { 1 }
$schedule = @("1=Contention.FxEject $cvar", "1.2=Contention.FxEjectPlane $planeCvar")
$names = @()
# Warm-up, the same in every arm: one hit 60 m up the road from -Road, in view at 150 m, so a road burst's shaders are ready before
# the first still (a look-dev run's first road burst otherwise drew under "Preparing Shaders"); Contention.FxEject 0 then drops it.
$warm = @(($Road[0] + 60 * $RoadDir[0]), ($Road[1] + 60 * $RoadDir[1]))
foreach ($v in $warm) { if (-not ($v -ge 0 -and $v -le 1024)) { throw "-Road + 60 m along -RoadDir (the warm-up hit) is off the map" } }
$schedule += @("36=Contention.CameraLook $(F $warm[0]) $(F $warm[1]) -90", "36.2=Contention.CameraGame 150", (Hit 38 $warm),
    "44=Contention.FxEject 0", "44.5=Contention.FxEject $cvar")
# Per target: its pattern at the 40 m camera (hits 1.5 s apart), then again as one salvo at the 150 m camera; each camera move
# comes after the previous still.
$t0 = 50.0
foreach ($target in @(@("field", $Field, $fieldHits), @("road", $Road, $roadHits))) {
    $name, $at, $hits = $target
    $schedule += @("$(F ($t0 - 2))=Contention.CameraLook $(F $at[0]) $(F $at[1]) -90", "$(F ($t0 - 1.8))=Contention.CameraGame 40")
    for ($i = 0; $i -lt $hits.Count; $i++) { $schedule += Hit ($t0 + 1.5 * $i) $hits[$i] }
    $schedule += @("$(F ($t0 + 0.5))=Shot showui", "$(F ($t0 + 9))=Shot showui")
    $schedule += @("$(F ($t0 + 10))=Contention.CameraLook $(F $at[0]) $(F $at[1]) -90", "$(F ($t0 + 10.2))=Contention.CameraGame 150")
    for ($i = 0; $i -lt $hits.Count; $i++) { $schedule += Hit ($t0 + 12 + 0.2 * $i) $hits[$i] }
    $schedule += @("$(F ($t0 + 13))=Shot showui", "$(F ($t0 + 16))=Shot showui")
    $names += @("$($name)_40_burst", "$($name)_40_settled", "$($name)_150_burst", "$($name)_150_settled")
    $t0 += 20
}
$schedule = @($schedule | Sort-Object { [double]($_ -split '=', 2)[0] })
$run = Invoke-ContentionCapture -Out $Out -Name "eject_$($Eject)_plane$planeCvar" -Schedule $schedule -ShotNames $names -Seconds ([int][math]::Ceiling($t0 + 2)) `
    -GameArgs ($base + "-ContentionNoAI" + "-UseFixedTimeStep" + "-FPS=60") -LogPattern $pattern -Engine $Engine
Write-Output "stills: $($run.Stills.Count) ($($names -join ', '))"
