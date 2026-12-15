# Vehicle damage check (#151): a staged tank fight on map 01, and the views that show what the sim's vehicle damage
# events look like in the game. Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_vehicle_damage_shots.ps1 -Out D:\Contention\work\151\after
# The run is off screen, at low priority and capped at 60 fps (ContentionCapture.ps1), on the battle map (the change is
# about the battle), with a fixed 1/60 s time step so the staged fight plays the same way each run.
#
# Act one: at 50 s (the map's shaders are ready by 45 s) four ADC tanks spawn in a line in the open field south-west
# of the village (x 378..462, y 140) and four EDP tanks 50 m north of them (y 190). A hedge runs at about y 220: the
# first staging (EDP at y 290) was across it, nothing saw anything and no round was fired (#957). They open fire at once.
# Act two: at 84 s three ADC carriers spawn west of the tanks (x 240..296) with two EDP heavy tanks opposite.
# Nothing here decides an outcome: which vehicle is shaken, immobilised, knocked out or brews up, and how many of a
# crew get out, is the sim's roll, read from the log lines this run prints ("Vehicle damage: ...", "Crew bail-out:
# ..."). With main at the #957 fix that was (sim ticks are 20 Hz): EDP tanks knocked out at 50.5 and 58 s; ADC tanks
# shaken at 50.6 and 50.7 s, one firepower hit at 59.25 s and one brewed up at 59.35 s; the carriers knocked out at
# 84.5, 84.6 and 101.7 s, the third one's crew of one out as squad 32. In all: 90 bounces, 10 penetrations, 5 knocked
# out, 1 brewed up, 3 shaken, 1 firepower. A change to combat data or the sim moves these: read the log, then move the
# shot times and $crewSquad.
#
# Views (Shot showui: with the HUD):
#   burst "vd_impacts"  30 frames from 50.45 s over the EDP line: the first volley's bounces and penetrations
#   1 marks_card  60.5 s  the ADC line, the fourth spawned tank selected: its marks at the icon, the card's state
#                         line, the feed lines top left
#   2 marks_all_test 61.1 s  the same view with `Contention.HudVehicleMarksTest 1`: all three signs drawn on every
#                         ADC vehicle whatever the sim says (the gun-out sign needs a firepower outcome, which this
#                         fight does not roll), and the card line with all three. A look check, not sim state.
#   3 bail_out    66.3 s  both lines: wrecks, an ADC tank burning since 59.35 s
#   4 burning     80 s    the same view: fires and smoke columns standing
#   5 crew        103.5 s the carriers: the third knocked out two seconds ago, its crew squad selected beside it
#   6 burnt_out   130 s   both lines again after the fire's 60 s: wrecks only
# The stills are copied to -Out as vd_<nn>_<view>.png, the burst frames to -Out\impacts, the game log to -Out\vd.log.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [string[]]$Extra = @(),
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$repo = (Resolve-Path "$PSScriptRoot\..\..").Path
$tanks = 4
$carriers = 3
$heavies = 2
$carrierWest = 240     # the westernmost carrier's x
$actTwo = 84           # seconds: when act two's vehicles spawn
$crewSquad = 32        # the crew squad of the third carrier, from this run's "Crew bail-out: ... squad 32" log line
$spacing = 28          # metres between tanks in a line
$west = 378            # the westernmost tank x
$ownY = 140
$enemyY = 190   # south of the hedge at y 220: a line of sight across (#957)
$firstSpawned = 14     # the demo scenario's own squads are 0..13: the spawned ADC tanks are squads 14..18
$mid = ($ownY + $enemyY) / 2   # both lines in view
$centre = $west + ($tanks - 1) * $spacing / 2
$at = @()
for ($i = 0; $i -lt $tanks; $i++) {
    $x = $west + $i * $spacing
    # ADC first, then EDP, a tenth of a second apart: each spawn is one command, and squad indices follow the order.
    $at += "$(50 + $i * 0.1)=Contention.Order spawn adc_mbt 0 $x $ownY"
    $at += "$(50.5 + $i * 0.1)=Contention.Order spawn edp_mbt 1 $x $enemyY"
}
# Act two, once the tank fight is over and shot: thin-skinned ADC carriers west of the tanks, and EDP heavy tanks
# opposite them, so that an ADC vehicle dies and its crew bails out where the camera is.
for ($i = 0; $i -lt $carriers; $i++) {
    $at += "$($actTwo + $i * 0.1)=Contention.Order spawn adc_apc 0 $($carrierWest + $i * $spacing) $ownY"
}
for ($i = 0; $i -lt $heavies; $i++) {
    $x = $carrierWest + 10 + $i * $spacing
    $at += "$($actTwo + 0.5 + $i * 0.1)=Contention.Order spawn edp_heavy_mbt 1 $x $enemyY"
}
$burst = "vd_impacts"
$at += @(
    "46=Contention.CameraLook $centre $mid -90", "46.5=Contention.CameraHeight 110",
    "50.45=Contention.CaptureBurst 30 $burst",
    "52=Contention.CameraLook $centre $($ownY + 25) -90", "52.5=Contention.CameraHeight 140",
    "56=Contention.Select $($firstSpawned + 3)", "60.5=Shot showui",
    "60.6=Contention.HudVehicleMarksTest 1", "61.1=Shot showui", "61.2=Contention.HudVehicleMarksTest 0",
    "61.3=Contention.Select", "61.3=Contention.CameraLook $centre $mid -90", "61.6=Contention.CameraHeight 110",
    "66.3=Shot showui", "80=Shot showui",
    "81=Contention.CameraLook $($carrierWest + 1.5 * $spacing) $($ownY + 8) -90", "81.5=Contention.CameraHeight 50",
    "102=Contention.Select $crewSquad", "103.5=Shot showui", "104=Contention.Select",
    "120=Contention.CameraLook $centre $mid -90", "120.5=Contention.CameraHeight 110", "130=Shot showui")
$views = @("marks_card", "marks_all_test", "bail_out", "burning", "crew", "burnt_out")
$run = Invoke-ContentionCapture -Out $Out -Name "vd" -Schedule $at -ShotNames $views -Seconds 132 `
    -GameArgs (@("-UseFixedTimeStep", "-FPS=60") + $Extra) `
    -LogPattern "Battle view done|Combat effects|Vehicle damage|Crew bail-out|LogMaterial|Error:" -Engine $Engine
$frames = Join-Path $repo "Saved\Capture\$burst"
$dest = Join-Path $Out "impacts"
New-Item -ItemType Directory -Force $dest | Out-Null
$copied = 0
if (Test-Path $frames) {
    Get-ChildItem $frames -Filter *.png | Where-Object { $_.LastWriteTime -gt $run.Start } | ForEach-Object {
        Copy-Item $_.FullName (Join-Path $dest $_.Name)
        $copied++
    }
}
if ($copied -eq 0) {
    throw "no burst frames in $frames from this run: was Contention.CaptureBurst refused? See $($run.Log)"
}
Write-Output "stills: $($run.Stills.Count) ($($views -join ', ')); $copied burst frames -> $dest"
