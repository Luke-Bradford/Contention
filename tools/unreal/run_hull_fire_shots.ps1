# Codex's hull fire on burning Wreck13 wrecks (#907 step 6, tools/art/court/HULL_FIRE.md), beside the flame cards and oil column it
# replaces. Through the #461 launcher (off screen, low priority), on the look-dev level's wreck lineup (run_wreck_kit_shots.ps1
# -Set lineup: Contention.LookDev 0 0, the wreck row at sim y 38, x 0..84: adc ltv, apc, ifv, mbt, then the same for edp; the MBTs
# brewed up with their turrets thrown). Usage (PowerShell tool, repo root):
#   & tools/unreal/run_hull_fire_shots.ps1 -Out D:\Contention\work\907\step6\after
#   & tools/unreal/run_hull_fire_shots.ps1 -Out D:\Contention\work\907\step6\before -HullFire 0
#   & tools/unreal/run_hull_fire_shots.ps1 -Out D:\Contention\work\907\step6\cost -Set frametime -Repeats 3
#
# Fires (Contention.FxWreck, at 12 s): brew-ups on both MBTs (36, 84) and the EDP LTV (48), knocked out and catching on the ADC
# IFV (24, after 8 s) and the EDP IFV (72, after 14 s): five wrecks.
# -Set shots: Contention.HullFire -HullFire from 1 s (1 the volume, 0 the flame cards and oil column: the "before"), the same fire
#   ages either way. Views, game camera:
#     row_150     the whole row from 150 m, 26 s into the fires
#     mbt_40a     the ADC MBT (thrown turret, the fire on its turret ring) and IFV from 40 m, 30 s in
#     ltv_40e     the EDP LTV (its door openings) and MBT from 40 m, 34 s in
#     ignite_40   the ADC IFV catching (8 s after its death), from 40 m, 1.4 s after it caught
#   -LightPreset lowsun: the same in the low evening sun (the fire lighting the ground).
# -Set frametime (uncapped): the row from 40 m and from 150 m, Contention.FrameWindow 8 s windows alternating the volume on and off
#   (Contention.HullFire 1 / 0) in one session, after a window with no fires; -Repeats runs; prints the median of each window's
#   means and p95s over the runs, and the log's hull fire tally.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("shots", "frametime")][string]$Set = "shots",
    [ValidateSet(0, 1)][int]$HullFire = 1,
    [ValidateRange(1, 10)][int]$Repeats = 3,
    [ValidateSet("", "overcast", "lowsun")][string]$LightPreset = "",
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

$row = 38
$fires = @("Contention.FxWreck brew 36 $row", "Contention.FxWreck brew 84 $row", "Contention.FxWreck brew 48 $row",
    "Contention.FxWreck ko 24 $row 8", "Contention.FxWreck ko 72 $row 14")
$pattern = "Battle view|FxWreck|Combat effects|Frame window|hull fire|LogMaterial|Error:"

if ($Set -eq "shots") {
    $at = @("1=Contention.HullFire $HullFire", "9=showhud", "10=Contention.LookDev 0 0")
    $t = 12.0
    foreach ($f in $fires) { $at += "$t=$f"; $t += 0.1 }
    # The ADC IFV's fire (FxWreck at 12.3 s, catching 8 s later) is 1.4 s old at 21.7 s.
    $at += @(
        "18=Contention.CameraLook 24 $row -90", "18.5=Contention.CameraGame 40", "21.7=Shot",
        "34=Contention.CameraLook 42 $row -90", "34.5=Contention.CameraGame 150", "38=Shot",
        "39=Contention.CameraLook 30 $row -90", "39.5=Contention.CameraGame 40", "42=Shot",
        "43=Contention.CameraLook 66 $row -90", "43.5=Contention.CameraGame 40", "46=Shot")
    $views = @("ignite_40", "row_150", "mbt_40a", "ltv_40e")
    $run = Invoke-ContentionCapture -Out $Out -Name "hf" -Schedule $at -ShotNames $views -Seconds 48 -LookDev -LightPreset $LightPreset `
        -LogPattern $pattern -Engine $Engine
    Write-Output "stills: $($run.Stills.Count) ($($views -join ', ')), Contention.HullFire $HullFire"
    Get-Content $run.Log | Select-String "Combat effects:|FAILED|missing \(run" | ForEach-Object { $_.Line }
    return
}

$keys = @("nofire_40", "on_40", "off_40", "on_40b", "off_40b", "on_150", "off_150", "on_150b", "off_150b")
$results = @{}
foreach ($i in 1..$Repeats) {
    $at = @("9=showhud", "10=Contention.LookDev 0 0", "11=Contention.CameraLook 42 $row -90", "11.5=Contention.CameraGame 40",
        "14=Contention.FrameWindow 8 nofire_40")
    $t = 23.0
    foreach ($f in $fires) { $at += "$t=$f"; $t += 0.1 }
    # Windows from 40 s: both catching fires are alight (23.3 + 14 s); each window is preceded by its switch.
    $t = 40.0
    foreach ($k in $keys[1..8]) {
        if ($k -eq "on_150") { $at += "$($t - 1.5)=Contention.CameraGame 150" }
        $on = if ($k.StartsWith("on")) { 1 } else { 0 }
        $at += "$t=Contention.HullFire $on"
        $at += "$($t + 1)=Contention.FrameWindow 8 $k"
        $t += 10.0
    }
    $run = Invoke-ContentionCapture -Out (Join-Path $Out "run$i") -Name "hff" -Schedule $at -Seconds ([int]$t + 2) -LookDev -MaxFps 0 `
        -LogPattern $pattern -Engine $Engine
    foreach ($line in (Get-Content $run.Log | Select-String "Frame window (\S+): .* mean ([0-9.]+) ms .* p95 ([0-9.]+) ms")) {
        $m = $line.Matches[0]
        $results[$m.Groups[1].Value] += @([pscustomobject]@{ Mean = [double]$m.Groups[2].Value; P95 = [double]$m.Groups[3].Value })
    }
    Get-Content $run.Log | Select-String "Combat effects:" | Select-Object -Last 1 | ForEach-Object {
        if ($_.Line -match "hull fire volumes: [^;]*") { Write-Output "run ${i}: $($Matches[0])" }
    }
}
# Each side's two windows per height pooled: the medians of the window means and p95s.
foreach ($group in @(@("nofire_40"), @("on_40", "on_40b"), @("off_40", "off_40b"), @("on_150", "on_150b"), @("off_150", "off_150b"))) {
    $rows = @($group | ForEach-Object { $results[$_] } | Where-Object { $_ })
    if ($rows.Count -eq 0) { throw "no frame window '$($group -join "/")' in the logs" }
    $means = @($rows | ForEach-Object { $_.Mean } | Sort-Object)
    $p95s = @($rows | ForEach-Object { $_.P95 } | Sort-Object)
    Write-Output ("{0}: median mean {1:N2} ms, median p95 {2:N2} ms over {3} windows" -f ($group[0] -replace "b$", ""),
        $means[[math]::Floor($means.Count / 2)], $p95s[[math]::Floor($p95s.Count / 2)], $means.Count)
}
