# The loose plates' ground marks in the game (#1229, ContentionPlates::FMark; tools/art/court/SKID.md), through the #461 launcher (off
# screen, low priority). Usage (PowerShell tool, repo root), after tools/unreal/setup_ardent_plates.py and setup_plate_marks.py:
#   & tools/unreal/run_plate_marks_shots.ps1 -Out D:\Contention\work\1229\vale -Set vale
#   & tools/unreal/run_plate_marks_shots.ps1 -Out D:\Contention\work\1229\cost -Set cost
#
# -Set vale (Brodek Vale, scenario valley, fixed 1/60 s step): one ADC tank (Spur plates) spawned at (-X, -Y) on the mill terrace's
# south flank (the ground tilts 7 to 9 degrees there, #1187) as squad 28; Contention.PlateHit tears plates off its right side through
# the battle's own path. Each case is four stills: 40 m with the marks on, the same with Contention.PlateMarks 0 (hidden), then 150 m on
# and off. The camera tracks the tank looking from -Yaw.
#   first      one loss (right seat 2), the plate lying 3 s later: its strikes on the slope (a sheet keeps up to three)
#   overlap    five more losses at once (right seats 0, 1, 3, 4, 5): sheets striking over and beside each other
#   cut        the same at 150 m with Contention.PlateMarkCullM -CullM (the distance cutoff), then the cut off again
#   return     after the camera went 600 m away for 4 s: the same marks again (nothing about them is the camera's)
#   fog        a second ADC tank of the other side (squad 29) at (-FogX, -FogY), out of the first side's sight: three losses on it
#              (fog off for the hits only: Contention.PlateHit reaches drawn tanks) fall while it is hidden and make no mark (the
#              summary's "hidden by fog"); the still shows those plates on unmarked ground (fog off again so the tank is drawn), then
#              three more losses with fog off mark the ground.
# The summary lines (Ardent plate marks (#1229): ...) give the counts, memory, ground queries and rebuild time.
#
# -Set cost (the same map and spawn, uncapped, no fixed step): per round (-Repeats, order rotated) a fresh tank for each of on and off:
# a 4 s window from just before seven losses on its right side (fall_on / fall_off: the solver, the trail and the rebuilds), then a
# 6 s window with them lying (lie_on / lie_off: the marks drawn or not). Prints the median of each window's mean frame, GPU, game
# thread and draw calls, and the summary line.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("vale", "cost")][string]$Set = "vale",
    [ValidateRange(0, 1023)][double]$X = 262,
    [ValidateRange(0, 1023)][double]$Y = 472,
    [ValidateRange(-180, 180)][double]$Yaw = 180,
    [ValidateRange(0, 1023)][double]$FogX = 950,
    [ValidateRange(0, 1023)][double]$FogY = 560,
    [ValidateRange(20, 500)][double]$CullM = 120,
    [ValidateRange(1, 10)][int]$Repeats = 3,
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

$f = { param($t) $t.ToString("0.0#", [cultureinfo]::InvariantCulture) }
$seat = { param($i) -300 + 97 * $i }
$game = @("-ContentionMap=brodek_vale", "-ContentionScenario=valley")
$pattern = "Ardent plate|PlateHit|PlateMark|Contention.Order|Contention.Fog|Battle tick|Frame window|Error:"

if ($Set -eq "vale") {
    $at = @("2=Contention.Plates 2", "2.1=Contention.PlateHitSquad 28", "40=showhud",
        "44=Contention.Order spawn adc_mbt 0 $(& $f $X) $(& $f $Y)")
    $views = @()
    $t = 50.0
    $look = @{ X = $X; Y = $Y; Yaw = $Yaw; Squad = 28 }
    # The camera on the tank at a height, then a still with the marks on and one with them hidden.
    $pair = {
        param($name, $height, $wait = 2.7)
        $script:at += "$(& $f $script:t)=Contention.CameraLook $(& $f $look.X) $(& $f $look.Y) $(& $f $look.Yaw)"
        $script:at += "$(& $f ($script:t + 0.1))=Contention.CameraTrack $($look.Squad)"
        $script:at += "$(& $f ($script:t + 0.2))=Contention.CameraGame $height"
        $script:at += "$(& $f ($script:t + $wait))=Shot"
        $script:at += "$(& $f ($script:t + $wait + 0.3))=Contention.PlateMarks 0"
        $script:at += "$(& $f ($script:t + $wait + 0.8))=Shot"
        $script:at += "$(& $f ($script:t + $wait + 1.1))=Contention.PlateMarks 1"
        $script:views += "$($name)_$($height)_on", "$($name)_$($height)_off"
        $script:t += $wait + 1.6
    }
    $case = {
        param($name, [string[]]$hits, $settle = 3.0)
        foreach ($h in $hits) { $script:at += "$(& $f $script:t)=$h"; $script:t += 0.05 }
        $script:t += $settle
        & $pair $name 40
        & $pair $name 150
    }
    & $case "first" @("Contention.PlateHit right $(& $seat 2) 150 loss")
    $more = @()
    foreach ($i in @(0, 1, 3, 4, 5)) { $more += "Contention.PlateHit right $(& $seat $i) 150 loss" }
    & $case "overlap" $more
    $at += "$(& $f $t)=Contention.PlateMarkCullM $(& $f $CullM)"
    $t += 0.2
    & $pair "cut" 150
    & $pair "cut" 40
    $at += "$(& $f $t)=Contention.PlateMarkCullM 0"
    $t += 0.2
    $at += "$(& $f $t)=Contention.CameraTrack off"
    $at += "$(& $f ($t + 0.1))=Contention.CameraLook 900 100 0"
    $at += "$(& $f ($t + 0.2))=Contention.CameraGame 150"
    $t += 4.0
    & $pair "return" 40
    # Fog: the other side's tank, its plates falling while nobody of the first side sees it. Contention.PlateHit reaches only a drawn
    # tank, so fog is off for the three hits and back on 0.1 s later, before the plates reach the ground (about 0.6 s).
    $at += "$(& $f $t)=Contention.Order spawn adc_mbt 1 $(& $f $FogX) $(& $f $FogY)"
    $at += "$(& $f ($t + 0.1))=Contention.PlateHitSquad 29"
    $t += 4.0
    $at += "$(& $f $t)=Contention.Fog 0"
    $t += 0.2
    foreach ($i in @(1, 3, 5)) { $at += "$(& $f $t)=Contention.PlateHit right $(& $seat $i) 150 loss"; $t += 0.05 }
    $at += "$(& $f ($t + 0.05))=Contention.Fog 1"
    $t += 4.0
    $look = @{ X = $FogX; Y = $FogY; Yaw = $Yaw; Squad = 29 }
    $at += "$(& $f $t)=Contention.Fog 0"
    $t += 0.2
    & $pair "fog_hidden" 40
    foreach ($i in @(0, 2, 4)) { $at += "$(& $f $t)=Contention.PlateHit right $(& $seat $i) 150 loss"; $t += 0.05 }
    $t += 4.0
    & $pair "fog_off" 40
    $run = Invoke-ContentionCapture -Out $Out -Name "marks" -Schedule $at -ShotNames $views -Seconds ([int]$t + 3) `
        -GameArgs ($game + @("-UseFixedTimeStep", "-FPS=60")) -LogPattern $pattern -Engine $Engine
    $log = Get-Content $run.Log
    Write-Output "stills: $($run.Stills.Count) ($($views -join ', '))"
    $log | Select-String "Battle tick [0-9]+ hash|Ardent plate marks|came to rest" | ForEach-Object { $_.Line -replace '^.*Display: ', '' }
}
else {
    $results = @{}
    $summary = @()
    foreach ($r in 1..$Repeats) {
        $order = if ($r % 2) { @(1, 0) } else { @(0, 1) }
        $at = @("2=Contention.Plates 2", "40=showhud")
        $t = 44.0
        $squad = 28
        foreach ($on in $order) {
            $label = if ($on) { "on" } else { "off" }
            $at += "$(& $f $t)=Contention.Order spawn adc_mbt 0 $(& $f $X) $(& $f ($Y + 30 * ($squad - 28)))"
            $at += "$(& $f ($t + 0.1))=Contention.PlateHitSquad $squad"
            $at += "$(& $f ($t + 0.2))=Contention.PlateMarks $on"
            $at += "$(& $f ($t + 0.3))=Contention.CameraLook $(& $f $X) $(& $f ($Y + 30 * ($squad - 28))) $(& $f $Yaw)"
            $at += "$(& $f ($t + 0.4))=Contention.CameraGame 40"
            $t += 4.0
            $at += "$(& $f $t)=Contention.FrameWindow 4 fall_$label"
            foreach ($i in 0..6) { $at += "$(& $f ($t + 0.2))=Contention.PlateHit right $(& $seat $i) 150 loss" }
            $t += 6.0
            $at += "$(& $f $t)=Contention.FrameWindow 6 lie_$label"
            $t += 8.0
            $squad += 1
        }
        $run = Invoke-ContentionCapture -Out (Join-Path $Out "run$r") -Name "markcost" -Schedule $at -Seconds ([int]$t + 2) -MaxFps 0 `
            -GameArgs $game -LogPattern $pattern -Engine $Engine
        $lines = Get-Content $run.Log
        foreach ($line in ($lines | Select-String "Frame window ([a-z]+_[a-z]+): .* mean ([0-9.]+) ms .*GPU mean ([0-9.]+) ms.*game thread mean ([0-9.]+) ms.*draw calls mean ([0-9]+)")) {
            $m = $line.Matches[0]
            $results[$m.Groups[1].Value] += @([pscustomobject]@{ Mean = [double]$m.Groups[2].Value; Gpu = [double]$m.Groups[3].Value;
                    Game = [double]$m.Groups[4].Value; Draws = [double]$m.Groups[5].Value })
        }
        $summary += ($lines | Select-String "Ardent plate marks \(#1229\)" | ForEach-Object { "run ${r}: " + ($_.Line -replace '^.*Display: ', '') })
    }
    $pick = { param($xs) $s = @($xs | Sort-Object); $s[[math]::Floor($s.Count / 2)] }
    foreach ($k in @("fall_on", "fall_off", "lie_on", "lie_off")) {
        if (-not $results[$k]) { throw "no frame window '$k' in the logs" }
        Write-Output ("{0}: median mean {1:N2} ms, GPU {2:N2} ms, game thread {3:N2} ms, draw calls {4:N0} over {5} windows" -f $k,
            (& $pick ($results[$k] | ForEach-Object { $_.Mean })), (& $pick ($results[$k] | ForEach-Object { $_.Gpu })),
            (& $pick ($results[$k] | ForEach-Object { $_.Game })), (& $pick ($results[$k] | ForEach-Object { $_.Draws })), $results[$k].Count)
    }
    $summary
}
