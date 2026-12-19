# Codex's ammunition fire gas on brewed-up Wreck13 wrecks (#1173, tools/art/court/BREW.md), beside #1159's round fireball glows it
# replaces. Through the #461 launcher (off screen, low priority), on the look-dev level's wreck lineup (Contention.LookDev 0 0, the
# wreck row at sim y 38, x 0..84: adc ltv, apc, ifv, mbt, then the same for edp). Usage (PowerShell tool, repo root):
#   & tools/unreal/run_brew_shots.ps1 -Out D:\Contention\work\1173\after40 -Height 40
#   & tools/unreal/run_brew_shots.ps1 -Out D:\Contention\work\1173\before40 -Height 40 -Brew 0
#   & tools/unreal/run_brew_shots.ps1 -Out D:\Contention\work\1173\cost -Set frametime -Repeats 3
#
# -Set shots (fixed 1/60 s step, so every still lands on the same game time run to run): Contention.Brew -Brew from 1 s (1 the gas,
#   0 #1159's round glows and puffs: the "before"; read when a brew-up's death plays, so it is set before the first). From -Height m:
#     pair_hit      the ADC MBT (36) and the EDP LTV (48) brewed up together at 12.0 s (two simultaneous kills), 0.3 s in
#     pair_mid      the same, 0.9 s in
#     pair_late     the same, 1.6 s in
#     pair_steady   the same, 4 s in: the hull fire alone, back at the same age
#     away          the EDP IFV (72) and MBT (84) brewed up at 20.0 s with the camera 300 m away (both out of the frame), 0.3 s in
#     back_mid      the same, the camera back 1.5 s in: the burst resumed at its own age, not restarted
#     back_steady   the same, 4.5 s in
# -Set frametime (uncapped, wall clock): one session per run: a no-fire window from 40 m, then five brew-ups at once (24, 36, 48,
#   72, 84) and a 2 s window over their bursts, an 8 s window of the five steady fires from 40 m, then one from 150 m. -Repeats
#   pairs of runs (Contention.Brew 1, then 0); prints each window's median mean and p95 per side, and the log's tallies.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("shots", "frametime")][string]$Set = "shots",
    [ValidateSet(0, 1)][int]$Brew = 1,
    [ValidateSet(40, 150)][int]$Height = 40,
    [ValidateRange(1, 10)][int]$Repeats = 3,
    [ValidateSet("", "overcast", "lowsun")][string]$LightPreset = "",
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
# A switch for the other set is refused, not silently ignored.
$only = @{ shots = @("Brew", "Height", "LightPreset"); frametime = @("Repeats") }
foreach ($k in $only.Keys) {
    if ($k -eq $Set) { continue }
    foreach ($p in $only[$k]) { if ($PSBoundParameters.ContainsKey($p)) { throw "-$p is for -Set $k only" } }
}
. "$PSScriptRoot\ContentionCapture.ps1"

$row = 38
$pattern = "Battle view|FxWreck|Combat effects|Frame window|hull fire|brew|LogMaterial|Error:"

if ($Set -eq "shots") {
    $at = @("1=Contention.Brew $Brew", "9=showhud", "10=Contention.LookDev 0 0",
        "10.5=Contention.CameraLook 42 $row -90", "11=Contention.CameraGame $Height",
        "12=Contention.FxWreck brew 36 $row", "12=Contention.FxWreck brew 48 $row",
        "12.3=Shot", "12.9=Shot", "13.6=Shot", "16=Shot",
        # Away (300 m north of the row, both wrecks out of the frame) before the second pair brews up, back 1.5 s in.
        "17=Contention.CameraLook 78 $($row + 300) -90", "17.5=Contention.CameraGame $Height",
        "20=Contention.FxWreck brew 72 $row", "20=Contention.FxWreck brew 84 $row", "20.3=Shot",
        "20.6=Contention.CameraLook 78 $row -90", "20.8=Contention.CameraGame $Height", "21.5=Shot", "24.5=Shot")
    $views = @("pair_hit", "pair_mid", "pair_late", "pair_steady", "away", "back_mid", "back_steady") | ForEach-Object { "${_}_$Height" }
    $run = Invoke-ContentionCapture -Out $Out -Name "brew$Height" -Schedule $at -ShotNames $views -Seconds 26 -LookDev `
        -LightPreset $LightPreset -GameArgs @("-UseFixedTimeStep", "-FPS=60") -LogPattern $pattern -Engine $Engine
    Write-Output "stills: $($run.Stills.Count) ($($views -join ', ')), Contention.Brew $Brew"
    Get-Content $run.Log | Select-String "Combat effects:|FAILED|missing \(run" | ForEach-Object { $_.Line }
    return
}

$keys = @("nofire_40", "burst_40", "steady_40", "steady_150")
$results = @{}
foreach ($i in 1..$Repeats) {
    foreach ($side in 1, 0) {
        $at = @("1=Contention.Brew $side", "9=showhud", "10=Contention.LookDev 0 0", "11=Contention.CameraLook 54 $row -90",
            "11.5=Contention.CameraGame 40", "14=Contention.FrameWindow 8 nofire_40")
        foreach ($x in 24, 36, 48, 72, 84) { $at += "24=Contention.FxWreck brew $x $row" }
        $at += @("24.1=Contention.FrameWindow 2 burst_40", "30=Contention.FrameWindow 8 steady_40", "39=Contention.CameraGame 150",
            "41=Contention.FrameWindow 8 steady_150")
        $run = Invoke-ContentionCapture -Out (Join-Path $Out "run${i}_brew$side") -Name "brewf" -Schedule $at -Seconds 51 -LookDev `
            -MaxFps 0 -LogPattern $pattern -Engine $Engine
        foreach ($line in (Get-Content $run.Log | Select-String "Frame window (\S+): .* mean ([0-9.]+) ms .* p95 ([0-9.]+) ms")) {
            $m = $line.Matches[0]
            $results["$($m.Groups[1].Value)/$side"] += @([pscustomobject]@{ Mean = [double]$m.Groups[2].Value; P95 = [double]$m.Groups[3].Value })
        }
        Get-Content $run.Log | Select-String "Combat effects:" | Select-Object -Last 1 | ForEach-Object {
            $tally = @()
            foreach ($p in "\d+ brew-up fireballs with round glows, \d+ left to the Brew907 gas", "Brew907 ammunition gas: [^;]*") {
                if ($_.Line -match $p) { $tally += $Matches[0] }
            }
            Write-Output "run $i, Contention.Brew ${side}: $($tally -join '; ')"
        }
    }
}
# Medians over the runs of each window's mean and p95, per side.
foreach ($k in $keys) {
    foreach ($side in 1, 0) {
        $rows = @($results["$k/$side"] | Where-Object { $_ })
        if ($rows.Count -eq 0) { throw "no frame window '$k' with Contention.Brew $side in the logs" }
        $means = @($rows | ForEach-Object { $_.Mean } | Sort-Object)
        $p95s = @($rows | ForEach-Object { $_.P95 } | Sort-Object)
        Write-Output ("{0}, Contention.Brew {1}: median mean {2:N2} ms, median p95 {3:N2} ms over {4} runs" -f $k, $side,
            $means[[math]::Floor($means.Count / 2)], $p95s[[math]::Floor($p95s.Count / 2)], $means.Count)
    }
}
