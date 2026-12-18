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
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("lookdev", "battle", "frametime")][string]$Set = "lookdev",
    [ValidateRange(1, 10)][int]$Repeats = 3,
    [ValidateRange(1, 4)][int]$Pairs = 2,
    [ValidateRange(30, 400)][int]$Gap = 90,
    [switch]$Atgm,
    [ValidateCount(1, 6)][ValidateRange(51, 200)][double[]]$ShotAt = @(58, 64, 72),
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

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
