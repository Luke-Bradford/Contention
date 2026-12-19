# Codex's split light-vehicle doors in the game (#907 step 4, ContentionLtvDoors): the carrier with four door pieces, alive and
# wrecked, and the doors real sim hits change. Through the #461 launcher (off screen, low priority). Usage (PowerShell tool,
# repo root):
#   & tools/unreal/run_ltv_door_shots.ps1 -Out D:\Contention\work\907\doors -Set lookdev|battle|frametime
#
# -Set lookdev (look-dev level): Contention.LookDev 0 0 stands every model vehicle facing south; the LTVs are ADC's at (0, 10),
#   EDP's at (0, 24), and their wrecks (knocked out: Wreck13's burnt body, turret seated) at (0, 38) and (48, 38). A south-facing
#   vehicle's left (Codex's pos doors) faces east: a camera east of it looking west (yaw 180) sees the pos side, yaw 0 the neg
#   side. Contention.LtvDoors sets every look-dev LTV's doors (look-dev only, not sim state). Views (game camera):
#     whole_40       all doors whole: the single hulls, from 40 m on the pos side
#     a_pos_40       state A (neg_front bent, neg_rear whole, pos_front missing, pos_rear broken), pos side from 40 m
#     a_neg_40       state A, neg side from 40 m
#     a_pos_150      state A, pos side from 150 m
#     b_neg_40       state B (neg_front bent beside neg_rear missing; pos_front whole beside pos_rear broken), neg side
#     b_pos_40       state B, pos side
#     b_fire_40      state B with the ADC wreck alight (Contention.FxWreck ko), pos side: the fire on the split carrier's socket
#     back_40        all whole again (the single hulls back, nothing left over), pos side
# -Set battle (the battle map, fixed 1/60 s step): -Pairs ADC LTVs at x 380 facing north (y 140, 160, ...) and as many EDP LTVs
#   -Gap m east of them, so each side's heavy machine guns strike the other's right (neg) side (EDP's left). -Atgm adds an EDP
#   anti-tank team 60 m south-east. The run logs every door a real hit chose ("LTV door: soldier N left|right, <key> <plate|
#   pane> by a <bounce|penetration>, <before> -> <after>, game time T s") and the sim's "Vehicle damage" lines. Views: the ADC
#   line from 40 m, looking west (its right side), at -ShotAt seconds (default 58, 64, 72) and once from 150 m after.
# -Set frametime (look-dev level, uncapped): the lineup from 40 m, Contention.FrameWindow 8 s windows alternating every LTV whole
#   (single hull) and split (state A: carrier + 3 panels), -Repeats runs; prints the median window mean and p95 of each.
# Codex's folded finish on the bent doors (#1164, tools/art/court/CREASE.md, tools/unreal/setup_ltv_crease.py). For a before /
# after pair run a set twice, once after `CONTENTION_CREASE_PART=stock` and once after `assign` (each its own -Out):
# -Set crease (look-dev level): Contention.LtvDoors bent broken broken bent (each side a broken pane beside a bent plate; neg:
#   front bent, pos: rear bent) on the lineup's LTVs, the wrecks all knocked out (Contention.LookDevWreck 1: the burnt body).
#   Views (game camera; the living LTVs at (0, 10) ADC and (0, 24) EDP, framed at (0, 17); the ADC wreck at (0, 38)):
#     live_neg_40, live_pos_40, live_neg_150, live_pos_150   both living LTVs, each side, both heights
#     wreck_neg_40, wreck_pos_150                             the knocked-out ADC
#     fire_neg_40                                             the same wreck 11.5 s after Contention.FxWreck ko: in its firelight
#     return_neg_40                                           after the camera went 150 m away and came back
# -Set creasevale (Brodek Vale, scenario valley): the lineup on Vale ground at (-ValeX, -ValeY), every wreck knocked out after
#   immobilisation (Contention.LookDevWreck 2: Wreck13's disabled body), doors broken bent whole whole: the ADC disabled
#   neg_rear Codex measured at 150 m (CREASE.md), a broken pane beside it. Views from the neg side: disabled_neg_40, _150.
# -Set creasebattle (the battle map, fixed 1/60 s step): -Set battle's staging with -Atgm and 2 pairs, moved to open ground
#   (-West, -North; greybox_01's woods cover x 440..494, y 122..172, where -Set battle puts the EDP line): ADC LTVs at (West,
#   North) and (West, North + 20) facing north, EDP's -Gap m east. Views: hit_40 at 59 s (the ADC line, its right side, where
#   the sim's hits bent doors), drive_40a / drive_40b at 62.5 / 65 s (squads 14 and 15, the spawned ADC LTVs - soldiers 82 and
#   83 - sent north at 60 s; the camera follows -DriveSquad, default 15, from its right side: the same doors on the move; the
#   wheels and ground say it moves), ko_40 / ko_150 at 69 / 72 s on (-KoX, -KoY) from its
#   west (a north-facing vehicle's left, pos, side), return_40 at 79 s after the camera went away. Read the log's "LTV door"
#   and "Vehicle damage" lines for which doors bent and which LTV died where, then pass that wreck as -KoX -KoY.
# -Set creasetime (look-dev level, uncapped): every door bent on the lineup's LTVs (2 driving, 2 knocked-out wrecks: 16 bent
#   panels), both wrecks alight (Contention.FxWreck ko); Contention.FrameWindow 8 s at 40 m and at 150 m, -Repeats runs; prints
#   the median window mean, p95 and GPU mean of each. Alternate stock / assign between batches for the A/B.
# Codex's closed hulls and the door marks (#1174, tools/unreal/setup_ltv_marks.py; CLOSED_HULLS.md, DENTS.md). -Before draws the
# "before" side in the same build: Contention.ClosedHulls 0 (the run-13 singles) for -Set closed, Contention.DoorMarks 0 for the
# marks sets. The door LOD screen sizes are assets: run `CONTENTION_MARKS_PART=lods_stock` before a closed -Before run and `lods`
# after it.
# -Set closed (look-dev level): the swap a first scrape makes, single hull -> carrier with four whole, unmarked doors
#   (Contention.LtvSplit), on both living LTVs, intact then immobilised (Contention.LookDevImmobilised), broadside from each side
#   at 40, 80 and 150 m (the zoom). Each view is two stills, single then split: <pose>_<side>_<h>_single / _split; plus one
#   noise pair (intact_neg_40_single taken twice), at a locked exposure (-Exposure EV100, default -5: the look-dev level's light
#   is dim, and auto exposure drifts between the two stills of a pair). tools/unreal/shot_diff.py counts the pixels each pair
#   changes. #1174 counted each living LTV's box at --threshold 0.05 (ADC; EDP): 40 m 600 430 850 610; 1090 430 1340 610, 80 m
#   740 470 900 580; 1020 470 1180 580, 150 m 830 495 935 565; 985 495 1095 565 (both sides frame them there).
# -Set marks (look-dev level, wrecks knocked out: Contention.LookDevWreck 1): Contention.LtvDoorHit through the battle's door
#   path on every LTV of the lineup, alive and wrecked: a bounce on the whole neg_front (a scrape; the first split), a light
#   penetration elsewhere on it (a pit, then the door bends), a bounce on the bent metal at a third point (the dent instance), and
#   a bounce on the whole pos_rear. Views: scrape_neg_40, bent_neg_40, bent_neg_150, wreck_neg_40 (the knocked-out ADC's same
#   door), pos_40 (the scrape on a whole door, other side), return_neg_40 / wreckret_neg_40 (after the camera went 300 m away).
# -Set marktime (look-dev level, uncapped): every LTV whole, a 4 s window (base), then the four door hits of -Set marks on every
#   LTV at once inside a 2 s window (first: the first split and the first use of the materials), then 8 s steady windows at 40
#   and 150 m; -Repeats runs. Alternate -Before runs for the A/B.
# -Set valevolley (Brodek Vale, scenario valley, fixed 1/60 s step, uncapped): -Pairs ADC and EDP LTVs -Gap m apart on Vale
#   ground at (ValeX, ValeY) firing at each other's sides (the ADC guns strike the EDP LTVs' left, pos, doors); the camera on
#   the EDP line from 40 m, west of it looking east; Contention.FrameWindow from 49.5 s for 3 s (fight: the door hits, the first
#   splits and marks) and from 55 s for 5 s (after: the split, marked carriers standing), then one still at 63 s (ko_40: the
#   EDP line, knocked out by then, with the marks the fight left; outside the windows, a still hitches its frame). A window
#   counts wall seconds and only one is open at a time: on this uncapped fixed step the game clock runs ahead of the wall
#   (about 4:3 at 80 fps), so each window closes before the next game-time start. The log's door lines count the hits and marks.
#   -Repeats runs, alternate -Before for the A/B.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("lookdev", "battle", "frametime", "crease", "creasevale", "creasebattle", "creasetime", "closed", "marks", "marktime",
        "valevolley")][string]$Set = "lookdev",
    [switch]$Before,
    [ValidateRange(-10, 20)][double]$Exposure = -5,
    [ValidateRange(0, 1000)][int]$ValeX = 600,
    [ValidateRange(0, 1000)][int]$ValeY = 160,
    [ValidateRange(0, 1000)][double]$KoX = 390,
    [ValidateRange(0, 1000)][double]$KoY = 200,
    [ValidateRange(100, 800)][int]$West = 300,
    [ValidateRange(100, 800)][int]$North = 200,
    [ValidateRange(14, 99)][int]$DriveSquad = 15,
    [ValidateRange(1, 10)][int]$Repeats = 3,
    [ValidateRange(1, 4)][int]$Pairs = 2,
    [ValidateRange(30, 400)][int]$Gap = 90,
    [switch]$Atgm,
    [ValidateCount(1, 6)][ValidateRange(51, 200)][double[]]$ShotAt = @(58, 64, 72),
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

# $f formats a time or coordinate for a -ContentionAt key or a console argument (invariant culture: a comma decimal would
# split the argument); every set below, the crease ones included, uses it.
$f = { param($t) $t.ToString("0.0#", [cultureinfo]::InvariantCulture) }
$stateA = "Contention.LtvDoors bent whole missing broken"
$stateB = "Contention.LtvDoors bent missing whole broken"

if ($Set -eq "lookdev") {
    # Each view: camera move, then the shot 2.5 s later; a door change at least 1 s before the next shot.
    $at = @("9=showhud", "10=Contention.LookDev 0 0",
        "14=Contention.CameraLook 0 24 180", "14.3=Contention.CameraGame 40", "18=Shot",
        "19=$stateA",
        "20=Contention.CameraLook 0 24 180", "20.3=Contention.CameraGame 40", "23=Shot",
        "24=Contention.CameraLook 0 24 0", "24.3=Contention.CameraGame 40", "27=Shot",
        "28=Contention.CameraLook 0 24 180", "28.3=Contention.CameraGame 150", "31=Shot",
        "32=$stateB",
        "33=Contention.CameraLook 0 24 0", "33.3=Contention.CameraGame 40", "36=Shot",
        "37=Contention.CameraLook 0 24 180", "37.3=Contention.CameraGame 40", "40=Shot",
        "40.5=Contention.FxWreck ko 0 38 4", "52=Shot",
        "53=Contention.LtvDoors whole whole whole whole", "55=Shot")
    $views = @("whole_40", "a_pos_40", "a_neg_40", "a_pos_150", "b_neg_40", "b_pos_40", "b_fire_40", "back_40")
    $run = Invoke-ContentionCapture -Out $Out -Name "door" -Schedule $at -ShotNames $views -Seconds 57 -LookDev `
        -LogPattern "Battle view: vehicle|LtvDoors|FxWreck|LogMaterial|Error:" -Engine $Engine
    Write-Output "stills: $($run.Stills.Count) ($($views -join ', '))"
}
elseif ($Set -eq "crease") {
    $at = @("9=showhud", "9.5=Contention.LookDevWreck 1", "10=Contention.LookDev 0 0", "12=Contention.LtvDoors bent broken broken bent",
        "14=Contention.CameraLook 0 17 0", "14.3=Contention.CameraGame 40", "17=Shot",
        "18=Contention.CameraLook 0 17 180", "18.3=Contention.CameraGame 40", "21=Shot",
        "22=Contention.CameraLook 0 17 0", "22.3=Contention.CameraGame 150", "25=Shot",
        "26=Contention.CameraLook 0 17 180", "26.3=Contention.CameraGame 150", "29=Shot",
        "30=Contention.CameraLook 0 38 0", "30.3=Contention.CameraGame 40", "33=Shot",
        "34=Contention.CameraLook 0 38 180", "34.3=Contention.CameraGame 150", "37=Shot",
        "37.5=Contention.FxWreck ko 0 38 4", "46=Contention.CameraLook 0 38 0", "46.3=Contention.CameraGame 40", "49=Shot",
        "50=Contention.CameraLook 300 300 0", "50.3=Contention.CameraGame 150", "53=Contention.CameraLook 0 38 0",
        "53.3=Contention.CameraGame 40", "56=Shot")
    $views = @("live_neg_40", "live_pos_40", "live_neg_150", "live_pos_150", "wreck_neg_40", "wreck_pos_150", "fire_neg_40", "return_neg_40")
    $run = Invoke-ContentionCapture -Out $Out -Name "crease" -Schedule $at -ShotNames $views -Seconds 58 -LookDev `
        -LogPattern "Battle view: vehicle|LtvDoors|FxWreck|LogMaterial|Error:" -Engine $Engine
    Write-Output "stills: $($run.Stills.Count) ($($views -join ', '))"
}
elseif ($Set -eq "creasevale") {
    $wy = $ValeY + 38   # the wreck row (two faction rows of vehicles in front of it)
    $at = @("2=showhud", "9.5=Contention.LookDevWreck 2", "10=Contention.LookDev $ValeX $ValeY", "12=Contention.LtvDoors broken bent whole whole",
        "14=Contention.CameraLook $ValeX $wy 0", "14.3=Contention.CameraGame 40", "18=Shot",
        "19=Contention.CameraLook $ValeX $wy 0", "19.3=Contention.CameraGame 150", "23=Shot")
    $views = @("disabled_neg_40", "disabled_neg_150")
    $run = Invoke-ContentionCapture -Out $Out -Name "creasevale" -Schedule $at -ShotNames $views -Seconds 25 `
        -GameArgs @("-ContentionMap=brodek_vale", "-ContentionScenario=valley") `
        -LogPattern "Battle view: vehicle|look-dev lineup|LtvDoors|LogMaterial|Error:" -Engine $Engine
    Write-Output "stills: $($run.Stills.Count) ($($views -join ', '))"
}
elseif ($Set -eq "creasebattle") {
    $ko = "$(& $f $KoX) $(& $f $KoY)"
    $at = @("46=showhud",
        "50=Contention.Order spawn adc_ltv 0 $West $North", "50.1=Contention.Order spawn adc_ltv 0 $West $($North + 20)",
        "50.5=Contention.Order spawn edp_ltv 1 $($West + $Gap) $North", "50.6=Contention.Order spawn edp_ltv 1 $($West + $Gap) $($North + 20)",
        "51=Contention.Order spawn edp_at_team 1 $($West + 60) $($North - 60)",
        "57.6=Contention.CameraLook $West $($North + 10) 180", "57.9=Contention.CameraGame 40", "59=Shot",
        "60=Contention.Select 14 15", "60.1=Contention.Move $West $($North + 120) fast",
        "60.5=Contention.CameraLook $West $($North + 20) 180", "60.8=Contention.CameraGame 40", "61=Contention.CameraTrack $DriveSquad",
        "62.5=Shot", "65=Shot", "65.5=Contention.CameraTrack off",
        "66=Contention.CameraLook $ko 0", "66.3=Contention.CameraGame 40", "69=Shot",
        "69.5=Contention.CameraLook $ko 0", "69.8=Contention.CameraGame 150", "72=Shot",
        "73=Contention.CameraLook 700 700 0", "73.3=Contention.CameraGame 150", "76=Contention.CameraLook $ko 0",
        "76.3=Contention.CameraGame 40", "79=Shot")
    $views = @("hit_40", "drive_40a", "drive_40b", "ko_40", "ko_150", "return_40")
    $run = Invoke-ContentionCapture -Out $Out -Name "creaseb" -Schedule $at -ShotNames $views -Seconds 81 `
        -GameArgs @("-UseFixedTimeStep", "-FPS=60") `
        -LogPattern "Battle view done|Battle view: vehicle|LTV door|Vehicle damage|Contention.Select|Contention.Move|Error:" -Engine $Engine
    Write-Output "stills: $($run.Stills.Count) ($($views -join ', '))"
    Get-Content $run.Log | Select-String "LTV door: .* -> (bent|broken|missing)|Vehicle damage: soldier" | ForEach-Object { $_.Line }
}
elseif ($Set -eq "creasetime") {
    $results = @{}
    foreach ($r in 1..$Repeats) {
        $at = @("9=showhud", "9.5=Contention.LookDevWreck 1", "10=Contention.LookDev 0 0", "11=Contention.LtvDoors bent bent bent bent",
            "11.5=Contention.FxWreck ko 0 38 2", "11.6=Contention.FxWreck ko 48 38 2", "12=Contention.CameraLook 24 24 0")
        $t = 20.0
        foreach ($i in 0..3) {
            $h = if ($i % 2) { 150 } else { 40 }
            $at += "$(& $f $t)=Contention.CameraGame $h"
            $at += "$(& $f ($t + 1.5))=Contention.FrameWindow 8 h$h"
            $t += 10.0
        }
        $run = Invoke-ContentionCapture -Out (Join-Path $Out "run$r") -Name "creaset" -Schedule $at -Seconds ([int]$t + 2) -LookDev -MaxFps 0 `
            -LogPattern "Frame window|LtvDoors|FxWreck|Error:" -Engine $Engine
        foreach ($line in (Get-Content $run.Log | Select-String "Frame window (h[0-9]+): .* mean ([0-9.]+) ms .* p95 ([0-9.]+) ms.*GPU mean ([0-9.]+) ms")) {
            $m = $line.Matches[0]
            $results[$m.Groups[1].Value] += @([pscustomobject]@{ Mean = [double]$m.Groups[2].Value; P95 = [double]$m.Groups[3].Value; Gpu = [double]$m.Groups[4].Value })
        }
    }
    foreach ($k in @("h40", "h150")) {
        if (-not $results[$k]) { throw "no frame window '$k' in the logs" }
        $pick = { param($xs) $s = @($xs | Sort-Object); $s[[math]::Floor($s.Count / 2)] }
        Write-Output ("{0}: median mean {1:N2} ms, p95 {2:N2} ms, GPU {3:N2} ms over {4} windows (GPU: {5})" -f $k,
            (& $pick ($results[$k] | ForEach-Object { $_.Mean })), (& $pick ($results[$k] | ForEach-Object { $_.P95 })),
            (& $pick ($results[$k] | ForEach-Object { $_.Gpu })), $results[$k].Count,
            (($results[$k] | ForEach-Object { $_.Gpu.ToString("0.00", [cultureinfo]::InvariantCulture) }) -join " "))
    }
}
elseif ($Set -eq "closed") {
    $at = @("9=showhud")
    if ($Before) { $at += "9.2=Contention.ClosedHulls 0" }
    $views = @()
    $t = 10.0
    foreach ($pose in @("intact", "immob")) {
        $at += "$(& $f ($t - 0.6))=Contention.LookDevImmobilised $(if ($pose -eq 'immob') { 1 } else { 0 })"
        $at += "$(& $f $t)=Contention.LookDev 0 0"
        $t += 2.0
        foreach ($h in @(40, 80, 150)) {
            foreach ($side in @(@("neg", 0), @("pos", 180))) {
                $at += "$(& $f $t)=Contention.CameraLook 0 17 $($side[1])"
                $at += "$(& $f ($t + 0.3))=Contention.CameraGame $h"
                $at += "$(& $f ($t + 2.5))=Shot"
                $views += "$($pose)_$($side[0])_$($h)_single"
                if ($views.Count -eq 1) {   # the noise pair: the same single view again
                    $at += "$(& $f ($t + 3.5))=Shot"
                    $views += "noise_intact_neg_40_single"
                    $t += 1.0
                }
                $at += "$(& $f ($t + 3.0))=Contention.LtvSplit 1"
                $at += "$(& $f ($t + 4.5))=Shot"
                $views += "$($pose)_$($side[0])_$($h)_split"
                $at += "$(& $f ($t + 5.0))=Contention.LtvSplit 0"
                $t += 6.0
            }
        }
    }
    # The exposure is locked (-Exposure): auto exposure still drifts seconds after a camera move, and a pair two seconds apart
    # would count every pixel of the frame as changed.
    $run = Invoke-ContentionCapture -Out $Out -Name "closed" -Schedule $at -ShotNames $views -Seconds ([int]$t + 2) -LookDev -ExposureEv $Exposure `
        -LogPattern "Battle view: vehicle|look-dev lineup|LtvSplit|ClosedHulls|LogMaterial|Error:" -Engine $Engine
    Write-Output "stills: $($run.Stills.Count) ($($views -join ', '))"
}
elseif ($Set -eq "marks") {
    $hits = @("Contention.LtvDoorHit neg_front bounce 0.30 0.35", "Contention.LtvDoorHit neg_front pen 0.62 0.55",
        "Contention.LtvDoorHit neg_front bounce 0.80 0.30", "Contention.LtvDoorHit pos_rear bounce 0.45 0.40")
    $at = @("9=showhud", "9.2=Contention.DoorMarks $(if ($Before) { 0 } else { 1 })", "9.5=Contention.LookDevWreck 1",
        "10=Contention.LookDev 0 0", "11=Contention.LtvDoors whole whole whole whole",
        "12=$($hits[0])", "13=Contention.CameraLook 0 17 0", "13.3=Contention.CameraGame 40", "16=Shot",
        "17=$($hits[1])", "18=$($hits[2])", "19=Contention.CameraLook 0 17 0", "19.3=Contention.CameraGame 40", "22=Shot",
        "23=Contention.CameraLook 0 17 0", "23.3=Contention.CameraGame 150", "26=Shot",
        "27=Contention.CameraLook 0 38 0", "27.3=Contention.CameraGame 40", "30=Shot",
        "31=$($hits[3])", "32=Contention.CameraLook 0 17 180", "32.3=Contention.CameraGame 40", "35=Shot",
        "36=Contention.CameraLook 300 300 0", "36.3=Contention.CameraGame 150", "39=Contention.CameraLook 0 17 0",
        "39.3=Contention.CameraGame 40", "42=Shot", "43=Contention.CameraLook 0 38 0", "43.3=Contention.CameraGame 40", "46=Shot")
    $views = @("scrape_neg_40", "bent_neg_40", "bent_neg_150", "wreck_neg_40", "pos_40", "return_neg_40", "wreckret_neg_40")
    $run = Invoke-ContentionCapture -Out $Out -Name "marks" -Schedule $at -ShotNames $views -Seconds 48 -LookDev `
        -LogPattern "Battle view: vehicle|LtvDoor|LTV door|DoorMarks|LogMaterial|Error:" -Engine $Engine
    Write-Output "stills: $($run.Stills.Count) ($($views -join ', '))"
    Get-Content $run.Log | Select-String "LTV door:|Contention.LtvDoorHit" | ForEach-Object { $_.Line }
}
elseif ($Set -eq "marktime") {
    $results = @{}
    foreach ($r in 1..$Repeats) {
        $at = @("9=showhud", "9.2=Contention.DoorMarks $(if ($Before) { 0 } else { 1 })", "9.5=Contention.LookDevWreck 1",
            "10=Contention.LookDev 0 0", "11=Contention.LtvDoors whole whole whole whole", "12=Contention.CameraLook 0 24 0",
            "12.3=Contention.CameraGame 40", "16=Contention.FrameWindow 4 base", "21=Contention.FrameWindow 2 first",
            "21.5=Contention.LtvDoorHit neg_front bounce 0.30 0.35", "21.5=Contention.LtvDoorHit neg_front pen 0.62 0.55",
            "21.5=Contention.LtvDoorHit neg_front bounce 0.80 0.30", "21.5=Contention.LtvDoorHit pos_rear bounce 0.45 0.40",
            "25=Contention.FrameWindow 8 h40", "34=Contention.CameraGame 150", "36=Contention.FrameWindow 8 h150")
        $run = Invoke-ContentionCapture -Out (Join-Path $Out "run$r") -Name "markt" -Schedule $at -Seconds 46 -LookDev -MaxFps 0 `
            -LogPattern "Frame window|LtvDoor|DoorMarks|Error:" -Engine $Engine
        foreach ($line in (Get-Content $run.Log | Select-String "Frame window (\w+): .* mean ([0-9.]+) ms .* p95 ([0-9.]+) ms, worst ([0-9.]+) ms; GPU mean ([0-9.]+) ms")) {
            $m = $line.Matches[0]
            $results[$m.Groups[1].Value] += @([pscustomobject]@{ Mean = [double]$m.Groups[2].Value; P95 = [double]$m.Groups[3].Value;
                    Worst = [double]$m.Groups[4].Value; Gpu = [double]$m.Groups[5].Value })
        }
    }
    $pick = { param($xs) $s = @($xs | Sort-Object); $s[[math]::Floor($s.Count / 2)] }
    foreach ($k in @("base", "first", "h40", "h150")) {
        if (-not $results[$k]) { throw "no frame window '$k' in the logs" }
        Write-Output ("{0}: median mean {1:N2} ms, p95 {2:N2} ms, worst {3:N2} ms, GPU {4:N2} ms over {5} windows (worst: {6})" -f $k,
            (& $pick ($results[$k] | ForEach-Object { $_.Mean })), (& $pick ($results[$k] | ForEach-Object { $_.P95 })),
            (& $pick ($results[$k] | ForEach-Object { $_.Worst })), (& $pick ($results[$k] | ForEach-Object { $_.Gpu })), $results[$k].Count,
            (($results[$k] | ForEach-Object { $_.Worst.ToString("0.0", [cultureinfo]::InvariantCulture) }) -join " "))
    }
}
elseif ($Set -eq "valevolley") {
    $results = @{}
    foreach ($r in 1..$Repeats) {
        $at = @("2=Contention.DoorMarks $(if ($Before) { 0 } else { 1 })", "46=showhud")
        for ($i = 0; $i -lt $Pairs; $i++) {
            $y = $ValeY + 20 * $i
            $at += "$(& $f (48 + $i * 0.1))=Contention.Order spawn adc_ltv 0 $ValeX $y"
            $at += "$(& $f (48.5 + $i * 0.1))=Contention.Order spawn edp_ltv 1 $($ValeX + $Gap) $y"
        }
        $at += @("49=Contention.CameraLook $($ValeX + $Gap) $($ValeY + 10) 0", "49.2=Contention.CameraGame 40",
            "49.5=Contention.FrameWindow 3 fight", "55=Contention.FrameWindow 5 after", "63=Shot")
        $run = Invoke-ContentionCapture -Out (Join-Path $Out "run$r") -Name "valev" -Schedule $at -ShotNames @("ko_40") -Seconds 90 -MaxFps 0 `
            -GameArgs @("-ContentionMap=brodek_vale", "-ContentionScenario=valley", "-UseFixedTimeStep", "-FPS=60") `
            -LogPattern "Frame window|LTV door|Vehicle damage|DoorMarks|Error:" -Engine $Engine
        $doors = @(Get-Content $run.Log | Select-String "LTV door:")
        $marks = @($doors | Where-Object { $_.Line -match ", (scrape|pit) " })
        Write-Output "run $($r): $($doors.Count) door hits, $($marks.Count) marks"
        foreach ($line in (Get-Content $run.Log | Select-String "Frame window (fight|after): .* mean ([0-9.]+) ms .* p95 ([0-9.]+) ms, worst ([0-9.]+) ms; GPU mean ([0-9.]+) ms")) {
            $m = $line.Matches[0]
            $results[$m.Groups[1].Value] += @([pscustomobject]@{ Mean = [double]$m.Groups[2].Value; P95 = [double]$m.Groups[3].Value;
                    Worst = [double]$m.Groups[4].Value; Gpu = [double]$m.Groups[5].Value })
        }
    }
    $pick = { param($xs) $s = @($xs | Sort-Object); $s[[math]::Floor($s.Count / 2)] }
    foreach ($k in @("fight", "after")) {
        if (-not $results[$k]) { throw "no frame window '$k' in the logs" }
        Write-Output ("{0}: median mean {1:N2} ms, p95 {2:N2} ms, worst {3:N2} ms, GPU {4:N2} ms over {5} windows (GPU: {6})" -f $k,
            (& $pick ($results[$k] | ForEach-Object { $_.Mean })), (& $pick ($results[$k] | ForEach-Object { $_.P95 })),
            (& $pick ($results[$k] | ForEach-Object { $_.Worst })), (& $pick ($results[$k] | ForEach-Object { $_.Gpu })), $results[$k].Count,
            (($results[$k] | ForEach-Object { $_.Gpu.ToString("0.00", [cultureinfo]::InvariantCulture) }) -join " "))
    }
}
elseif ($Set -eq "battle") {
    $west = 380; $north = 140
    $at = @("46=showhud")
    for ($i = 0; $i -lt $Pairs; $i++) {
        $y = $north + 20 * $i
        $at += "$(& $f (50 + $i * 0.1))=Contention.Order spawn adc_ltv 0 $west $y"
        $at += "$(& $f (50.5 + $i * 0.1))=Contention.Order spawn edp_ltv 1 $($west + $Gap) $y"
    }
    if ($Atgm) {
        $at += "51=Contention.Order spawn edp_at_team 1 $($west + 60) $($north - 60)"
    }
    $views = @()
    $last = 0
    foreach ($s in ($ShotAt | Sort-Object)) {
        $at += @("$(& $f ($s - 1.5))=Contention.CameraLook $west $($north + 10) 180", "$(& $f ($s - 1.2))=Contention.CameraGame 40",
            "$(& $f $s)=Shot")
        $views += "line_40_$([int]$s)"
        $last = $s
    }
    $wide = $last + 2
    $at += @("$(& $f ($wide - 1.5))=Contention.CameraLook $($west + $Gap / 2) $($north + 10) 180",
        "$(& $f ($wide - 1.2))=Contention.CameraGame 150", "$(& $f $wide)=Shot")
    $views += "both_150"
    $run = Invoke-ContentionCapture -Out $Out -Name "doorb" -Schedule $at -ShotNames $views -Seconds ([int]$wide + 2) `
        -GameArgs @("-UseFixedTimeStep", "-FPS=60") `
        -LogPattern "Battle view done|Battle view: vehicle|LTV door|Vehicle damage|Missile|Error:" -Engine $Engine
    Write-Output "stills: $($run.Stills.Count) ($($views -join ', '))"
    Get-Content $run.Log | Select-String "LTV door|Vehicle damage" | ForEach-Object { $_.Line }
}
else {
    $results = @{}
    foreach ($r in 1..$Repeats) {
        $at = @("9=showhud", "10=Contention.LookDev 0 0", "11=Contention.CameraLook 0 24 180", "11.5=Contention.CameraGame 40")
        $t = 16.0
        foreach ($i in 0..5) {
            $split = $i % 2
            $at += "$(& $f $t)=$(if ($split) { $stateA } else { 'Contention.LtvDoors whole whole whole whole' })"
            $at += "$(& $f ($t + 1))=Contention.FrameWindow 8 $(if ($split) { 'split' } else { 'whole' })"
            $t += 9.5
        }
        $run = Invoke-ContentionCapture -Out (Join-Path $Out "run$r") -Name "doorf" -Schedule $at -Seconds ([int]$t + 2) -LookDev -MaxFps 0 `
            -LogPattern "Frame window|LtvDoors|Error:" -Engine $Engine
        foreach ($line in (Get-Content $run.Log | Select-String "Frame window (whole|split): .* mean ([0-9.]+) ms .* p95 ([0-9.]+) ms")) {
            $m = $line.Matches[0]
            $results[$m.Groups[1].Value] += @([pscustomobject]@{ Mean = [double]$m.Groups[2].Value; P95 = [double]$m.Groups[3].Value })
        }
    }
    foreach ($k in @("whole", "split")) {
        $means = @($results[$k] | ForEach-Object { $_.Mean } | Sort-Object)
        $p95s = @($results[$k] | ForEach-Object { $_.P95 } | Sort-Object)
        if ($means.Count -eq 0) { throw "no frame window '$k' in the logs" }
        Write-Output ("{0}: median mean {1:N2} ms, median p95 {2:N2} ms over {3} windows ({4})" -f $k, $means[[math]::Floor($means.Count / 2)],
            $p95s[[math]::Floor($p95s.Count / 2)], $means.Count,
            (($means | ForEach-Object { $_.ToString("0.00", [cultureinfo]::InvariantCulture) }) -join " "))
    }
}
