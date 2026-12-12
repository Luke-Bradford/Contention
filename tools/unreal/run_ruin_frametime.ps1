# Frame rate at the RTS 150 m camera over the village with its buildings ruined (#633): the ruin kit against the procedural
# ruin (Contention.RuinKit 0) and against undamaged buildings, in turn, -Repeats times each, uncapped.
# Usage (PowerShell tool, from the repo root; about 100 s per run):
#   & tools/unreal/run_ruin_frametime.ps1 -Out D:\Contention\work\633\frametime -Repeats 3
# Every run is the same length: the camera is placed at 46 s, the buildings of the village are put in states 2 to 4 at 50 s
# (Contention.BuildingState: look-dev, the sim is not touched), and the fps line of "Battle view done" covers the whole run, so
# the three configurations differ only in what the buildings are drawn as. Prints one line per run and the median of each.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateRange(1, 10)][int]$Repeats = 3,
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
# village_house_1 (3), village_house_2 (4), village_church (5), village_house_3 (6), village_house_4 (7), village_shop (8),
# village_house_5 (9), village_workshop (10) of data/maps/greybox_01/map.json, in states 4, 4, 3, 4, 3, 2, 4, 2.
$states = @{ 3 = 4; 4 = 4; 5 = 3; 6 = 4; 7 = 3; 8 = 2; 9 = 4; 10 = 2 }
$configs = @(
    @{ Name = "kit"; Cvar = "Contention.RuinKit 1"; Damage = $true },
    @{ Name = "procedural"; Cvar = "Contention.RuinKit 0"; Damage = $true },
    @{ Name = "intact"; Cvar = "Contention.RuinKit 1"; Damage = $false }
)
$results = @{}
foreach ($i in 1..$Repeats) {
    foreach ($c in $configs) {
        $at = @("46=Contention.CameraPreset rts150", "46.3=Contention.CameraLook 505 510 -90")
        if ($c.Damage) {
            foreach ($b in ($states.Keys | Sort-Object)) { $at += "50=Contention.BuildingState $b $($states[$b])" }
        }
        $run = Invoke-ContentionCapture -Out "$Out\$($c.Name)_$i" -Name "$($c.Name)_$i" -Schedule $at -Seconds 90 -MaxFps 0 `
            -GameArgs @("-ExecCmds=`"$($c.Cvar)`"") -LogPattern "Battle view done|Error:" -Engine $Engine
        $line = (Get-Content "$Out\$($c.Name)_$i\$($c.Name)_$i.log" | Select-String "Battle view done").Line
        if ($line -notmatch "= ([0-9.]+) fps") { throw "no fps line in the $($c.Name) run $i" }
        $fps = [double]$Matches[1]
        if (-not $results.ContainsKey($c.Name)) { $results[$c.Name] = @() }
        $results[$c.Name] += $fps
        Write-Output ("{0} run {1}: {2:N1} fps" -f $c.Name, $i, $fps)
    }
}
foreach ($c in $configs) {
    $sorted = $results[$c.Name] | Sort-Object
    Write-Output ("{0}: median {1:N1} fps of {2} (min {3:N1}, max {4:N1})" -f $c.Name, $sorted[[int][math]::Floor($sorted.Count / 2)], $sorted.Count, $sorted[0], $sorted[-1])
}
