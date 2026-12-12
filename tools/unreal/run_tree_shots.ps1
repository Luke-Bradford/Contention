# Shots and frame times for the sim's lone trees (#641). Every run is off screen, at low priority (ContentionCapture.ps1, #461).
# Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_tree_shots.ps1 -Out D:\Contention\work\641\x -Set probe|shots|frametime [-Repeats 3]
# The change is about the battle, so these runs load map 01 (demo skirmish forces, the first ~45 s are shader preparation).
# The look is at avenue tree 5 (509.2, 67.2) on the main road.
# -Set probe      3 close views in time, to find when the tree falls
# -Set shots      before (-ContentionOwnTrees: the dressing's own random trees, as on main) and after (the map's trees):
#                 rts150 and close40 of the felled trunk, plus the after run's standing tree at 150 m
# -Set frametime  the rts150 view uncapped, -Repeats times each way: "<way> run <n>: <fps> fps" in frametime.txt
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("probe", "shots", "frametime")][string]$Set = "shots",
    [ValidateRange(1, 10)][int]$Repeats = 3,
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

# Forced states (Contention.TreeState, look-dev): avenue tree 5 felled westward across the road (dir 4), its neighbours snapped
# and stripped. A fire mission from a howitzer (Contention.Order mission) left these trees standing in the first probes, so the
# real path (sim damage -> TreeDamaged -> swap) is covered by the sim's own tests and by SyncTrees, not by these shots.
$fire = @("20=Contention.TreeState 4 3 4", "20.1=Contention.TreeState 5 2 4", "20.2=Contention.TreeState 6 1")
$look = @("Contention.CameraPreset off", "Contention.CameraLook 509 67 -90")
function View([double]$t, [string]$kind) {
    if ($kind -eq "rts150") { return @("$t=Contention.CameraPreset off", "$($t + 0.2)=Contention.CameraLook 509 67 -90", "$($t + 0.5)=Contention.CameraPreset rts150") }
    return @("$t=Contention.CameraPreset off", "$($t + 0.2)=Contention.CameraLook 509 67 -90", "$($t + 0.4)=Contention.CameraHeight 40",
        "$($t + 0.6)=Contention.CameraPitch -35")
}
$args0 = @("-ContentionNoFog")

if ($Set -eq "probe") {
    $s = $fire + (View 8 "close40") + @("15=Shot", "25=Shot", "40=Shot", "60=Shot")
    $null = Invoke-ContentionCapture -Out $Out -Name "probe" -Schedule $s -ShotNames @("t15", "t25", "t40", "t60") -Seconds 63 `
        -GameArgs $args0 -LogPattern "fps|Error:|lone trees|Order" -Engine $Engine
}
if ($Set -eq "shots") {
    $after = $fire + (View 8 "rts150") + @("12=Shot") + (View 30 "rts150") + @("36=Shot") + (View 38 "close40") + @("44=Shot")
    $null = Invoke-ContentionCapture -Out $Out -Name "after" -Schedule $after -ShotNames @("rts150_standing", "rts150_felled", "close40_felled") `
        -Seconds 48 -GameArgs $args0 -LogPattern "fps|Error:|lone trees|Order" -Engine $Engine
    $before = $fire + (View 30 "rts150") + @("36=Shot") + (View 38 "close40") + @("44=Shot")
    $null = Invoke-ContentionCapture -Out $Out -Name "before" -Schedule $before -ShotNames @("rts150", "close40") `
        -Seconds 48 -GameArgs ($args0 + @("-ContentionOwnTrees")) -LogPattern "fps|Error:|lone trees|Order" -Engine $Engine
}
if ($Set -eq "frametime") {
    New-Item -ItemType Directory -Force -Path $Out | Out-Null
    $lines = @()
    foreach ($way in @(@{ Name = "before"; Extra = @("-ContentionOwnTrees") }, @{ Name = "after"; Extra = @() })) {
        $fps = @()
        for ($n = 1; $n -le $Repeats; $n++) {
            $run = Invoke-ContentionCapture -Out (Join-Path $Out "frametime_$($way.Name)_$n") -Name "frametime" `
                -Schedule ((View 8 "rts150") + @("50=Shot")) -ShotNames @("rts150") -Seconds 55 -MaxFps 0 `
                -GameArgs ($args0 + $way.Extra) -LogPattern "fps|Error:" -Engine $Engine
            $text = Get-Content $run.Log -Raw
            if ($text -notmatch "= ([0-9.]+) fps") { throw "no fps line in $($run.Log)" }
            $fps += [double]$Matches[1]
            $lines += "$($way.Name) run ${n}: $($Matches[1]) fps"
        }
        $sorted = $fps | Sort-Object
        $lines += "$($way.Name) median: $($sorted[[int][Math]::Floor($sorted.Count / 2)]) fps of $($fps.Count) runs"
    }
    $lines | Set-Content (Join-Path $Out "frametime.txt")
    $lines
}
