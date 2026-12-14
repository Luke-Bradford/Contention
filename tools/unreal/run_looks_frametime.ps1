# Individual soldier looks (#862): frame time with and without them, and the same looks after the views are rebuilt.
# Through the #461 launcher (off screen, low priority). Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_looks_frametime.ps1 -Out D:\Contention\work\862\frametime [-Set frametime|reuse]
# -Set frametime (look-dev level, uncapped): Contention.LookDevCrowd stands -Crowd soldiers in a grid playing a mix of clips,
#   the game camera (Contention.CameraGame, the zoom bands' own pitch) over them at 40 m and at 90 m, with the side tint on
#   and off (Contention.SoldierTint), and the individual looks on and off (Contention.SoldierLooks, set before the crowd is
#   made). Each combination is a run of its own; the combinations run in turn, -Repeats times, so machine load hits all
#   alike. Prints the median of the "Battle view done" fps lines.
# -Set reuse: the look-dev crowd made twice in one run (every view destroyed and made again), then the plain demo battle
#   started twice in one run (Contention.Battle: the battle view replaced); prints the looks' fingerprint lines, which must
#   repeat, and the battles' sim hash lines (ticks 1200 and 2400).
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("frametime", "reuse")][string]$Set = "frametime",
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

if ($Set -eq "frametime") {
    # Contention.LookDevCrowd <x> <y> <count>: a grid 2 m apart; centre the camera on it.
    $side = [math]::Ceiling([math]::Sqrt($Crowd)) * 2
    $configs = @()
    foreach ($h in @(40, 90)) {
        foreach ($tint in @(1, 0)) {
            foreach ($looks in @(1, 0)) {
                $configs += @{ Name = "h$($h)_tint$($tint)_looks$($looks)"; Height = $h; Tint = $tint; Looks = $looks }
            }
        }
    }
    $results = @{}
    foreach ($i in 1..$Repeats) {
        foreach ($c in $configs) {
            $schedule = @("2=Contention.SoldierLooks $($c.Looks)", "2.5=Contention.SoldierTint $($c.Tint)",
                "3=Contention.LookDevCrowd 0 0 $Crowd", "3.5=Contention.CameraPreset off",
                "4=Contention.CameraLook $($side / 2) $($side / 2) -90", "4.5=Contention.CameraGame $($c.Height)")
            $name = "$($c.Name)_$i"
            $null = Invoke-ContentionCapture -Out "$Out\$name" -Name $name -Schedule $schedule -Seconds 40 -MaxFps 0 -LookDev `
                -LogPattern "Battle view done|look-dev|looks|Error:" -Engine $Engine
            if (-not $results.ContainsKey($c.Name)) { $results[$c.Name] = @() }
            $results[$c.Name] += Get-Fps "$Out\$name\$name.log"
            Write-Output ("{0} run {1}: {2:N1} fps" -f $c.Name, $i, $results[$c.Name][-1])
        }
    }
    foreach ($c in $configs) {
        $sorted = $results[$c.Name] | Sort-Object
        Write-Output ("{0}: median {1:N1} fps of {2} (min {3:N1}, max {4:N1})" -f $c.Name,
            $sorted[[int][math]::Floor($sorted.Count / 2)], $sorted.Count, $sorted[0], $sorted[-1])
    }
}
if ($Set -eq "reuse") {
    $null = Invoke-ContentionCapture -Out "$Out\crowd" -Name "crowd" -Seconds 12 -LookDev `
        -Schedule @("3=Contention.LookDevCrowd 0 0 $Crowd", "8=Contention.LookDevCrowd 0 0 $Crowd") `
        -LogPattern "looks|look-dev crowd|Error:" -Engine $Engine
    # 135 s: the second battle reaches tick 2400 (120 s at 20 Hz), where the subsystem logs the sim hash: the "demo" reference
    # run in docs/determinism-runs.md (`simcli --seed 1 --ticks 2400 --data data --demo 1`, same in UE).
    $null = Invoke-ContentionCapture -Out "$Out\battle" -Name "battle" -Seconds 135 -GameArgs @("-ContentionMap=plain") `
        -Schedule @("10=Contention.Battle plain demo") -LogPattern "looks|hash|Error:" -Engine $Engine
    foreach ($log in @("$Out\crowd\crowd.log", "$Out\battle\battle.log")) {
        Write-Output $log
        (Get-Content $log | Select-String "fingerprint|Battle tick").Line | ForEach-Object { Write-Output "  $_" }
    }
}
