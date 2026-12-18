# Shots of the start-zone outlines fading after the opening (#1137, ContentionStartZones). Off screen, at low priority
# (ContentionCapture.ps1, #461). Usage (PowerShell tool, from the worktree, under the shared editor lock):
#   & tools/unreal/run_start_zone_shots.ps1 -Out D:\Contention\work\1137
# The slice on map 01, the RTS camera at 150 m over ADC's start zone (its north edge at y = 120 m crosses the frame), with the HUD.
# One run, four named views of the same place on the battle's clock (game seconds; the sim steps 20 a second from the start, the
# log's "start zones faded out at" line gives the battle second the outlines went):
#   before_0010  0:10, full strength (the opening)
#   full_0045    0:45, still full, after the first shaders are in
#   fade_0075    1:15, half way through the fade (vfx.json start_zones: full to 60 s, gone by 90 s)
#   after_0200   2:00, gone
# The run lasts past tick 2,400 for its hash line.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

$schedule = @("3=Contention.CameraLook 512 80 -90", "3.5=Contention.CameraPreset rts150",
    "10=Shot showui", "45=Shot showui", "75=Shot showui", "120=Shot showui")
$null = Invoke-ContentionCapture -Out $Out -Name "start_zones" -Schedule $schedule `
    -ShotNames @("before_0010", "full_0045", "fade_0075", "after_0200") -Seconds 125 `
    -GameArgs @("-ContentionScenario=slice") -LogPattern "start zones|M_ZoneLine|fps|hash|Error" -Engine $Engine
