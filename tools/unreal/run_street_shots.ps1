# The look-dev street's shots (#462), and the reference-compare loop's inputs: each run takes the same three views of
# /Game/Maps/Street (setup_street_map.py) and measures the grade of the first against the concept frame.
# Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_street_shots.ps1 -Out D:\build\462\shell [-Ref D:\Tools\refs\2026-12-07_codex_street_rts.png]
# The run is off screen, at low priority and capped at 60 fps (ContentionCapture.ps1). Views (scene only, no HUD):
#   1 concept   the concept frame's own camera, as near as the RTS camera gets: 26 m up, looking north up the street at
#               -11 degrees from far enough back that the nine-storey block stands whole with sky above it, as in the
#               concept; the sky in the top fifth. The grade is measured on this one (same zones as the concept).
#   2 rts150    the RTS preset (150 m, -48 degrees): visual-target shot 1's camera
#   3 close5    5 m up behind where the lead fireteam will be: visual-target shot 2's camera
# Then tools/unreal/grade_compare.py prints the per-zone table for view 1 against -Ref and writes, for each view,
# <view>_vs_concept.png (concept left, game right) for the visible-gap review; grade.json keeps the numbers.
# Exit code: 0 when view 1's grade is within tolerance in every zone, 1 when the table marks a metric OFF.
# The concept image is not in git (D:\Tools\refs, generated on the PO's account): without it the shots are still taken.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [string]$Ref = "D:\Tools\refs\2026-12-07_codex_street_rts.png",
    [string[]]$Extra = @(),
    [string]$Engine = "D:\UE\5.8",
    # The street's exposure, in stops, as the console's r.ExposureOffset: part of the level's look, kept here until the
    # level can carry a fixed exposure itself (#507). It is the one exposure control that answers in proportion on this
    # level (0 -> mid luma 0.39, -0.3 -> 0.35, -0.75 -> 0.30 in one run); the volume's bias and limits do not.
    [ValidateRange(-4.0, 4.0)][double]$ExposureOffset = -0.5
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$schedule = @(
    "2=showhud",  # the HUD's top bar would sit in the sky zone of the measurement
    ("2.5=r.ExposureOffset " + $ExposureOffset.ToString([cultureinfo]::InvariantCulture)),
    "3=Contention.CameraPreset off", "3.5=Contention.CameraLook 0 90 -90", "4=Contention.CameraHeight 26",
    "4.5=Contention.CameraPitch -11", "14=Shot",
    "15=Contention.CameraLook 0 70 -90", "15.5=Contention.CameraPreset rts150", "21=Shot",
    "22=Contention.CameraPreset off", "22.5=Contention.CameraLook 0 40 -90", "23=Contention.CameraHeight 5",
    "23.5=Contention.CameraPitch -10", "29=Shot")
$views = @("concept", "rts150", "close5")
$run = Invoke-ContentionCapture -Out $Out -Name "street" -Schedule $schedule -ShotNames $views -Seconds 31 -Level "Street" `
    -GameArgs $Extra -LogPattern "fps|LogMaterial|Error:" -Engine $Engine
if (-not (Test-Path $Ref)) {
    Write-Warning "no concept frame at ${Ref}: shots taken, grade not measured"
    return
}
$tool = Join-Path $PSScriptRoot "grade_compare.py"
for ($i = 1; $i -lt $views.Count; $i++) {
    python $tool --ref $Ref --shot $run.Stills[$i] --side (Join-Path $Out "$($views[$i])_vs_concept.png") | Out-Null
    # 0 = within tolerance, 1 = some metric off (expected for these two views: only the sheet is wanted), else a failure.
    if ($LASTEXITCODE -gt 1) { throw "grade_compare.py failed on $($run.Stills[$i]) (exit $LASTEXITCODE): is numpy and Pillow installed?" }
}
python $tool --ref $Ref --shot $run.Stills[0] --side (Join-Path $Out "concept_vs_concept.png") --json (Join-Path $Out "grade.json")
if ($LASTEXITCODE -gt 1) { throw "grade_compare.py failed on $($run.Stills[0]) (exit $LASTEXITCODE)" }
exit $LASTEXITCODE  # 0: the concept view's grade is within tolerance everywhere; 1: the table shows where it is not
