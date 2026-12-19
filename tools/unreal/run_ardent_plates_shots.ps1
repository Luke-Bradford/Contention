# Codex's moving Ardent plates in the game (#1187, ContentionPlates; tools/art/court ardent_damage.json and spur_release.json),
# through the #461 launcher (off screen, low priority). Usage (PowerShell tool, repo root), after tools/unreal/setup_ardent_plates.py:
#   & tools/unreal/run_ardent_plates_shots.ps1 -Out D:\Contention\work\1187\vale_v1 -Set vale -Version 1
#   & tools/unreal/run_ardent_plates_shots.ps1 -Out D:\Contention\work\1187\vale_v2 -Set vale -Version 2
#   & tools/unreal/run_ardent_plates_shots.ps1 -Out D:\Contention\work\1187\time -Set frametime
# -Version picks the set (Contention.Plates): 2 the shorter Spur set (the game's default since #1187), 1 the original ArdentDamage916
# plates, 0 #1175's fixed fittings.
#
# -Set vale (Brodek Vale, scenario valley, fixed 1/60 s step): one ADC tank spawned at (-X, -Y), on the mill terrace's south flank
# (the ground there tilts 7 to 9 degrees under a landing plate), as squad 28 (the scenario has squads 0..27). Contention.PlateHitSquad
# 28 keeps the staged hits on it (squad 12, the scenario's own ADC tank, is left alone). The staged hits go through the battle's plate
# path (Contention.PlateHit: QueuePlateHit, the same Record a sim hit reaches), at seat centres -300 + 97 i cm along the hull
# (ardent_sides.h), z cm above the hull's foot; the camera sees the right side (yaw -Yaw, then 90 once it drives west). Every case is
# two stills, 40 and 150 m:
#   intact            before any hit
#   fight             -Shooter (default edp_ltv) spawned -Gap m east of the tank (on its right) just after: the sim's own hits through
#                     the battle's path (the "Ardent plate: soldier N" lines with no Contention.PlateHit line before them), 4.5 s in;
#                     the staged cases start 14 s after it spawned (the tank has knocked it out by then)
#   scrape            a low pass at z 95 on right seat 4 (x 88: under the Spur set's lower edge, on the original plate) and a scrape
#                     at z 150 on right seat 5 (x 185)
#   pen               a penetration into the scrape on right seat 5 (a hole in the scraped plate)
#   moving            the tank driving west along the flank (Contention.Move -MoveX -MoveY), a loss on left seat 2 and right seat 2
#                     (x -106) 1 s into the drive; the 40 m still 0.6 s after the loss (the plate in the air), camera following
#   gap               a penetration into right seat 2's empty seat (meets no plate: the hull contact stands)
#   pool              eight losses at once (left seats 0, 1, 3, 4, 5, 6, right 0, 1) and a ninth (right seat 3) the full pool keeps
#                     holed; the 40 m still 0.5 s after (eight in the air)
#   shoulder          the plates lying on the flank, 3 s later (the log's "came to rest ... on ground tilted N deg" lines)
#   return            after the camera went 600 m away for 4 s: the same tank and plates again
# The game's Battle tick hash lines must match between the -Version runs: the same sim, so the same hit stream.
#
# -Set frametime (look-dev level, uncapped): Contention.LookDevColumn adc_mbt 8 0 0, the column from 40 m (camera on its middle,
# (0, 52)); per version (0, 1, 2, order rotated each run): intact_v an 8 s window, far_v the same from 150 m (the rail and rack cut, the
# plates still drawn); for 1 and 2 also marks_v (6 s after a bounce on every
# seat of every tank: 112 marked plates) and loss_v (a 3 s window from just before one loss on each of the eight tanks: eight plates
# falling at once). -Repeats runs; prints the median of each window's mean frame, GPU, game thread and draw calls.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("vale", "frametime")][string]$Set = "vale",
    [ValidateSet(0, 1, 2)][int]$Version = 2,
    [ValidateRange(0, 1023)][double]$X = 262,
    [ValidateRange(0, 1023)][double]$Y = 472,
    [ValidateRange(0, 1023)][double]$MoveX = 222,
    [ValidateRange(0, 1023)][double]$MoveY = 486,
    [ValidateRange(-180, 180)][double]$Yaw = 180,
    [ValidateRange(30, 300)][int]$Gap = 90,
    [ValidatePattern('^[a-z_]+$')][string]$Shooter = "edp_ltv",
    [ValidateRange(1, 10)][int]$Repeats = 3,
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

$f = { param($t) $t.ToString("0.0#", [cultureinfo]::InvariantCulture) }
$seat = { param($i) -300 + 97 * $i }

if ($Set -eq "vale") {
    $squad = 28
    $at = @("2=Contention.Plates $Version", "2.1=Contention.PlateHitSquad $squad", "40=showhud",
        "44=Contention.Order spawn adc_mbt 0 $(& $f $X) $(& $f $Y)")
    $views = @()
    $t = 50.0
    # Where the camera looks from (yaw) and at: the tank's spawn point, then the end of its drive.
    $look = @{ X = $X; Y = $Y; Yaw = $Yaw }
    # One case: the camera on the tank (following it) at 40 m, a still, then 150 m and a still; Hits at the case's start.
    $case = {
        param($name, [string[]]$hits, $first = 2.7)
        foreach ($h in $hits) { $script:at += "$(& $f $script:t)=$h"; $script:t += 0.05 }
        foreach ($height in @(40, 150)) {
            $script:at += "$(& $f $script:t)=Contention.CameraLook $(& $f $look.X) $(& $f $look.Y) $(& $f $look.Yaw)"
            $script:at += "$(& $f ($script:t + 0.1))=Contention.CameraTrack $squad"
            $script:at += "$(& $f ($script:t + 0.2))=Contention.CameraGame $height"
            $wait = if ($height -eq 40) { $first } else { 2.7 }
            $script:at += "$(& $f ($script:t + $wait))=Shot"
            $script:views += "$($name)_$height"
            $script:t += $wait + 1.0
        }
    }
    & $case "intact" @()
    # The sim's own hits first, while every plate is on: the shooter on the tank's right (it faces north at spawn).
    $at += "$(& $f $t)=Contention.Order spawn $Shooter 1 $(& $f ($X + $Gap)) $(& $f $Y)"
    $fightStart = $t
    $t += 4.5
    & $case "fight" @()
    $t = [math]::Max($t, $fightStart + 14.0)   # the shooter is knocked out about 11 s after it spawns (the tank's gun)
    & $case "scrape" @("Contention.PlateHit right $(& $seat 4) 95 bounce", "Contention.PlateHit right $(& $seat 5) 150 bounce")
    & $case "pen" @("Contention.PlateHit right $(& $seat 5) 150 pen")
    $at += "$(& $f $t)=Contention.Select $squad"
    $at += "$(& $f ($t + 0.1))=Contention.Move $(& $f $MoveX) $(& $f $MoveY)"
    $at += "$(& $f ($t + 0.2))=Contention.Select"
    $t += 1.0
    # Driving west: its right side faces north, seen from the north (yaw 90: looking south).
    $look = @{ X = $MoveX; Y = $MoveY; Yaw = 90.0 }
    & $case "moving" @("Contention.PlateHit left $(& $seat 2) 150 loss", "Contention.PlateHit right $(& $seat 2) 150 loss") 0.6
    $t += 9.0   # the drive over (it turns first: 40 m took about 12 s): the camera's look point is where the tank stops
    & $case "gap" @("Contention.PlateHit right $(& $seat 2) 150 pen")
    $pool = @()
    foreach ($i in @(0, 1, 3, 4, 5, 6)) { $pool += "Contention.PlateHit left $(& $seat $i) 150 loss" }
    foreach ($i in @(0, 1, 3)) { $pool += "Contention.PlateHit right $(& $seat $i) 150 loss" }
    & $case "pool" $pool 0.5
    $t += 3.0
    & $case "shoulder" @()
    $at += "$(& $f $t)=Contention.CameraTrack off"
    $at += "$(& $f ($t + 0.1))=Contention.CameraLook 900 100 0"
    $at += "$(& $f ($t + 0.2))=Contention.CameraGame 150"
    $t += 4.0
    & $case "return" @()
    $run = Invoke-ContentionCapture -Out $Out -Name "plates_v$Version" -Schedule $at -ShotNames $views -Seconds ([int]$t + 3) `
        -GameArgs @("-ContentionMap=brodek_vale", "-ContentionScenario=valley", "-UseFixedTimeStep", "-FPS=60") `
        -LogPattern "Battle view: vehicle adc_mbt|Ardent plate|PlateHit|Contention.Order|Battle tick|Vehicle damage|Error:" -Engine $Engine
    $log = Get-Content $run.Log
    Write-Output "stills: $($run.Stills.Count) ($($views -join ', '))"
    $log | Select-String "Battle tick [0-9]+ hash|Ardent plates \(#1187\)" | ForEach-Object { $_.Line -replace '^.*Display: ', '' }
}
else {
    $results = @{}
    foreach ($r in 1..$Repeats) {
        $k = ($r - 1) % 3
        $order = @($k, (($k + 1) % 3), (($k + 2) % 3))
        $at = @("9=showhud", "9.2=Contention.LookDevColumn adc_mbt 8 0 0")
        $t = 10.0
        $rebuild = {
            param($v)
            $script:at += "$(& $f $script:t)=Contention.Plates $v"
            $script:at += "$(& $f ($script:t + 0.2))=Contention.LookDev 0 0"
            $script:at += "$(& $f ($script:t + 0.5))=Contention.CameraLook 0 52 -135"
            $script:at += "$(& $f ($script:t + 0.7))=Contention.CameraGame 40"
            $script:t += 3.0
        }
        foreach ($v in $order) {
            & $rebuild $v
            $at += "$(& $f $t)=Contention.FrameWindow 8 intact_$v"
            $t += 10.0
            $at += "$(& $f $t)=Contention.CameraGame 150"
            $at += "$(& $f ($t + 1.0))=Contention.FrameWindow 8 far_$v"
            $at += "$(& $f ($t + 10.0))=Contention.CameraGame 40"
            $t += 11.0
            if ($v -gt 0) {
                foreach ($side in @("left", "right")) {
                    foreach ($i in 0..6) { $at += "$(& $f $t)=Contention.PlateHit $side $(& $seat $i) 150 bounce" }
                }
                $t += 1.0
                $at += "$(& $f $t)=Contention.FrameWindow 6 marks_$v"
                $t += 8.0
                & $rebuild $v
                $at += "$(& $f $t)=Contention.FrameWindow 3 loss_$v"
                $at += "$(& $f ($t + 0.2))=Contention.PlateHit left $(& $seat 3) 150 loss"
                $t += 5.0
            }
        }
        $run = Invoke-ContentionCapture -Out (Join-Path $Out "run$r") -Name "platest" -Schedule $at -Seconds ([int]$t + 2) -LookDev -MaxFps 0 `
            -LogPattern "Frame window|Ardent plates|Battle view: vehicle adc_mbt|Error:" -Engine $Engine
        foreach ($line in (Get-Content $run.Log | Select-String "Frame window ([a-z]+_[0-9]): .* mean ([0-9.]+) ms .*GPU mean ([0-9.]+) ms.*game thread mean ([0-9.]+) ms.*draw calls mean ([0-9]+)")) {
            $m = $line.Matches[0]
            $results[$m.Groups[1].Value] += @([pscustomobject]@{ Mean = [double]$m.Groups[2].Value; Gpu = [double]$m.Groups[3].Value;
                    Game = [double]$m.Groups[4].Value; Draws = [double]$m.Groups[5].Value })
        }
    }
    $pick = { param($xs) $s = @($xs | Sort-Object); $s[[math]::Floor($s.Count / 2)] }
    foreach ($k in @("intact_0", "intact_1", "intact_2", "far_0", "far_1", "far_2", "marks_1", "marks_2", "loss_1", "loss_2")) {
        if (-not $results[$k]) { throw "no frame window '$k' in the logs" }
        Write-Output ("{0}: median mean {1:N2} ms, GPU {2:N2} ms, game thread {3:N2} ms, draw calls {4:N0} over {5} windows" -f $k,
            (& $pick ($results[$k] | ForEach-Object { $_.Mean })), (& $pick ($results[$k] | ForEach-Object { $_.Gpu })),
            (& $pick ($results[$k] | ForEach-Object { $_.Game })), (& $pick ($results[$k] | ForEach-Object { $_.Draws })), $results[$k].Count)
    }
}
