# Look-dev shots of the unit models (#360). Model and pose checks run on the look-dev level (a flat pad, no battle:
# setup_lookdev_map.py); only the sets about the battle itself load one. Every run is off screen, at low priority and
# capped at 60 fps (ContentionCapture.ps1). Copies the screenshots to an output folder as <set>_<nn>_<view>.png with
# the game logs (<set>.log).
# Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_unit_shots.ps1 -Out D:\Contention\work\360\after [-Set lineup|poses|slice|fight|both] [-Extra "-arg"]
#   (-Extra: more game arguments, one array element each; a local developer tool)
# -Set lineup (the default; look-dev level): the Contention.LookDev lineup of every model.
#   1 soldiers ~20 m   2 the first faction's vehicles ~25 m   3 the second faction's vehicles
# -Set poses (look-dev level; #378): the lineup's soldiers in each combat clip (Contention.LookDevPose), seen ~20 m wide
#   (a long lens: the RTS camera keeps its height, fov 12), side tint off; two shots per clip, 0.7 s apart: Idle Kneel
#   KneelFire Prone ProneFire Crawl Walk Run Hit Dead from the front quarter, then Prone ProneFire Crawl Dead (killed
#   lying) Kneel side on.
# -Set slice (battle): the M5 slice on map 01 in its first 35 s, both sides still at their start zones, fog off.
#   1 ADC engineers beside the vehicles at 40 m (height 28, pitch -45)   2 the same at 100 m (reference framing)   3 150 m (RTS)
#   4 EDP rifle squad beside the vehicles at 40 m   5 the same at 150 m
# -Set fight (battle): the plain demo's infantry clash at ~41-47 s (reference framing twice, then ~30 m).
# -Set both: slice, then fight.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("lineup", "poses", "slice", "fight", "both")][string]$Set = "lineup",
    [string[]]$Extra = @(),
    [string]$At = "",      # replaces the set's schedule (one set only; -ContentionAt form, ';' between entries)
    [int]$Seconds = 0,     # with -At: game seconds to run
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$slice = @("-ContentionScenario=slice", "-ContentionNoFog")
# The look-dev level needs no shader warm-up to speak of: the lineup is built at 3 s and first shot at 12 s.
$lineupAt = @("3=Contention.LookDev 0 0", "3.5=Contention.CameraPreset off")

function Invoke-Set([string]$Name, [string[]]$Schedule, [string[]]$Names, [int]$RunSeconds, [string[]]$RunArgs, [bool]$OnPad) {
    $null = Invoke-ContentionCapture -Out $Out -Name $Name -Schedule $Schedule -ShotNames $Names -Seconds $RunSeconds `
        -LookDev:$OnPad -GameArgs ($RunArgs + $Extra) -LogPattern "fps|hash|drawn with|look-dev|Error" -Engine $Engine
}

if ($At -ne "") {
    if ($Set -eq "both") { throw "-At replaces one set's schedule: give -Set lineup, poses, slice or fight, not both" }
    $onPad = $Set -in @("lineup", "poses")
    $runArgs = if ($onPad) { @() } elseif ($Set -eq "fight") { @("-ContentionMap=plain") } else { $slice }
    Invoke-Set "custom" ($At -split ";") @() ($(if ($Seconds -gt 0) { $Seconds } else { 60 })) $runArgs $onPad
    exit 0
}
if ($Set -eq "lineup") {
    $schedule = $lineupAt + @(
        "4=Contention.CameraLook 5 0 -90", "4.5=Contention.CameraHeight 10", "5=Contention.CameraPitch -30", "12=Shot showui",
        "13=Contention.CameraLook 18 10 -90", "13.5=Contention.CameraHeight 14", "18=Shot showui",
        "19=Contention.CameraLook 18 24 -90", "24=Shot showui")
    Invoke-Set "lineup" $schedule @("soldiers", "vehicles_first_faction", "vehicles_second_faction") 26 @() $true
}
if ($Set -eq "poses") {
    $schedule = $lineupAt + @("4=Contention.SoldierTint 0", "4.5=Contention.CameraLook 4.5 0 -60",
        "5=Contention.CameraHeight 4", "5.5=Contention.CameraPitch -12", "6=fov 12")
    $names = @()
    $t = 12
    $views = @(
        @("-60", "front", @("Idle", "Kneel", "KneelFire", "Prone", "ProneFire", "Crawl", "Walk", "Run", "Hit", "Dead")),
        @("-25", "side", @("Prone", "ProneFire", "Crawl", "Dead", "Kneel"))
    )
    foreach ($v in $views) {
        $schedule += "$($t - 0.5)=Contention.CameraLook 4.5 0 $($v[0])"
        foreach ($p in $v[2]) {
            $schedule += @("$t=Contention.LookDevPose $p", "$($t + 2.6)=Shot showui", "$($t + 3.3)=Shot showui")
            $names += @("$($v[1])_$($p)_a", "$($v[1])_$($p)_b")
            $t += 4
        }
    }
    Invoke-Set "poses" $schedule $names ($t + 2) @() $true
}
if ($Set -in @("slice", "both")) {
    # Early in the battle, before the squads march off (#659: the old schedule looked at 44-98 s, when the men had left
    # the start zone and the frames showed empty fields). ADC's engineers and the LTV/IFV/APC/MBT stand at about
    # (232-332, 60-100) at the start; EDP's rifle squad and four vehicles at (640-710, 920-964).
    $schedule = @(
        "8=Contention.CameraLook 300 80 -90", "8.5=Contention.CameraHeight 28", "9=Contention.CameraPitch -45", "12=Shot showui",
        "12.5=Contention.CameraPitch off", "13=Contention.CameraPreset ref100", "16=Shot showui",
        "16.5=Contention.CameraPreset rts150", "19=Shot showui",
        "19.5=Contention.CameraLook 690 945 90", "20=Contention.CameraPreset off", "20.5=Contention.CameraHeight 28",
        "21=Contention.CameraPitch -45", "24=Shot showui",
        "24.5=Contention.CameraPitch off", "25=Contention.CameraPreset rts150", "28=Shot showui")
    $names = @("adc_40m", "adc_ref100", "adc_rts150", "edp_40m", "edp_rts150")
    Invoke-Set "slice" $schedule $names 34 $slice $false
}
if ($Set -in @("fight", "both")) {
    $schedule = @(
        "34=Contention.CameraLook 0 60 -90", "34.5=Contention.CameraPreset ref100", "41=Shot showui", "42.5=Shot showui",
        "43=Contention.CameraPreset off", "43.5=Contention.CameraHeight 30", "44=Contention.CameraPitch -35",
        "47=Shot showui")
    Invoke-Set "fight" $schedule @("clash_ref100_a", "clash_ref100_b", "clash_30m") 50 @("-ContentionMap=plain") $false
}
