# Authored building models per damage state (#760): one building on the test map `proof_court` (data/maps/proof_court, building id
# court12, 21 x 12 m) drawn from SM_court12 (state 0) and SM_court12_s2 (state 2), imported with tools/unreal/import_handoff.py.
# Look-dev drawing: Contention.BuildingState forces the state, the sim is not touched.
# Usage (PowerShell tool, from the repo root; the editor lock held, see CLAUDE.md "Machines"):
#   & tools/unreal/run_building_state_proof.ps1 -Out D:\Contention\work\760\proof -Repeats 3
# Two parts, same camera and settings for both states:
#   shots   one run, per state and per game-camera height 40, 90 and 150 m: a still, then `ProfileGPU` (GPU ms and draws per pass in
#           the log) once the picture has settled; `Obj List Class=StaticMesh` at the end (resource sizes of the two models).
#   frames  -Repeats uncapped runs per state at the 90 m camera; the fps line of "Battle view done" covers the whole run, so the two
#           states differ only in what the building is drawn as. Prints one line per run and the median of each.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateRange(1, 10)][int]$Repeats = 3,
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$game = @("-ContentionMap=proof_court")
$look = "Contention.CameraLook 256 256 -90"
$states = @(2, 0)                 # structural first, then back to intact: the swap and its restore
$heights = @(40, 90, 150)
$at = @(); $names = @(); $t = 46.0
foreach ($s in $states) {
    $at += "$t=Contention.BuildingState 0 $s"; $t += 6
    foreach ($h in $heights) {
        $at += @("$t=Contention.CameraGame $h", "$($t + 0.3)=$look"); $t += 3
        $at += "$t=Shot"; $names += "s${s}_${h}m"; $t += 1.5
        $at += "$t=ProfileGPU"; $t += 4
    }
}
$at += "$t=Obj List Class=StaticMesh"; $t += 2
$null = Invoke-ContentionCapture -Out "$Out\shots" -Name "state_proof" -Schedule $at -ShotNames $names -Seconds ([int]($t + 2)) `
    -GameArgs ($game + @("-UseFixedTimeStep", "-FPS=60")) -LogPattern "Map view: building|ProfileGPU|Total GPU|draws|SM_court12|Error:|Warning:.*court12|fps" -Engine $Engine
$results = @{}
foreach ($i in 1..$Repeats) {
    foreach ($s in $states) {
        $name = "s${s}_$i"
        $run = Invoke-ContentionCapture -Out "$Out\frames\$name" -Name $name -Schedule @("46=Contention.BuildingState 0 $s", "46.2=Contention.CameraGame 90", "46.5=$look") `
            -Seconds 80 -MaxFps 0 -GameArgs $game -LogPattern "Battle view done|Error:" -Engine $Engine
        $line = (Get-Content "$Out\frames\$name\$name.log" | Select-String "Battle view done").Line
        if ($line -notmatch "= ([0-9.]+) fps") { throw "no fps line in the state $s run $i" }
        if (-not $results.ContainsKey($s)) { $results[$s] = @() }
        $results[$s] += [double]$Matches[1]
        Write-Output ("state {0} run {1}: {2:N1} fps, peak {3:N0} MB" -f $s, $i, $Matches[1], $run.PeakMemoryMB)
    }
}
foreach ($s in $states) {
    $sorted = $results[$s] | Sort-Object
    Write-Output ("state {0}: median {1:N1} fps of {2} (min {3:N1}, max {4:N1})" -f $s, $sorted[[int][math]::Floor($sorted.Count / 2)], $sorted.Count, $sorted[0], $sorted[-1])
}
