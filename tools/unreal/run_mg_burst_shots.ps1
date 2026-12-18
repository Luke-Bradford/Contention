# Codex's crew MG burst bound to the deployed MG (#1075, Part of #904): flash on the gun's muzzle, tracer streaks from the burst
# atlas, one sound edit per report voice (tools/unreal/setup_mg_burst.py imports the pack). Through the #461 launcher (off
# screen, below normal priority). The battle map: the MG team, its set-up and its fire are the sim's.
#
# Usage (PowerShell, under the editor lock, CLAUDE.md "Machines"):
#   & tools/unreal/run_mg_burst_shots.ps1 -Out D:\Contention\work\1075\a -Set probe
#   & tools/unreal/run_mg_burst_shots.ps1 -Out D:\Contention\work\1075\b -Set shots -FireAt 44.62,46.05
#   & tools/unreal/run_mg_burst_shots.ps1 -Out D:\Contention\work\1075\c -Set fight
#
# Staging (scenario hold_wall, greybox_01, -ContentionNoAI, local player ADC), as run_crew_kit_shots.ps1: the scenario's forces
# are squads 0-6. -Set probe / shots: one ADC MG team (squad 7, gpmg_762) spawned at (915, 540) in the open north-east field,
# walked north at the careful pace and stopped at 24 s (the halt starts its 3 s set-up: the gunner lies behind the gun on its
# bipod), an unarmed EDP truck lands about 120 m ahead at 42 s for it to fire at.
# -Set probe: no stills; the log lists every MG Shot drawn with the burst ("MG burst: soldier N fires at tick T, game time S")
#   so -Set shots can be timed on real shots (the same schedule gives the same ticks).
# -Set shots: -FireAt S1,S2,S3 (logged shot times, ascending and at least 1.2 s apart): at S1 the 40 m game camera takes
#   still of the first round (S1 + 0.02: 20 ms into its 60 ms clip; no second still 0.14 s later: a Shot holds its frame
#   for about 0.4 s of real time, so the next one runs a frame late, between rounds), at S2 the 150 m camera the first
#   round, at S3 a 12 degree close view from the 40 m camera (contact with the muzzle) the first round.
#   -Lag L (default 0.02, 0..0.2 s): each still is taken L after its shot instead, e.g. -Lag 0.05 for the tracers in flight
#   (#1098: an MG tracer is a 15 m streak moving down range, about 42 m out after 0.05 s, inside the 150 m view). At most
#   0.2 s, so each still comes before the next view's camera move (1 s before its shot, shots at least 1.2 s apart).
# -Burst on (default) / off: Contention.FxMgBurst for the whole run (off: the #950 flipbook flash, the old streaks and
#   MS_shot_mg: before shots, and the audio summary's voice counts without the pack). -Burst ab (fight only): the windows
#   alternate.
# -Set fight: a busy fight for frame time. Player 0: the MG team and two rifle squads (lmg_556) and a second MG team; player 1:
#   three EDP rifle squads (gpmg_762) and an EDP MG team, 250 m north, all in the open; each steps 10 m and is halted at 15 s so
#   the teams set up.
#   From 30 s, at the 40 m and then the 150 m game camera over the ADC line, Contention.FrameWindow windows of 5 s alternate
#   Contention.FxMgBurst 1 / 0 (in-session A/B, uncapped): the log's "Frame window" lines; the battle summary counts MG burst
#   rounds and tracers and the audio summary dropped voices.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("probe", "shots", "fight")][string]$Set = "shots",
    [double[]]$FireAt = @(),
    [double]$Lag = 0.02,
    [ValidateSet("on", "off", "ab")][string]$Burst = "on",
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$inv = [cultureinfo]::InvariantCulture
function F([double]$x) { $x.ToString("0.###", $inv) }

if ($Burst -eq "ab" -and $Set -ne "fight") { throw "-Burst ab is for -Set fight" }
$cvar = if ($Burst -eq "off") { 0 } else { 1 }
$Track = 7
$team = @(
    "1=Contention.FxMgBurst $cvar",
    "4=Contention.Order spawn adc_mg_team 0 915 540",
    "5=Contention.Select $Track",
    "5.2=Contention.CameraGame 40",
    "5.4=Contention.CameraTrack $Track",
    "5.6=Contention.CursorAt 1700 150",
    "6=Contention.Move 915 640 careful",
    "24=Contention.Stop",
    "24.2=Contention.Select"   # nothing selected from here on: no rings or selection marks over the men
)
$verbose = "-ExecCmds=`"log LogContention Verbose`""
if ($Set -eq "probe") {
    $schedule = $team + @("42=Contention.Order spawn edp_logistics 1 915 720")
    $null = Invoke-ContentionCapture -Out $Out -Name probe -Schedule $schedule -Seconds 56 `
        -GameArgs @("-ContentionMap=greybox_01", "-ContentionScenario=hold_wall", "-ContentionNoAI", $verbose) `
        -LogPattern "MG burst|Crew|Combat effects|Combat audio|Error:|fps|hash" -Engine $Engine
    return
}
if ($Set -eq "shots") {
    if ($FireAt.Count -ne 3) { throw "-Set shots needs -FireAt S1,S2,S3: three logged MG shot times (40 m, 150 m, close)" }
    if ($FireAt[0] -lt 42 -or $FireAt[1] - $FireAt[0] -lt 1.2 -or $FireAt[2] - $FireAt[1] -lt 1.2) {
        throw "-FireAt: ascending, from 42 s (the truck lands), at least 1.2 s apart (each view is aimed 1 s before its still)"
    }
    if (-not ($Lag -ge 0 -and $Lag -le 0.2)) { throw "-Lag: 0 to 0.2 s (each still before the next view's camera move)" }
    $s1, $s2, $s3 = $FireAt
    $schedule = $team + @("42=Contention.Order spawn edp_logistics 1 915 720",
        "$(F ($s1 + $Lag))=Shot showui",
        "$(F ($s2 - 1.0))=Contention.CameraGame 150", "$(F ($s2 - 0.95))=Contention.CameraTrack $Track", "$(F ($s2 + $Lag))=Shot showui",
        "$(F ($s3 - 1.0))=Contention.CameraGame 40", "$(F ($s3 - 0.95))=Contention.CameraTrack $Track",
        "$(F ($s3 - 0.9))=Contention.CameraFov 12", "$(F ($s3 + $Lag))=Shot showui")
    $names = @("fire_40", "fire_150", "fire_close")
    $schedule = @($schedule | Sort-Object { [double]($_ -split '=', 2)[0] })
    $null = Invoke-ContentionCapture -Out $Out -Name "mg_$Burst" -Schedule $schedule -ShotNames $names -Seconds ([int][math]::Ceiling($s3 + 2)) `
        -GameArgs @("-ContentionMap=greybox_01", "-ContentionScenario=hold_wall", "-ContentionNoAI", $verbose) `
        -LogPattern "MG burst|Crew|Combat effects|Combat audio|Error:|fps|hash" -Engine $Engine
    return
}

# -Set fight
$schedule = @(
    "1=Contention.FxMgBurst $cvar",
    "4=Contention.Order spawn adc_mg_team 0 915 540",     # squad 7
    "4.1=Contention.Order spawn adc_rifle_squad 0 885 540",  # 8
    "4.2=Contention.Order spawn adc_rifle_squad 0 945 540",  # 9
    "4.3=Contention.Order spawn adc_mg_team 0 975 540",      # 10
    "4.4=Contention.Order spawn edp_rifle_squad 1 885 790",  # 11
    "4.5=Contention.Order spawn edp_rifle_squad 1 915 790",  # 12
    "4.6=Contention.Order spawn edp_rifle_squad 1 945 790",  # 13
    "4.7=Contention.Order spawn edp_mg_team 1 975 790",      # 14
    "5.4=Contention.CameraGame 40",
    "5.6=Contention.CameraTrack $Track",
    "5.8=Contention.CursorAt 1700 150"
)
# Each squad steps 10 m toward the other line and is halted at 15 s (a halt after a move starts a team's set-up, #1030).
$x = @{ 7 = 915; 8 = 885; 9 = 945; 10 = 975; 11 = 885; 12 = 915; 13 = 945; 14 = 975 }
$t = 6.0
foreach ($q in 7..14) {
    $y = if ($q -le 10) { 550 } else { 780 }
    $schedule += @("$(F $t)=Contention.Select $q", "$(F ($t + 0.1))=Contention.Move $($x[$q]) $y")
    $t += 0.2
}
$schedule += @("15=Contention.Select 7 8 9 10 11 12 13 14", "15.1=Contention.Stop", "15.2=Contention.Select")
$names = @()
$t = 30.0
foreach ($h in @(40, 150)) {
    $schedule += @("$(F ($t - 1.0))=Contention.CameraGame $h", "$(F ($t - 0.95))=Contention.CameraTrack $Track")
    foreach ($round in 1..2) {
        foreach ($ab in @(1, 0)) {
            $on = if ($Burst -eq "ab") { $ab } else { $cvar }
            $schedule += @("$(F $t)=Contention.FxMgBurst $on", "$(F ($t + 0.5))=Contention.FrameWindow 5 h$($h)_burst$($on)_r$round")
            $t += 6.0
        }
    }
    $schedule += "$(F ($t - 0.3))=Shot showui"   # the last window's frame (burst off): where the fight stands
    $names += "fight_$h"
    $t += 2.0
}
$null = Invoke-ContentionCapture -Out $Out -Name "fight_$Burst" -Schedule $schedule -ShotNames $names -Seconds ([int][math]::Ceiling($t + 1)) -MaxFps 0 `
    -GameArgs @("-ContentionMap=greybox_01", "-ContentionScenario=hold_wall", "-ContentionNoAI") `
    -LogPattern "Frame window|Combat effects|Combat audio|Error:|fps|hash" -Engine $Engine
