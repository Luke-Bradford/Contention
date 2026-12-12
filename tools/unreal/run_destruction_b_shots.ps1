# Destruction B (#616): the cosmetic layer on the village, seen from the game camera at 40 m and 150 m before and after, and one
# close shot of a holed face. Howitzers of player 0 are spawned off the south edge and fire at village_house_1 (476..498, 460..472:
# SP 132, states at 20 / 53 / 93 / 132; a 155 mm hit is 45 points). Slice scenario, fog off, off screen, below normal priority,
# 60 fps cap (#461). -FrameTime instead measures the frame rate of the same fight with the cosmetic layer on and off
# (Contention.DestructionFx 1 / 0), -Repeats times each, uncapped, no shots.
# Usage: & tools/unreal/run_destruction_b_shots.ps1 -Out D:\Contention\work\616\run1 [-Howitzers 2]
#        & tools/unreal/run_destruction_b_shots.ps1 -Out D:\Contention\work\616\ft -FrameTime -Repeats 3
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateRange(1, 6)][int]$Howitzers = 4,
    [switch]$FrameTime,
    [ValidateRange(1, 10)][int]$Repeats = 3,
    [string]$Name = "destruction_b",
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

$target = @(487, 466)
$scenario = Get-Content (Join-Path $PSScriptRoot "..\..\data\maps\greybox_01\scenario_slice.json") -Raw | ConvertFrom-Json
$firstSpawned = @($scenario.forces).Count
function New-Fight {
    $s = @()
    $t = 5.0
    foreach ($i in 1..$Howitzers) {
        $s += "$t=Contention.Order spawn adc_artillery 0 $(150 + 60 * ($i - 1)) -1200"
        $t += 0.3
    }
    # Two fire missions per gun, 30 s apart: the first guns' shells scatter, and a house takes several 155 mm hits.
    foreach ($t0 in @(62.0, 92.0)) {
        $t = $t0
        for ($k = 0; $k -lt $Howitzers; $k++) {
            $s += "$t=Contention.Order mission $($firstSpawned + $k) $($target[0]) $($target[1])"
            $t += 0.3
        }
    }
    return $s
}
$fight = New-Fight
if ($FrameTime) {
    $results = @{}
    foreach ($i in 1..$Repeats) {
        foreach ($fx in @(0, 1)) {
            # The camera on the village at the slice height from 46 s; the fire mission at 62 s; the run is 155 s either way.
            $at = $fight + @("46=Contention.CameraPreset rts150", "46.3=Contention.CameraLook 487 466 -90")
            $n = "fx${fx}_$i"
            $run = Invoke-ContentionCapture -Out "$Out\$n" -Name $n -Schedule $at -Seconds 155 -MaxFps 0 `
                -GameArgs @("-ContentionScenario=slice", "-ContentionNoFog", "-ExecCmds=`"Contention.DestructionFx $fx`"") `
                -LogPattern "Battle view done|Destruction fx|Error:" -Engine $Engine
            $line = (Get-Content $run.Log | Select-String "Battle view done").Line
            if ($line -notmatch "= ([0-9.]+) fps") { throw "no fps line in run $n" }
            if (-not $results.ContainsKey($fx)) { $results[$fx] = @() }
            $results[$fx] += [double]$Matches[1]
            Write-Output ("fx {0} run {1}: {2} fps" -f $fx, $i, $Matches[1])
        }
    }
    foreach ($fx in @(0, 1)) {
        $sorted = $results[$fx] | Sort-Object
        Write-Output ("fx {0}: median {1:N1} fps of {2} (min {3:N1}, max {4:N1}); {5:N2} ms" -f $fx, $sorted[[int][math]::Floor($sorted.Count / 2)], $sorted.Count, $sorted[0], $sorted[-1], (1000 / $sorted[[int][math]::Floor($sorted.Count / 2)]))
    }
    return
}

$schedule = @()
$views = @(@("house_40", 487, 466, 40), @("house_150", 487, 466, 150))
function Add-Views([double]$When) {
    $at = $When
    foreach ($v in $views) {
        $script:schedule += "$at=Contention.CameraHeight $($v[3])"
        $script:schedule += "$($at + 0.5)=Contention.CameraLook $($v[1]) $($v[2]) -90"
        $script:schedule += "$($at + 2.0)=Shot showui"
        $at += 3.0
    }
}
$schedule += $fight
Add-Views 46.0
Add-Views 140.0
# A close shot of the south face of the house (its middle is (487, 460)).
$schedule += "147=Contention.CameraHeight 14"
$schedule += "147.5=Contention.CameraLook 487 456 -90"
$schedule += "149=Shot showui"
$names = @("before_house_40", "before_house_150", "after_house_40", "after_house_150", "after_house_close")
$null = Invoke-ContentionCapture -Out $Out -Name $Name -Schedule $schedule -ShotNames $names -Seconds 155 `
    -GameArgs @("-ContentionScenario=slice", "-ContentionNoFog") -LogPattern "Scenery|Order|hash|fps|Error|Destruction fx|Map view: building village_house_1" -Engine $Engine
