# Frame rate of the slice battle seen from a strategic height (#330), with the symbols (Contention.StrategicSymbols 1) and
# with the tactical icons at every height (0: what the HUD drew before the symbols), -Repeats times each, uncapped, in turn.
# Usage (PowerShell tool, from the repo root; about 80 s per run):
#   & tools/unreal/run_strategic_frametime.ps1 -Out D:\Contention\work\330\frametime -Repeats 3 -Height 800
# Every run is the same length and the camera is placed at 46 s, so the fps line of "Battle view done" differs only by what
# the HUD drew. Prints one line per run and the median of each.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateRange(1, 10)][int]$Repeats = 3,
    [ValidateRange(10, 3000)][int]$Height = 800,
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$configs = @(
    @{ Name = "symbols"; Cvar = "Contention.StrategicSymbols 1" },
    @{ Name = "icons"; Cvar = "Contention.StrategicSymbols 0" }
)
$results = @{}
foreach ($i in 1..$Repeats) {
    foreach ($c in $configs) {
        $at = @("46=Contention.CameraPreset off", "46.2=Contention.CameraLook 520 120 -90", "46.4=Contention.CameraHeight $Height")
        $run = Invoke-ContentionCapture -Out "$Out\$($c.Name)_$i" -Name "$($c.Name)_$i" -Schedule $at -Seconds 80 -MaxFps 0 `
            -GameArgs @("-ContentionScenario=slice", "-ExecCmds=`"$($c.Cvar)`"") -LogPattern "Battle view done|Error:" -Engine $Engine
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
