# Codex's Coal wreck smoke (#1186, tools/art/court/COAL.md) on the hull fire and the brew-up gas: the stills and the cost the issue
# asks for, before and after. The material is the only difference (setup_hull_fire.py / setup_brew.py with CONTENTION_HULL_MATERIAL=1
# / CONTENTION_BREW_MATERIAL=1 rebuild it), so "before" is a run on the old materials and "after" one on Coal's: run each set once per
# material and name -Out for it. Through the #461 launcher (off screen, low priority). Take the editor lock first. Usage (PowerShell
# tool, repo root):
#   & tools/unreal/run_coal_shots.ps1 -Out D:\Contention\work\1186\after\shots40 -Height 40
#   & tools/unreal/run_coal_shots.ps1 -Out D:\Contention\work\1186\after\lowsun150 -Height 150 -LightPreset lowsun
#   & tools/unreal/run_coal_shots.ps1 -Out D:\Contention\work\1186\after\cost -Set cost -Repeats 3
#
# -Set shots (look-dev wreck row, Contention.LookDev 0 0: sim y 38, the ADC MBT at x 36 and the EDP LTV at 48; fixed 1/60 s steps, so
#   each still lands on the same game time run to run). Both brewed up together at 12.0 s (two simultaneous kills), the game camera
#   at -Height over x 42. Brew907's gas plays until ContentionBrew::EndS (2.25 s), then the hull fire alone:
#     burst_06     0.6 s in: the burst (Brew907's gas)
#     hand_215     2.15 s in: the last frames of the burst
#     hand_240     2.4 s in: the hull fire alone, just after the handover
#     steady_50    5 s in: the steady fire and its column
#   Then, default light (auto exposure): the sudden view change. The camera 300 m away at 18 s and back at 19.6 s:
#     cut_back     0.4 s after the camera came back (the scene's adaptation against the smoke's own correction)
#   or, -LightPreset lowsun (its exposure is fixed at EV100 12): the exposure response, one stop each way:
#     ev11         EV100 11 from 18 s, at 19.5 s (one stop brighter)
#     ev13         EV100 13 from 20 s, at 21.5 s (one stop darker)
# -Set cost (Brodek Vale, scenario valley, the battle running; uncapped, wall clock): the look-dev lineup stood in the village
#   (Contention.LookDev 470 462: soldiers, both factions' vehicles and the destroyed row at sim y 500, x 470..554). The hull fire
#   volume and the brew-up gas draw only on a drawn wreck (BattleView->WreckAnchorsNear), so the fires go on that row's wrecks:
#   brew-ups on both MBTs (506, 554) and the EDP LTV (518), the ADC IFV (494) and EDP IFV (542) knocked out and catching 2 s later.
#   The camera 40 m over x 524. Contention.FrameWindow windows (frame, GPU and game thread time, memory in use): nofire_40 (6 s),
#   burst_40 over the three bursts (2 s), then the five steady fires with the hull fire volume on (on_40, 6 s) and off (off_40:
#   Contention.HullFire 0, the flame cards and oil column instead), the same from 150 m (on_150, off_150).
#   -Repeats runs; prints each window's medians over the runs.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("shots", "cost")][string]$Set = "shots",
    [ValidateSet(40, 150)][int]$Height = 40,
    [ValidateSet("", "lowsun")][string]$LightPreset = "",
    [ValidateRange(1, 6)][int]$Repeats = 3,
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
# A switch for the other set is refused, not silently ignored.
$only = @{ shots = @("Height", "LightPreset"); cost = @("Repeats") }
foreach ($k in $only.Keys) {
    if ($k -eq $Set) { continue }
    foreach ($p in $only[$k]) { if ($PSBoundParameters.ContainsKey($p)) { throw "-$p is for -Set $k only" } }
}
. "$PSScriptRoot\ContentionCapture.ps1"
$pattern = "Battle view|FxWreck|Combat effects|Frame window|hull fire|brew|ExposureLock|LightRig|LogMaterial|Error:"

if ($Set -eq "shots") {
    $row = 38
    $at = @("9=showhud", "10=Contention.LookDev 0 0", "10.5=Contention.CameraLook 42 $row -90", "11=Contention.CameraGame $Height",
        "12=Contention.FxWreck brew 36 $row", "12=Contention.FxWreck brew 48 $row",
        "12.6=Shot", "14.15=Shot", "14.4=Shot", "17=Shot")
    $views = @("burst_06", "hand_215", "hand_240", "steady_50")
    if ($LightPreset -eq "lowsun") {
        $at += @("18=Contention.ExposureLock 11", "19.5=Shot", "20=Contention.ExposureLock 13", "21.5=Shot")
        $views += @("ev11", "ev13")
    } else {
        $at += @("18=Contention.CameraLook 42 $($row + 300) -90", "18.2=Contention.CameraGame $Height",
            "19.6=Contention.CameraLook 42 $row -90", "19.7=Contention.CameraGame $Height", "20=Shot")
        $views += @("cut_back")
    }
    $light = if ($LightPreset -eq "") { "default" } else { $LightPreset }
    $views = @($views | ForEach-Object { "${_}_$Height" })
    $run = Invoke-ContentionCapture -Out $Out -Name "coal${Height}_$light" -Schedule $at -ShotNames $views -Seconds 23 -LookDev `
        -LightPreset $LightPreset -GameArgs @("-UseFixedTimeStep", "-FPS=60") -LogPattern $pattern -Engine $Engine
    Write-Output "stills: $($run.Stills.Count) ($($views -join ', ')), light $light"
    Get-Content $run.Log | Select-String "Combat effects:|FAILED|missing \(run|ExposureLock" | ForEach-Object { $_.Line }
    return
}

# The lineup's destroyed row at y 500 (LookDev y + 38), the village street of run_vale_shots.ps1's village_40 view.
$fires = @("brew 506 500", "brew 554 500", "brew 518 500", "ko 494 500 2", "ko 542 500 2")
$keys = @("nofire_40", "burst_40", "on_40", "off_40", "on_150", "off_150")
$rx = "Frame window (\w+): .* mean ([0-9.]+) ms .* p95 ([0-9.]+) ms, .*GPU mean ([0-9.]+) ms.*game thread mean ([0-9.]+) ms.*MiB at the start, peak ([0-9]+) MiB"
$results = @{}
foreach ($i in 1..$Repeats) {
    # The map's shaders are ready by 45 s (run_eject_shots.ps1); every window opens 1 s after its switch, 2 s after the last closed.
    $at = @("2=showhud", "46=Contention.LookDev 470 462", "48=Contention.CameraLook 524 500 -90", "48.5=Contention.CameraGame 40",
        "52=Contention.FrameWindow 6 nofire_40")
    foreach ($f in $fires) { $at += "60=Contention.FxWreck $f" }
    $at += @("60.1=Contention.FrameWindow 2 burst_40",
        "64=Contention.HullFire 1", "65=Contention.FrameWindow 6 on_40", "72=Contention.HullFire 0", "73=Contention.FrameWindow 6 off_40",
        "80=Contention.CameraGame 150", "82=Contention.HullFire 1", "83=Contention.FrameWindow 6 on_150",
        "90=Contention.HullFire 0", "91=Contention.FrameWindow 6 off_150")
    $run = Invoke-ContentionCapture -Out (Join-Path $Out "run$i") -Name "coalcost" -Schedule $at -Seconds 99 -MaxFps 0 `
        -GameArgs @("-ContentionMap=brodek_vale", "-ContentionScenario=valley") -LogPattern $pattern -Engine $Engine
    $seen = @()
    foreach ($line in (Get-Content $run.Log | Select-String $rx)) {
        $m = $line.Matches[0]
        $seen += $m.Groups[1].Value
        $results[$m.Groups[1].Value] += @([pscustomobject]@{ Mean = [double]$m.Groups[2].Value; P95 = [double]$m.Groups[3].Value
                Gpu = [double]$m.Groups[4].Value; Game = [double]$m.Groups[5].Value; PeakMiB = [double]$m.Groups[6].Value })
    }
    # A window that never reported (one still open when it was asked for) is a broken run, not a missing row.
    foreach ($k in $keys) { if ($seen -notcontains $k) { throw "run ${i}: no 'Frame window $k' line in $($run.Log)" } }
    # Five hull fire volumes and three brew-up gases drawn, or the windows measured something else.
    $summary = (Get-Content $run.Log | Select-String "Combat effects:" | Select-Object -Last 1).Line
    if ($summary -notmatch "hull fire volumes: drawn on (\d+) wrecks" -or [int]$Matches[1] -lt $fires.Count) {
        throw "run ${i}: the hull fire volume was not drawn on all $($fires.Count) wrecks: $summary"
    }
    $hulls = $Matches[0]
    if ($summary -notmatch "Brew907 ammunition gas: drawn on (\d+) brew-ups" -or [int]$Matches[1] -lt 3) {
        throw "run ${i}: the brew-up gas was not drawn on the 3 brew-ups: $summary"
    }
    Write-Output "run ${i}: $hulls; $($Matches[0])"
}
function Median([double[]]$v) { $s = @($v | Sort-Object); $s[[math]::Floor($s.Count / 2)] }
foreach ($k in $keys) {
    $rows = @($results[$k])
    Write-Output ("{0}: median mean {1:N2} ms, p95 {2:N2} ms, GPU {3:N2} ms, game thread {4:N2} ms, peak memory {5:N0} MiB over {6} runs" -f $k,
        (Median ($rows | ForEach-Object { $_.Mean })), (Median ($rows | ForEach-Object { $_.P95 })), (Median ($rows | ForEach-Object { $_.Gpu })),
        (Median ($rows | ForEach-Object { $_.Game })), (Median ($rows | ForEach-Object { $_.PeakMiB })), $rows.Count)
}
