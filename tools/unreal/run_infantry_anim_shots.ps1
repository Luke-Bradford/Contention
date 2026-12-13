# Infantry animation captures and frame time (#818): the soldiers' clips and deaths seen from the game camera at 40 m and
# 90 m, before and after a change, through the #461 launcher (off screen, low priority, 60 fps cap except for frame time).
# Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_infantry_anim_shots.ps1 -Out D:\Contention\work\818\after [-Set poses|fight|frametime|crowd]
# -Set poses (look-dev level): the lineup's soldiers in each clip (Contention.LookDevPose), from the game camera
#   (Contention.CameraGame, the zoom bands' own pitch) at 40 m, then at 90 m. Clips: Walk Run CrouchWalk Kneel KneelFire
#   Prone Crawl Dive Dead; a name the build does not know leaves the clip before it playing (the "before" build has no
#   CrouchWalk or Dive). Dead is shot 0.6 s and 3.5 s after the order (falling, then lying).
# -Set fight (battle, plain demo): the infantry clash at ~41-47 s from the game camera at 40 m and 90 m.
# -Set frametime (battle, plain demo, uncapped): the "Battle view done" fps line of a 60 s run with the camera on the
#   clash at 90 m, -Repeats times; prints each run and the median.
# -Set crowd (look-dev level, uncapped; needs the #818 build): Contention.LookDevCrowd stands -Crowd soldiers in a grid
#   playing a mix of clips, the camera at 90 m over them; the fps line of a run where they stay alive, then of a run
#   where every one dies at 20 s (ragdolls falling and settling), -Repeats times each.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("poses", "fight", "frametime", "crowd")][string]$Set = "poses",
    [ValidateRange(1, 10)][int]$Repeats = 3,
    [ValidateRange(8, 1000)][int]$Crowd = 240,
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

function Get-Fps([string]$Log) {
    $line = (Get-Content $Log | Select-String "Battle view done").Line
    if ($line -notmatch "= ([0-9.]+) fps") { throw "no fps line in $Log" }
    return [double]$Matches[1]
}

function Write-Median([string]$Name, [double[]]$Values) {
    $sorted = $Values | Sort-Object
    Write-Output ("{0}: median {1:N1} fps of {2} (min {3:N1}, max {4:N1})" -f $Name, $sorted[[int][math]::Floor($sorted.Count / 2)],
        $sorted.Count, $sorted[0], $sorted[-1])
}

if ($Set -eq "poses") {
    # The lineup stands 3 m apart from (0, 0) going east: eight soldiers, centre ~(10.5, 0).
    $schedule = @("3=Contention.LookDev 0 0", "3.5=Contention.CameraPreset off", "4=Contention.CameraLook 10.5 0 -90")
    $names = @()
    $t = 8
    foreach ($h in @(40, 90)) {
        $schedule += "$($t - 2)=Contention.CameraGame $h"
        foreach ($p in @("Walk", "Run", "CrouchWalk", "Kneel", "KneelFire", "Prone", "Crawl", "Dive", "Dead")) {
            if ($p -eq "Dead") {
                $schedule += @("$t=Contention.LookDevPose Idle", "$($t + 1.5)=Contention.LookDevPose Dead",
                    "$($t + 2.1)=Shot showui", "$($t + 5)=Shot showui")
                $names += @("$($h)m_Dead_falling", "$($h)m_Dead_lying")
                $t += 6
            }
            else {
                $schedule += @("$t=Contention.LookDevPose $p", "$($t + 2.6)=Shot showui")
                $names += "$($h)m_$p"
                $t += 3.5
            }
        }
    }
    $null = Invoke-ContentionCapture -Out $Out -Name "poses" -Schedule $schedule -ShotNames $names -Seconds ([int]$t + 2) `
        -LookDev -LogPattern "fps|look-dev|ragdoll|Error" -Engine $Engine
}
if ($Set -eq "fight") {
    $schedule = @(
        "34=Contention.CameraLook 0 60 -90", "34.5=Contention.CameraGame 40", "41=Shot showui", "43=Shot showui",
        "43.5=Contention.CameraGame 90", "45.5=Shot showui", "47=Shot showui")
    $names = @("clash_40m_a", "clash_40m_b", "clash_90m_a", "clash_90m_b")
    $null = Invoke-ContentionCapture -Out $Out -Name "fight" -Schedule $schedule -ShotNames $names -Seconds 50 `
        -GameArgs @("-ContentionMap=plain") -LogPattern "fps|hash|ragdoll|Error" -Engine $Engine
}
if ($Set -eq "frametime") {
    $fps = @()
    foreach ($i in 1..$Repeats) {
        $schedule = @("30=Contention.CameraLook 0 60 -90", "30.5=Contention.CameraGame 90")
        $null = Invoke-ContentionCapture -Out "$Out\frametime_$i" -Name "frametime_$i" -Schedule $schedule -Seconds 60 -MaxFps 0 `
            -GameArgs @("-ContentionMap=plain") -LogPattern "Battle view done|ragdoll|Error:" -Engine $Engine
        $fps += Get-Fps "$Out\frametime_$i\frametime_$i.log"
        Write-Output ("frametime run {0}: {1:N1} fps" -f $i, $fps[-1])
    }
    Write-Median "frametime" $fps
}
if ($Set -eq "crowd") {
    # Contention.LookDevCrowd <x> <y> <count>: a grid 2 m apart, ~31 m square for 240; centre it under the camera.
    $side = [math]::Ceiling([math]::Sqrt($Crowd)) * 2
    $configs = @(
        @{ Name = "alive"; Extra = @() },
        @{ Name = "dying"; Extra = @("20=Contention.LookDevPose Dead") }
    )
    $results = @{}
    foreach ($i in 1..$Repeats) {
        foreach ($c in $configs) {
            $schedule = @("3=Contention.LookDevCrowd 0 0 $Crowd", "3.5=Contention.CameraPreset off",
                "4=Contention.CameraLook $($side / 2) $($side / 2) -90", "4.5=Contention.CameraGame 90") + $c.Extra
            $name = "crowd_$($c.Name)_$i"
            $null = Invoke-ContentionCapture -Out "$Out\$name" -Name $name -Schedule $schedule -Seconds 40 -MaxFps 0 -LookDev `
                -LogPattern "Battle view done|look-dev|ragdoll|Error:" -Engine $Engine
            if (-not $results.ContainsKey($c.Name)) { $results[$c.Name] = @() }
            $results[$c.Name] += Get-Fps "$Out\$name\$name.log"
            Write-Output ("crowd {0} run {1}: {2:N1} fps" -f $c.Name, $i, $results[$c.Name][-1])
        }
    }
    foreach ($c in $configs) { Write-Median "crowd $($c.Name)" $results[$c.Name] }
}
