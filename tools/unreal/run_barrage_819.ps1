# Frame time under a mortar barrage (#819), on the battle map (the change is about the battle). Three mortar sections are staged
# south of the village (squads 14-16, after the demo's 0-13) and fire missions on the open field at (440, 418) at 37 s and again
# at 52 s; the camera watches the strike area from the RTS 150 m preset.
# Frame time is measured in the same session (runs minutes apart on the shared server differ by up to 30 %):
#   quiet      38-42 s, the camera already on the strike area, nothing landing yet
#   on / off   from 44 s, 2 s windows alternating combat effects shown (Contention.Vfx 1) and hidden (Contention.Vfx 0), so the
#              barrage's effects are compared with the same barrage undrawn (hidden effects still run, so `off` is the
#              render cost only)
# Each window logs "Frame window <label>: ... mean, p95, worst, peak particles" (Contention.FrameWindow). Uncapped, real time step.
# -Shots adds stills with effects on (fixed 1/60 s step, 60 fps cap, so no frame times): the barrage from the RTS camera and close.
# Usage (PowerShell tool, from the repo root; about 2 min per run):
#   & tools/unreal/run_barrage_819.ps1 -Out D:\Contention\work\819\ft -Repeats 3
#   & tools/unreal/run_barrage_819.ps1 -Out D:\Contention\work\819\shots -Shots
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateRange(1, 10)][int]$Repeats = 1,
    [switch]$Shots,
    [string[]]$Extra = @(),
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$target = "440 418"
$stage = @("2.4=Contention.Order spawn adc_guided_mortar 0 420 150", "2.5=Contention.Order spawn edp_mortar_team 0 435 150",
    "2.6=Contention.Order spawn psa_mortar_team 0 450 150",
    "37=Contention.Order mission 14 $target", "37.1=Contention.Order mission 15 $target", "37.2=Contention.Order mission 16 $target",
    "52=Contention.Order mission 14 $target", "52.1=Contention.Order mission 15 $target", "52.2=Contention.Order mission 16 $target",
    "36=Contention.CameraPreset rts150", "36.3=Contention.CameraLook 440 400 -90")
if ($Shots) {
    $names = @("barrage_rts150_a", "barrage_rts150_b", "barrage_close_a", "barrage_close_b", "barrage_linger")
    $at = $stage + @("47=Shot", "49=Shot", "56=Contention.CameraPreset ref100", "56.3=Contention.CameraLook 440 410 -90",
        "57=Contention.CameraHeight 45", "61=Shot", "63=Shot", "72=Contention.CameraPreset rts150", "72.3=Contention.CameraLook 440 400 -90", "74=Shot")
    $run = Invoke-ContentionCapture -Out $Out -Name "barrage" -Schedule $at -ShotNames $names -Seconds 78 `
        -GameArgs (@("-UseFixedTimeStep", "-FPS=60") + $Extra) -LogPattern "Combat effects|Battle view done|hash|LogMaterial|Error:" -Engine $Engine
    Write-Output "stills: $($run.Stills.Count) -> $Out"
    return
}
$results = @{}
foreach ($i in 1..$Repeats) {
    $at = $stage + @("38=Contention.FrameWindow 4 quiet")
    for ($w = 0; $w -lt 14; $w++) {
        $t = 44 + 2 * $w
        $on = ($w % 2) -eq 0
        $at += "$t=Contention.Vfx $(if ($on) { 1 } else { 0 })"
        $at += "$($t + 0.1)=Contention.FrameWindow 1.8 $(if ($on) { 'on' } else { 'off' })"
    }
    $dir = "$Out\run_$i"
    $null = Invoke-ContentionCapture -Out $dir -Name "ft" -Schedule $at -Seconds 74 -MaxFps 0 -GameArgs $Extra `
        -LogPattern "Frame window|Combat effects|Battle view done|Error:" -Engine $Engine
    foreach ($line in (Get-Content "$dir\ft.log" | Select-String "Frame window (\w+): (\d+) frames, mean ([0-9.]+) ms .* p95 ([0-9.]+) ms, worst ([0-9.]+) ms; peak (\d+)")) {
        $m = $line.Matches[0].Groups
        $k = $m[1].Value
        if (-not $results.ContainsKey($k)) { $results[$k] = @() }
        $results[$k] += [pscustomobject]@{ Mean = [double]$m[3].Value; P95 = [double]$m[4].Value; Worst = [double]$m[5].Value; Peak = [int]$m[6].Value }
        Write-Output ("run {0} {1}: mean {2} ms, p95 {3} ms, worst {4} ms, peak {5} particles" -f $i, $k, $m[3].Value, $m[4].Value, $m[5].Value, $m[6].Value)
    }
}
foreach ($k in @("quiet", "on", "off")) {
    if (-not $results.ContainsKey($k)) { continue }
    $r = $results[$k]
    $mean = ($r | Measure-Object Mean -Average).Average
    $p95 = ($r | Measure-Object P95 -Average).Average
    $worst = ($r | Measure-Object Worst -Maximum).Maximum
    $peak = ($r | Measure-Object Peak -Maximum).Maximum
    Write-Output ("{0}: {1} windows, mean {2:N2} ms ({3:N1} fps), p95 {4:N2} ms, worst {5:N2} ms, peak {6} particles" -f $k, $r.Count, $mean, (1000 / $mean), $p95, $worst, $peak)
}
