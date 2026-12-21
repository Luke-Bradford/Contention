# Codex's turret stowage in the game (#1250, ContentionPlates' Pannier section; tools/art/court/PANNIER.md), through the #461
# launcher (off screen, low priority). Usage (PowerShell tool, repo root), after tools/unreal/setup_pannier.py:
#   & tools/unreal/run_pannier_shots.ps1 -Out D:\Contention\work\1250\vale_on -Set vale
#   & tools/unreal/run_pannier_shots.ps1 -Out D:\Contention\work\1250\vale_off -Set vale -Pannier 0
#   & tools/unreal/run_pannier_shots.ps1 -Out D:\Contention\work\1250\vale_low -Set vale -LightPreset lowsun
#   & tools/unreal/run_pannier_shots.ps1 -Out D:\Contention\work\1250\time -Set frametime
#   & tools/unreal/run_pannier_shots.ps1 -Out D:\Contention\work\1250\battle -Set battleframe
#
# -Set vale (Brodek Vale, scenario valley, fixed 1/60 s step; -Pannier is Contention.Pannier for the whole run): one ADC tank
# spawned at (-X, -Y) on the mill terrace's south flank as squad 28 (Contention.PlateHitSquad 28 keeps the staged hits on it). The
# staged hits go through the battle's plate path (Contention.CargoHit: QueuePlateHit, the same queue a sim hit reaches, and
# RecordCargo at arrival), aimed at the load in the turret's ring frame. Every case is two stills, 40 and 150 m, the camera following
# the tank from -Yaw (the load's right side) or -YawLeft (its left):
#   intact    before any hit, from the right
#   scuff     a bounce from the left rear (bearing -150, 35 degrees up) at ring (-165, -45, 95): the scuff, from the left
#   tear      a penetration from the right rear (bearing 150, 35 up) at ring (-165, 35, 95): the tear replaces the scuff
#   moving    driving to (-MoveX, -MoveY) (Contention.Move): the hull and turret turn, the cage and load go round with them
#   fire      -Shooters (default 3) -Shooter (default edp_mbt: its 125 mm round does 9 of the ADC tank's 10 hp, so two
#             penetrations kill it) spawned -Gap m further along sim y from where it stopped, 28 m apart (run_tank_state_shots.ps1's
#             duel): the sim's own hits, offered to the load while it is drawn; the stills -FireAfter s after they spawned. Read on
#             the #1250 branch (main 1355611e): the tank brewed up at tick 1920 (96.0 s; "Vehicle damage" line), its turret thrown;
#             the wreck and the thrown top keep the charred carrier and cage and draw no load. The times go stale when combat data,
#             the scenario or the sim change.
# The game's Battle tick hash lines must match between -Pannier 0 and 1 runs: the stowage changes nothing in the sim.
#
# -Set frametime (look-dev level, uncapped): Contention.LookDevColumn adc_mbt -Count 0 0, the column from 40 m (camera on its middle),
# every load torn first (Contention.CargoHit on all), then 6 s windows alternating Contention.Pannier 1 and 0 (order rotated each
# repeat), at 40 m (near_1, near_0) and 150 m (far_1, far_0). -Repeats runs; prints the median of each window's mean frame, GPU, game
# thread and draw calls.
#
# -Set battleframe (Brodek Vale, scenario valley, uncapped): the battle running with the camera on the scenario's ADC tank (squad 12)
# at 40 m, 6 s windows alternating Contention.Pannier 1 and 0 from 30 s in; the same medians.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("vale", "frametime", "battleframe")][string]$Set = "vale",
    [ValidateSet(0, 1)][int]$Pannier = 1,
    [ValidateRange(0, 1023)][double]$X = 262,
    [ValidateRange(0, 1023)][double]$Y = 472,
    [ValidateRange(0, 1023)][double]$MoveX = 222,
    [ValidateRange(0, 1023)][double]$MoveY = 486,
    [ValidateRange(-180, 180)][double]$Yaw = 180,
    [ValidateRange(-180, 180)][double]$YawLeft = 0,
    [ValidateRange(30, 400)][int]$Gap = 60,
    [ValidatePattern('^[a-z_]+$')][string]$Shooter = "edp_mbt",
    [ValidateRange(1, 5)][int]$Shooters = 3,
    [ValidateRange(5, 120)][double]$FireAfter = 30,
    [ValidateRange(1, 64)][int]$Count = 8,
    [ValidateRange(1, 10)][int]$Repeats = 3,
    [ValidateSet("", "overcast", "lowsun")][string]$LightPreset = "",
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

$f = { param($t) $t.ToString("0.0#", [cultureinfo]::InvariantCulture) }
$frameLine = "Frame window ([a-z]+_[0-9]): .* mean ([0-9.]+) ms .*GPU mean ([0-9.]+) ms.*game thread mean ([0-9.]+) ms.*draw calls mean ([0-9]+)"
$pick = { param($xs) $s = @($xs | Sort-Object); $s[[math]::Floor($s.Count / 2)] }
$report = {
    param($results, [string[]]$keys)
    foreach ($k in $keys) {
        if (-not $results[$k]) { throw "no frame window '$k' in the logs" }
        Write-Output ("{0}: median mean {1:N2} ms, GPU {2:N2} ms, game thread {3:N2} ms, draw calls {4:N0} over {5} windows" -f $k,
            (& $pick ($results[$k] | ForEach-Object { $_.Mean })), (& $pick ($results[$k] | ForEach-Object { $_.Gpu })),
            (& $pick ($results[$k] | ForEach-Object { $_.Game })), (& $pick ($results[$k] | ForEach-Object { $_.Draws })), $results[$k].Count)
    }
}
$collect = {
    param($results, $log)
    foreach ($line in (Get-Content $log | Select-String $frameLine)) {
        $m = $line.Matches[0]
        $results[$m.Groups[1].Value] += @([pscustomobject]@{ Mean = [double]$m.Groups[2].Value; Gpu = [double]$m.Groups[3].Value
                Game = [double]$m.Groups[4].Value; Draws = [double]$m.Groups[5].Value })
    }
}

if ($Set -eq "vale") {
    $squad = 28
    $at = @("2=Contention.Pannier $Pannier", "2.1=Contention.PlateHitSquad $squad", "40=showhud",
        "44=Contention.Order spawn adc_mbt 0 $(& $f $X) $(& $f $Y)")
    $views = @()
    $t = 50.0
    $look = @{ X = $X; Y = $Y; Yaw = $Yaw }
    $case = {
        param($name, [string[]]$hits, $yaw, $first = 2.7)
        foreach ($h in $hits) { $script:at += "$(& $f $script:t)=$h"; $script:t += 0.05 }
        foreach ($height in @(40, 150)) {
            $script:at += "$(& $f $script:t)=Contention.CameraLook $(& $f $look.X) $(& $f $look.Y) $(& $f $yaw)"
            $script:at += "$(& $f ($script:t + 0.1))=Contention.CameraTrack $squad"
            $script:at += "$(& $f ($script:t + 0.2))=Contention.CameraGame $height"
            $wait = if ($height -eq 40) { $first } else { 2.7 }
            $script:at += "$(& $f ($script:t + $wait))=Shot"
            $script:views += "$($name)_$height"
            $script:t += $wait + 1.0
        }
    }
    & $case "intact" @() $Yaw
    & $case "scuff" @("Contention.CargoHit -165 -45 95 -150 35 bounce") $YawLeft
    & $case "tear" @("Contention.CargoHit -165 35 95 150 35 pen") $Yaw
    $at += "$(& $f $t)=Contention.Select $squad"
    $at += "$(& $f ($t + 0.1))=Contention.Move $(& $f $MoveX) $(& $f $MoveY)"
    $at += "$(& $f ($t + 0.2))=Contention.Select"
    $t += 3.0
    $look = @{ X = $MoveX; Y = $MoveY }
    & $case "moving" @() 90.0 1.0
    $t += 9.0   # the drive over (40 m took about 12 s in #1187's run)
    foreach ($i in 0..($Shooters - 1)) {
        $at += "$(& $f ($t + 0.05 * $i))=Contention.Order spawn $Shooter 1 $(& $f ($MoveX + 28 * ($i - ($Shooters - 1) / 2))) $(& $f ($MoveY + $Gap))"
    }
    $t += $FireAfter
    & $case "fire" @() $Yaw
    $run = Invoke-ContentionCapture -Out $Out -Name "pannier_v$Pannier" -Schedule $at -ShotNames $views -Seconds ([int]$t + 3) `
        -GameArgs @("-ContentionMap=brodek_vale", "-ContentionScenario=valley", "-UseFixedTimeStep", "-FPS=60") -LightPreset $LightPreset `
        -LogPattern "Battle view: vehicle adc_mbt|Ardent cargo|CargoHit|Contention.Order|Battle tick|Vehicle damage|Brew|brew|knocked|Error:" -Engine $Engine
    Write-Output "stills: $($run.Stills.Count) ($($views -join ', '))"
    Get-Content $run.Log | Select-String "Battle tick [0-9]+ hash|Ardent cargo|Battle view: vehicle adc_mbt" |
        ForEach-Object { $_.Line -replace '^.*Display: ', '' }
}
elseif ($Set -eq "frametime") {
    $results = @{}
    foreach ($r in 1..$Repeats) {
        $order = if ($r % 2) { @(1, 0) } else { @(0, 1) }
        $at = @("9=showhud", "9.2=Contention.LookDevColumn adc_mbt $Count 0 0", "9.4=Contention.Pannier 1", "10=Contention.LookDev 0 0",
            "10.5=Contention.CameraLook 0 52 -135", "10.7=Contention.CameraGame 40", "12=Contention.CargoHit -165 35 95 150 35 pen")
        $t = 14.0
        foreach ($height in @(40, 150)) {
            $label = if ($height -eq 40) { "near" } else { "far" }
            $at += "$(& $f $t)=Contention.CameraGame $height"
            $t += 1.5
            foreach ($round in 1..2) {
                foreach ($v in $order) {
                    $at += "$(& $f $t)=Contention.Pannier $v"
                    $at += "$(& $f ($t + 1.0))=Contention.FrameWindow 6 $($label)_$v"
                    $t += 8.0
                }
            }
        }
        $run = Invoke-ContentionCapture -Out (Join-Path $Out "run$r") -Name "panniert" -Schedule $at -Seconds ([int]$t + 2) -LookDev -MaxFps 0 `
            -LogPattern "Frame window|Ardent cargo|Battle view: vehicle adc_mbt|Error:" -Engine $Engine
        & $collect $results $run.Log
    }
    & $report $results @("near_1", "near_0", "far_1", "far_0")
}
else {
    $results = @{}
    foreach ($r in 1..$Repeats) {
        $order = if ($r % 2) { @(1, 0) } else { @(0, 1) }
        $at = @("2=Contention.Pannier 1", "28=showhud", "28.5=Contention.CameraTrack 12", "29=Contention.CameraGame 40")
        $t = 30.0
        foreach ($round in 1..3) {
            foreach ($v in $order) {
                $at += "$(& $f $t)=Contention.Pannier $v"
                $at += "$(& $f ($t + 1.0))=Contention.FrameWindow 6 battle_$v"
                $t += 8.0
            }
        }
        $run = Invoke-ContentionCapture -Out (Join-Path $Out "run$r") -Name "pannierb" -Schedule $at -Seconds ([int]$t + 2) -MaxFps 0 `
            -GameArgs @("-ContentionMap=brodek_vale", "-ContentionScenario=valley") `
            -LogPattern "Frame window|Ardent cargo|Battle view: vehicle adc_mbt|Error:" -Engine $Engine
        & $collect $results $run.Log
    }
    & $report $results @("battle_1", "battle_0")
}
