# Fixed shots of one shell impact (#904): the judging loop for the Niagara effects rebuild. On the battle map (the effect
# is judged on the ground it lands on), open field south of the village at (440, 418), the real game camera at 150 m and
# then 40 m (Contention.CameraGame: the zoom bands' own pitch), one burst per height, stills at fixed times after it:
#   flash 0.05 s, fireball 0.3 s, column 1 s, hang 3 s, linger 8 s.
# -Fire is the console command that makes the burst, with {x} {y} replaced by the target point: the old effects'
# `Contention.VfxTest` (a mortar_81 blast 20 m right of the camera focus, the baseline) or the rebuild's own command.
# Usage (PowerShell tool, from the repo root; about 1.5 min):
#   & tools/unreal/run_impact_904.ps1 -Out Saved\Fx\904\baseline
#   & tools/unreal/run_impact_904.ps1 -Out Saved\Fx\904\r1 -Fire "Contention.FxImpact mortar_81 {x} {y}"
# -Load: frame time instead of stills (issue #904: 30 hits at once must hold frame rate). Uncapped, real time step, the RTS camera at
# 150 m over the field: a quiet window, then 30 impacts in a 6 x 5 grid (8 m apart) fired in the same frame, then windows while
# they play out. Each window logs "Frame window <label>: ... mean, p95, worst" (Contention.FrameWindow).
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [string]$Fire = "Contention.VfxTest",
    [string]$Target = "440 418",
    [ValidateSet("", "overcast", "lowsun")][string]$LightPreset = "",
    [switch]$Load,
    [string[]]$Extra = @(),
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$xy = $Target -split ' '
if ($Load) {
    $at = @("30=Contention.CameraGame 150", "30.2=Contention.CameraLook $Target -90", "34=Contention.FrameWindow 3 quiet")
    foreach ($i in 0..5) { foreach ($j in 0..4) {
        $x = [double]$xy[0] - 20 + 8 * $i; $y = [double]$xy[1] - 16 + 8 * $j
        $at += "38=" + ($Fire -replace '\{x\}', $x -replace '\{y\}', $y)
    } }
    $at += @("38.05=Contention.FrameWindow 2 hits_0_2s", "40.2=Contention.FrameWindow 3 hits_2_5s", "43.4=Contention.FrameWindow 5 smoke_5_10s")
    $null = Invoke-ContentionCapture -Out $Out -Name "load" -Schedule $at -Seconds 50 -MaxFps 0 -GameArgs $Extra `
        -LogPattern "Frame window|FxImpact|Error:" -Engine $Engine
    Get-Content "$Out\load.log" | Select-String "Frame window" | ForEach-Object { $_.Line -replace '^.*Frame window', 'Frame window' }
    return
}
$cmd = $Fire -replace '\{x\}', $xy[0] -replace '\{y\}', $xy[1]
$offsets = [ordered]@{ flash = 0.05; fireball = 0.3; column = 1.0; hang = 3.0; linger = 8.0 }
$at = @()
$names = @()
foreach ($h in @(@{ M = 150; T = 30 }, @{ M = 40; T = 45 })) {
    $at += "$($h.T)=Contention.CameraGame $($h.M)"
    $at += "$($h.T + 0.2)=Contention.CameraLook $Target -90"
    $burst = $h.T + 3
    $at += "$burst=$cmd"
    foreach ($k in $offsets.Keys) {
        $at += ("{0}=Shot" -f ($burst + $offsets[$k]).ToString([cultureinfo]::InvariantCulture))
        $names += "h$($h.M)_$k"
    }
}
$launchArgs = @{
    Out = $Out; Name = "impact"; Schedule = $at; ShotNames = $names; Seconds = 58
    GameArgs = (@("-UseFixedTimeStep", "-FPS=60") + $Extra)
    LogPattern = "VfxTest|FxImpact|Niagara|CameraGame|Combat effects|LogMaterial|Error:"; Engine = $Engine
}
if ($LightPreset -ne "") { $launchArgs.LightPreset = $LightPreset }
$run = Invoke-ContentionCapture @launchArgs
Write-Output "stills: $($run.Stills.Count) -> $Out"
