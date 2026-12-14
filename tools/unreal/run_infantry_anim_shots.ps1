# Infantry animation captures and frame time (#818): the soldiers' clips and deaths seen from the game camera at 40 m and
# 90 m, before and after a change, through the #461 launcher (off screen, low priority, 60 fps cap except for frame time).
# Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_infantry_anim_shots.ps1 -Out D:\Contention\work\818\after [-Set poses|close|feet|fight|frametime|crowd]
# -Set feet (look-dev level, #861): ankles close up on fixed match cameras, every clip, ADC and EDP (see the set below).
# -Set poses (look-dev level): the lineup's soldiers in each clip (Contention.LookDevPose), from the game camera
#   (Contention.CameraGame, the zoom bands' own pitch) at 40 m, then at 90 m. Clips: Walk Run CrouchWalk Kneel KneelFire
#   Prone Crawl Dive Dead; a name the build does not know leaves the clip before it playing (the "before" build has no
#   CrouchWalk or Dive). Dead is shot 0.6 s and 3.5 s after the order (falling, then lying).
# -Set close (look-dev level): a long lens from the front quarter on the lineup's first soldiers: crouch-walk, the drop
#   under way and down, turning, a ragdoll death falling and lying (front and back), then Contention.Ragdoll 0 and the
#   authored death clip lying, for comparison in the same run.
# -Set fight (battle, plain demo): the infantry clash at ~41-47 s from the game camera at 40 m and 90 m.
# -Set frametime (battle, plain demo, uncapped): the "Battle view done" fps line of a 60 s run with the camera on the
#   clash at 90 m, ragdoll deaths and death clips (Contention.Ragdoll 0) in turn, -Repeats times; prints the medians.
# -Set crowd (look-dev level, uncapped; needs the #818 build): Contention.LookDevCrowd stands -Crowd soldiers in a grid
#   playing a mix of clips, the camera at 90 m over them; the fps line of a run where they stay alive, then of a run
#   where every one dies at 20 s (ragdolls falling and settling), -Repeats times each.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("poses", "close", "feet", "fight", "frametime", "crowd")][string]$Set = "poses",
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
if ($Set -eq "close") {
    # Close look at the new clips and the ragdoll on the lineup's first soldiers (long lens from the front quarter, as
    # run_unit_shots.ps1 -Set poses): bent low, the drop under way and down, turning, a death falling and lying.
    $schedule = @("3=Contention.LookDev 0 0", "3.5=Contention.CameraPreset off", "4=Contention.SoldierTint 0",
        "4.5=Contention.CameraLook 4.5 0 -60", "5=Contention.CameraHeight 4", "5.5=Contention.CameraPitch -12", "6=fov 12",
        "9=Contention.LookDevPose CrouchWalk", "11.6=Shot showui",
        "12=Contention.LookDevPose Idle", "13.5=Contention.LookDevPose Dive", "13.9=Shot showui", "15.5=Shot showui",
        "16=Contention.LookDevPose TurnLeft", "18=Shot showui",
        "19=Contention.LookDevPose Idle", "20.5=Contention.LookDevPose Dead", "21.1=Shot showui", "25=Shot showui",
        "25.5=Contention.CameraLook 4.5 0 -150", "27=Shot showui",
        "27.5=Contention.CameraLook 4.5 0 -60", "28=Contention.Ragdoll 0", "28.5=Contention.LookDevPose Idle",
        "30=Contention.LookDevPose Dead", "34=Shot showui")
    $names = @("crouchwalk", "dive_falling", "dive_down", "turn_left", "dead_falling", "dead_lying", "dead_lying_back",
        "dead_clip_lying")
    $null = Invoke-ContentionCapture -Out $Out -Name "close" -Schedule $schedule -ShotNames $names -Seconds 36 `
        -LookDev -LogPattern "fps|look-dev|ragdoll|Error" -Engine $Engine
}
if ($Set -eq "feet") {
    # Ankles close up (#861), on fixed match cameras (Contention.CameraMatch: no zoom-band drift between runs), for each
    # clip: the first ADC soldier's feet from his left side at ankle height (lineup x 0; nobody stands west of him), his
    # whole figure from the front quarter, and the first EDP soldier's (lineup x 12) from the same quarter. Dead is a ragdoll
    # lying (Contention.Ragdoll 1, the default), DeadClip the authored death clip lying (Contention.Ragdoll 0).
    $views = @(
        @{ Name = "adc_feet"; Cam = "-4 0.6 0.35 -2 0 30" },
        @{ Name = "adc_front"; Cam = "-3 -3.2 0.9 -2 -46.8 42" },
        @{ Name = "edp_front"; Cam = "9 -3.2 0.9 -2 -46.8 42" }
    )
    $schedule = @("3=Contention.LookDev 0 0", "3.5=Contention.CameraPreset off", "4=Contention.SoldierTint 0")
    $names = @()
    $t = 6
    foreach ($clip in @("Idle", "Walk", "Run", "CrouchWalk", "Kneel", "Prone", "Crawl", "TurnLeft", "Dive", "Dead", "DeadClip")) {
        if ($clip -eq "DeadClip") { $schedule += @("$t=Contention.Ragdoll 0"); $t += 0.5 }
        if ($clip -like "Dead*") {
            # Stand him up, then let him fall and settle (a ragdoll sleeps within 6 s, the clip ends lying in ~3 s).
            $schedule += @("$t=Contention.LookDevPose Idle", "$($t + 1)=Contention.LookDevPose Dead")
            $t += 7
        }
        else {
            # Dive ends lying on the elbows (0.87 s); the loops run 2 s so the shots catch mid-cycle frames.
            $schedule += "$t=Contention.LookDevPose $clip"
            $t += 2
        }
        foreach ($v in $views) {
            $schedule += @("$t=Contention.CameraMatch $($v.Cam)", "$($t + 0.5)=Shot showui")
            $names += "$($clip)_$($v.Name)"
            $t += 0.8
        }
    }
    $null = Invoke-ContentionCapture -Out $Out -Name "feet" -Schedule $schedule -ShotNames $names -Seconds ([int]$t + 2) `
        -LookDev -LogPattern "look-dev|ragdoll|Error" -Engine $Engine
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
    # Ragdoll deaths and authored death clips (Contention.Ragdoll 0) in turn, so machine load hits both alike.
    $configs = @(
        @{ Name = "ragdoll"; Extra = @() },
        @{ Name = "clips"; Extra = @("1=Contention.Ragdoll 0") }
    )
    $results = @{}
    foreach ($i in 1..$Repeats) {
        foreach ($c in $configs) {
            $schedule = @("30=Contention.CameraLook 0 60 -90", "30.5=Contention.CameraGame 90") + $c.Extra
            $name = "frametime_$($c.Name)_$i"
            $null = Invoke-ContentionCapture -Out "$Out\$name" -Name $name -Schedule $schedule -Seconds 60 -MaxFps 0 `
                -GameArgs @("-ContentionMap=plain") -LogPattern "Battle view done|ragdoll|Error:" -Engine $Engine
            if (-not $results.ContainsKey($c.Name)) { $results[$c.Name] = @() }
            $results[$c.Name] += Get-Fps "$Out\$name\$name.log"
            Write-Output ("frametime {0} run {1}: {2:N1} fps" -f $c.Name, $i, $results[$c.Name][-1])
        }
    }
    foreach ($c in $configs) { Write-Median "frametime $($c.Name)" $results[$c.Name] }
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
