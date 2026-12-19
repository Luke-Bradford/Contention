# Brodek Vale with Codex's Bough916Kit (#1176): field edge and a fallen oak, before (-ContentionOldBough: the dressing set's plants, as
# on main) and after, and the frame cost under simultaneous impacts. Off screen, BelowNormal (ContentionCapture.ps1, #461); the change
# is about the battle map, so these runs load brodek_vale with scenario valley. Take the editor lock first (Saved/Court/Editor.lock).
# Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_vale_bough_shots.ps1 -Out D:\Contention\work\1176\shots -Set shots
#   & tools/unreal/run_vale_bough_shots.ps1 -Out D:\Contention\work\1176\frametime -Set frametime [-Rounds 3]
# Views (sim metres), Codex's pitches (BOUGH.md: 150 m at -52.78 deg, 40 m at -42.18 deg), yaw -90 (north up):
#   edge_150, edge_40   wood_1's south-west edge at (850, 285): kit pines and shrubs, the verge's kit grass, a rifle squad in the margin
#   edge_40_nofade      the same with Contention.CrownFade 0: the crowns the fade made see-through for the squad, drawn solid
#   oak_40              lone tree 5 (669, 310), looked at from (669, 314), 22.7 m, drawn as bough_tree_oak_1 (a hedge-line oak too tall for the street models)
#   oakdown_40/150      the same oak felled south (Contention.TreeState 5 3 6: the view's own swap path, as a sim fall draws it)
#   "after" runs with -ContentionBoughContact: the log gives each builder's worst standing-plant base above the ground (no floating meshes).
# -Set frametime: uncapped, real time step, before and after alternated -Rounds times (shared machine: compare medians, not runs).
#   Windows of 5 wall seconds: edge_quiet, edge_impacts (six 81 mm blasts at once round the edge, every 0.5 s for 4 s) and
#   wood_quiet (150 m over wood_1's pines). Lines "<way> <window>: <mean ms> ms, p95 <ms>, GPU <ms>" go to frametime.txt.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("shots", "frametime")][string]$Set = "shots",
    [ValidateRange(1, 6)][int]$Rounds = 3,
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

$vale = @("-ContentionMap=brodek_vale", "-ContentionScenario=valley")
$pattern = "fps|hash|Vale Bough|Vale planting|ground cover|lies as|TreeState|Frame window|Error"
function View([double]$t, [double]$x, [double]$y, [int]$height) {
    $pitch = if ($height -ge 150) { "-52.78" } else { "-42.18" }
    return @("$t=Contention.CameraPreset off", "$($t + 0.3)=Contention.CameraLook $x $y -90", "$($t + 0.6)=Contention.CameraHeight $height",
        "$($t + 0.9)=Contention.CameraPitch $pitch")
}

if ($Set -eq "shots") {
    # The squad stands in the field margin, the oak falls at 62 s; fixed 1/60 s steps, so both runs see the same frames.
    $s = @("2=showhud", "10=Contention.Order spawn adc_rifle_squad 0 846 281") +
        (View 40 850 285 150) + @("46=Shot") +
        (View 47 850 285 40) + @("53=Shot", "54=Contention.CrownFade 0", "57=Shot", "58=Contention.CrownFade 1") +
        (View 59 669 314 40) + @("65=Shot") +
        (View 66 669 300 40) + @("67=Contention.TreeState 5 3 6", "72=Shot") +
        (View 73 669 300 150) + @("79=Shot")
    $names = @("edge_150", "edge_40", "edge_40_nofade", "oak_40", "oakdown_40", "oakdown_150")
    foreach ($way in @(@{ Name = "after"; Extra = @("-ContentionBoughContact") }, @{ Name = "before"; Extra = @("-ContentionOldBough") })) {
        $null = Invoke-ContentionCapture -Out (Join-Path $Out $way.Name) -Name $way.Name -Schedule $s -ShotNames $names -Seconds 82 `
            -GameArgs ($vale + @("-UseFixedTimeStep", "-FPS=60") + $way.Extra) -LogPattern $pattern -Engine $Engine
    }
}
if ($Set -eq "frametime") {
    New-Item -ItemType Directory -Force -Path $Out | Out-Null
    $blasts = @()
    foreach ($k in 0..8) {
        $t = 54.2 + 0.5 * $k
        foreach ($p in @("830 270", "845 282", "860 276", "872 292", "838 296", "856 300")) { $blasts += "$t=Contention.FxImpact mortar_81 $p" }
    }
    $s = @("2=showhud") + (View 40 850 285 40) + @("46=Contention.FrameWindow 5 edge_quiet", "54=Contention.FrameWindow 5 edge_impacts") +
        $blasts + (View 64 900 160 150) + @("70=Contention.FrameWindow 5 wood_quiet", "78=Shot")
    $lines = @()
    for ($n = 1; $n -le $Rounds; $n++) {
        foreach ($way in @(@{ Name = "before"; Extra = @("-ContentionOldBough") }, @{ Name = "after"; Extra = @() })) {
            $run = Invoke-ContentionCapture -Out (Join-Path $Out "$($way.Name)_$n") -Name "frametime" -Schedule $s -ShotNames @("wood_150") `
                -Seconds 82 -MaxFps 0 -GameArgs ($vale + $way.Extra) -LogPattern $pattern -Engine $Engine
            $text = Get-Content $run.Log -Raw
            foreach ($w in @("edge_quiet", "edge_impacts", "wood_quiet")) {
                if ($text -notmatch "Frame window ${w}: \d+ frames, mean ([0-9.]+) ms \([0-9.]+ fps\), p95 ([0-9.]+) ms, worst [0-9.]+ ms; (GPU mean ([0-9.]+) ms|GPU n/a)") {
                    throw "no '$w' window in $($run.Log)"
                }
                $lines += "$($way.Name) $w round ${n}: $($Matches[1]) ms, p95 $($Matches[2]) ms, GPU $(if ($Matches[4]) { $Matches[4] } else { 'n/a' }) ms"
            }
            $lines += ("{0} round {1}: peak memory {2:n0} MB" -f $way.Name, $n, $run.PeakMemoryMB)
        }
    }
    $lines | Set-Content (Join-Path $Out "frametime.txt")
    $lines
}
