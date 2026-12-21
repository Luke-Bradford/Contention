# Smoke screens in the lit grey clip (#1220): three 81 mm mortar smoke screens on open ground south of the village on the slice map
# (greybox_01, scenario slice, AI and fog of war off), each mission's aim point watched by a rifle squad so its rounds land close.
# The new look (Contention.SmokeScreen 1) and the old round sprites (0) are swapped in session, so both are the same screen at the
# same tick. Off screen, below normal priority (ContentionCapture.ps1, #461). The sim is deterministic: the same commands give the
# same clouds run to run (camera moves, shots, Contention.SmokeScreen and Contention.SmokeReport are presentation only).
#
#   -Probe       no stills but two 150 m calibration views; Contention.SmokeReport every 5 s from 20 s: when each cloud lands, grows
#                and thins (read "Contention.SmokeReport" lines: cloud, cell, r, footprint, reach, cover, alpha, d), and when the
#                HE mission's blast dust is up; -ProbeS sets the run's length (default 145; #1249: 260 reaches the screens' fade)
#   (default)    the named shot list at -AtS (all three screens up): screen 1 at 40 m and all three at 150 m, new then old; the
#                debug overlay of the sim's smoke cells over the new look at 40 m, with a SmokeReport line for each cloud; with
#                -DustS, the blast dust at 40 m, new then old. With -LightPreset lowsun (and -Name), the same list under the low sun.
#   -FrameTime   uncapped, the slice camera (150 m) over the three screens: 6 s frame windows, new / old alternately, three each
#                (Contention.FrameWindow, wall clock), plus one before any smoke.
#   -Clip        (#1249) new and old are the clips, not the renderers: Codex's low rolling screen clip (Contention.SmokeScreenClip 1)
#                and #1220's grey clip (0), both with Contention.SmokeScreen 1; for the stills and -FrameTime alike.
#   -Also        extra "<s>=<console command>" entries for the stills' run (no Shot: the names would not line up), e.g. a
#                Contention.SmokeScreenOverlap 6 and a SmokeReport between stills (#1249: Codex's overlap question).
#   -AtS         one time or several (the build, the drift, the fade): the stills' list once per time, each still's name ending in
#                its time ("new_screen1_40m_60s"); -FrameTime uses the first; -DustS must come after the last time's stills.
# Usage (PowerShell tool, from the repo root; on the shared machine, hold the editor lock for the run):
#   & tools/unreal/run_smoke_screen_shots.ps1 -Out D:\Contention\work\1220\probe -Probe
#   & tools/unreal/run_smoke_screen_shots.ps1 -Out D:\Contention\work\1220\shots -AtS 60
#   & tools/unreal/run_smoke_screen_shots.ps1 -Out D:\Contention\work\1220\lowsun -AtS 60 -LightPreset lowsun -Name screen_lowsun
#   & tools/unreal/run_smoke_screen_shots.ps1 -Out D:\Contention\work\1220\ft -FrameTime -AtS 60
#   & tools/unreal/run_smoke_screen_shots.ps1 -Out D:\Contention\work\1249\shots -Clip -AtS 24,60,185
#   & tools/unreal/run_smoke_screen_shots.ps1 -Out D:\Contention\work\1249\ft -Clip -FrameTime -AtS 60
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [switch]$Probe,
    [ValidateRange(30, 600)][double]$ProbeS = 145,
    [switch]$FrameTime,
    [switch]$Clip,
    [ValidateRange(3, 600)][double[]]$AtS = @(60),
    [double]$DustS = 0,
    [string[]]$Also = @(),
    [ValidateSet("", "overcast", "lowsun")][string]$LightPreset = "",
    [string]$Name = "screen",
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$inv = [cultureinfo]::InvariantCulture
function F([double]$v) { $v.ToString("0.0#", $inv) }

$scenario = Get-Content (Join-Path $PSScriptRoot "..\..\data\maps\greybox_01\scenario_slice.json") -Raw | ConvertFrom-Json
$first = @($scenario.forces).Count   # the first spawned squad: after the scenario's own
# Three aim points 55 m apart on the open ground between the farm track and the field hedge (map.json: nothing but open ground and
# the track from x 380 to 495, y 360 to 438). Each 81 mm mission is three rounds of 17 m clouds. The camera looks at screen 2's.
$aims = @(@(395, 405), @(450, 405), @(505, 405))   # x 505 is the main road's west edge
$watch = @(@(395, 375), @(450, 375), @(505, 375))
$screen1 = "395 405"; $all = "450 405"
$schedule = @()
$t = 5.0
foreach ($w in $watch) { $schedule += "$(F $t)=Contention.Order spawn adc_rifle_squad 0 $($w[0]) $($w[1])"; $t += 0.3 }
# scu_mortar_team: a light mortar section (mortar_81, which has a smoke round: smoke.shells), 300 m south.
foreach ($a in $aims) { $schedule += "$(F $t)=Contention.Order spawn scu_mortar_team 0 $($a[0]) 100"; $t += 0.3 }
for ($i = 0; $i -lt 3; $i++) {
    $schedule += "$(F (12 + 0.3 * $i))=Contention.Order smokemission $($first + 3 + $i) $($aims[$i][0]) $($aims[$i][1])"
}
# A blast dust cloud (#939, drawn like a screen since #1220): the third section's HE mission on open ground 55 m south of the
# watchers, once its smoke rounds are out.
$dustAim = "430 320"
$schedule += "40=Contention.Order mission $($first + 5) $dustAim"
$gameArgs = @("-ContentionScenario=slice", "-ContentionNoFog", "-ContentionNoAI")
$logPattern = "SmokeReport|Contention.Order|Frame window|Combat effects|hash|fps|Error"
$light = @{}
if ($LightPreset) { $light = @{ LightPreset = $LightPreset } }
# What new (1) and old (0) switch: the renderer (#1220) or, with -Clip, the screens' clip (#1249).
$switch = if ($Clip) { "Contention.SmokeScreenClip" } else { "Contention.SmokeScreen" }
$tag = if ($Clip) { "clip" } else { "lit" }

if ($Probe) {
    for ($r = 20; $r -le $ProbeS - 5; $r += 5) { $schedule += "$r=Contention.SmokeReport" }
    $schedule += @("49=Contention.CameraGame 150", "49.2=Contention.CameraLook $all -90", "51=Shot showui",
        "99=Contention.CameraGame 150", "99.2=Contention.CameraLook $all -90", "101=Shot showui")
    $all2 = @($schedule | Sort-Object { [double](($_ -split '=', 2)[0]) })
    $null = Invoke-ContentionCapture -Out $Out -Name "$($Name)_probe" -Schedule $all2 -ShotNames @("probe_51s", "probe_101s") -Seconds $ProbeS `
        -GameArgs $gameArgs -LogPattern $logPattern -Engine $Engine @light
    return
}
if ($FrameTime) {
    $at0 = $AtS[0]
    $schedule += @("$(F ($at0 - 14))=Contention.CameraGame 150", "$(F ($at0 - 13.8))=Contention.CameraLook $all -90",
        "8=Contention.FrameWindow 3 before_smoke", "$(F ($at0 - 2))=Contention.SmokeReport")
    $t = $at0
    foreach ($round in 1..3) {
        foreach ($on in @(1, 0)) {
            $schedule += @("$(F ($t - 1))=$switch $on", "$(F $t)=Contention.FrameWindow 6 screens_$tag$($on)_$round")
            $t += 8
        }
    }
    $schedule += "$(F ($t - 1))=$switch 1"
    $all2 = @($schedule | Sort-Object { [double](($_ -split '=', 2)[0]) })
    $null = Invoke-ContentionCapture -Out $Out -Name "$($Name)_ft" -Schedule $all2 -Seconds ([math]::Ceiling($t + 3)) -MaxFps 0 `
        -GameArgs $gameArgs -LogPattern $logPattern -Engine $Engine @light
    return
}
# Each view: the camera height 2 s before, the look 1.8 s before, the switch 1 s before, the still on the second; 2.5 s apart, so
# each move comes after the previous still.
$names = @()
$at = $AtS[0]
function Add-View([string]$Look, [int]$Height, [int]$Lit, [string]$Label, [string[]]$Extra = @()) {
    $script:schedule += @("$(F ($script:at - 2))=Contention.CameraGame $Height", "$(F ($script:at - 1.8))=Contention.CameraLook $Look -90",
        "$(F ($script:at - 1))=$switch $Lit")
    foreach ($e in $Extra) { $script:schedule += "$(F ($script:at - 0.5))=$e" }
    $script:schedule += "$(F $script:at)=Shot showui"
    $script:names += $Label
    $script:at += 2.5
}
foreach ($phase in $AtS) {
    if ($phase -lt $at) { throw "-AtS $phase comes before the previous time's stills end ($at s)" }
    $at = $phase
    $s = "_$([int]$phase)s"
    Add-View $screen1 40 1 "new_screen1_40m$s"
    Add-View $screen1 40 0 "old_screen1_40m$s"
    Add-View $all 150 1 "new_all_150m$s"
    Add-View $all 150 0 "old_all_150m$s"
    Add-View $screen1 40 1 "overlay_screen1_40m$s" @("Contention.Debug Smoke 1", "Contention.SmokeReport")
    $schedule += "$(F ($at - 2))=Contention.Debug Smoke 0"
}
if ($DustS -gt 0) {
    if ($DustS -lt $at) { throw "-DustS must come after the screen views (from $at s)" }
    $at = $DustS
    Add-View $dustAim 40 1 "new_dust_40m" @("Contention.SmokeReport")
    Add-View $dustAim 40 0 "old_dust_40m"
}
# Each entry "<seconds>=<command>": no ';' (the schedule's delimiter, ContentionCapture.ps1) or '"', and no Shot.
foreach ($a in $Also) {
    if ($a -notmatch '^\d+(\.\d+)?=[^;"]+$') { throw "-Also '$a': want '<seconds>=<console command>' without ';' or a double quote" }
    if ($a -match '=\s*Shot\b') { throw "-Also takes no Shot (the stills' names would not line up)" }
}
$schedule += $Also
$all2 = @($schedule | Sort-Object { [double](($_ -split '=', 2)[0]) })
$null = Invoke-ContentionCapture -Out $Out -Name $Name -Schedule $all2 -ShotNames $names -Seconds ([math]::Ceiling($at + 2)) `
    -GameArgs $gameArgs -LogPattern $logPattern -Engine $Engine @light
