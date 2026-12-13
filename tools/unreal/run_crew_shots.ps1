# Shots for #812: soldiers holding their weapons, and the mortar crew at its deployed tube (battle, M5 slice on map 01).
# Every run is off screen, at low priority and capped at 60 fps (ContentionCapture.ps1). Copies the screenshots to an
# output folder as <set>_<nn>_<view>.png with the game log (<set>.log).
# Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_crew_shots.ps1 -Out D:\Contention\work\812\after
# ADC's guided mortar section (squad 8) starts at (300, 20); at 5 s it is selected and ordered to (340, 40), at 9 s it is
# given a fire mission at (300, 420), which halts it (min range 200 m, set-up 15 s, 4 rounds a minute), so it launches at
# about 24 s and 39 s. ADC's first rifle squad stands at (200, 60).
#   1 mortar_moving_40m  the crew carrying the tube after a move order (8 s; the fire mission at 9 s halts it)
#   2 mortar_setup_40m   halted, tube down on its baseplate, crew kneeling (22 s)
#   3-4 mortar_fire_40m_a/b  two frames 1.5 s apart from 24.6 s, about the first launches (recoil, crew ducking)
#   5 mortar_15m         the deployed tube and its crew close up
#   6 mortar_fire_90m    the same at 90 m
#   7 rifles_40m         ADC's first rifle squad at 40 m
#   8 rifles_15m         the same close (rifles in hand)
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$schedule = @(
    "3=Contention.CameraLook 300 20 -90", "3.5=Contention.CameraHeight 28", "4=Contention.CameraPitch -45",
    "5=Contention.Select 8", "5.5=Contention.Move 340 40", "8=Shot showui",
    "9=Contention.FireMission 300 420", "22=Shot showui",
    "24.6=Shot showui", "26.1=Shot showui",
    "26.5=Contention.CameraHeight 11", "29=Shot showui",
    "29.5=Contention.CameraHeight 64", "30.6=Shot showui",
    "31=Contention.CameraLook 200 60 -90", "31.5=Contention.CameraHeight 28", "34=Shot showui",
    "34.5=Contention.CameraHeight 11", "37=Shot showui")
$names = @("mortar_moving_40m", "mortar_setup_40m", "mortar_fire_40m_a", "mortar_fire_40m_b", "mortar_15m", "mortar_fire_90m", "rifles_40m", "rifles_15m")
$null = Invoke-ContentionCapture -Out $Out -Name "crew" -Schedule $schedule -ShotNames $names -Seconds 40 `
    -GameArgs @("-ContentionScenario=slice", "-ContentionNoFog") -LogPattern "fps|hash|drawn with|mortar|Error" -Engine $Engine
