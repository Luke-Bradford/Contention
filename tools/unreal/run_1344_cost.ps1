# The GPU cost of the shot effects (muzzle flashes, gun smoke, impacts, tracers) in the slice village fight at the 40 m game camera (#1344).
#
#   & tools/unreal/run_1344_cost.ps1 -Out D:\Contention\work\1344\cost_after [-Rounds 2]
#
# The slice battle, AI vs AI, seed 1, fog off, on the fixed 1/30 s step (every run steps the same fight), no frame cap, 1920x1080.
# The camera sits at 40 m over the village fight (6:31-6:41, tools/unreal/film/village_fight_40.json's point) from 6:25. Then, per
# round, two frame windows (Contention.FrameWindow, 1.2 s of wall time each): one with the shot effects drawn
# (Contention.FxShots 1), one with them hidden (FxShots 0: muzzle flashes, gun smoke, impacts, tracers). On minus off is what
# they cost; run it on two builds to compare. Rounds alternate on and off so the fight's own load changes hit both sides.
#
# Prints each window's line (GPU mean and p95, frame mean, peak effect particles) and the medians of on, off and on - off.
# The editor lock (CLAUDE.md, shared machine) is taken for the run as run_film.ps1 takes it.
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateRange(1, 4)][int]$Rounds = 2,
    [string]$Engine = "D:\UE\5.8",
    [string]$LockDir = "",
    [int]$LockWaitMinutes = 180
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
if ($LockDir -eq "") {
    if ($env:CONTENTION_EDITOR_LOCK) { $LockDir = $env:CONTENTION_EDITOR_LOCK }
    else {
        $common = & git -C $PSScriptRoot rev-parse --path-format=absolute --git-common-dir
        if ($LASTEXITCODE -ne 0 -or -not $common) { throw "cannot find the main checkout; pass -LockDir or set CONTENTION_EDITOR_LOCK" }
        $LockDir = Join-Path (Split-Path ($common.Trim() -replace '/', '\') -Parent) "Saved\Court\Editor.lock"
    }
}
New-Item -ItemType Directory -Force $Out | Out-Null

# The fight's point (village_fight_40.json) and its stretch of game time; the windows are spaced 4.5 game s apart, more than a
# 1.2 s wall window lasts in game time at this step (about 2.3 game s per wall s at 70 fps), so none overlaps the next.
$schedule = @("0.5=showhud", "385=Contention.CameraLook 492 497", "385.5=Contention.CameraGame 40")
$t = 389.0
$labels = @()
for ($r = 1; $r -le $Rounds; $r++) {
    foreach ($on in 1, 0) {
        $label = "{0}_{1}" -f $(if ($on) { "on" } else { "off" }), $r
        $schedule += ("{0}=Contention.FxShots {1}" -f $t.ToString([cultureinfo]::InvariantCulture), $on)
        $schedule += ("{0}=Contention.FrameWindow 1.2 {1}" -f ($t + 0.3).ToString([cultureinfo]::InvariantCulture), $label)
        $labels += $label
        $t += 4.5
    }
}
$seconds = [int][math]::Ceiling($t) + 2
$gameArgs = @("-UseFixedTimeStep", "-FPS=30", "-ContentionMap=greybox_01", "-ContentionScenario=slice", "-ContentionSeed=1",
    "-ContentionAI=0,1", "-ContentionNoFog")

$held = $false
$deadline = (Get-Date).AddMinutes($LockWaitMinutes)
New-Item -ItemType Directory -Force (Split-Path $LockDir -Parent) | Out-Null
while (-not $held) {
    if (@(Get-Process -Name "UnrealEditor*" -ErrorAction SilentlyContinue).Count -eq 0) {
        try { New-Item -ItemType Directory -Path $LockDir -ErrorAction Stop | Out-Null; $held = $true; break } catch { }
    }
    if ((Get-Date) -gt $deadline) { throw "editor lock $LockDir not free after $LockWaitMinutes minutes" }
    Start-Sleep -Seconds 60
}
try {
    $run = Invoke-ContentionCapture -Out $Out -Name "cost" -Schedule $schedule -Seconds $seconds -GameArgs $gameArgs -MaxFps 0 `
        -Engine $Engine -LogPattern "Frame window|Battle tick|Error"
} finally {
    if ($held) { Remove-Item -LiteralPath $LockDir -Force -ErrorAction SilentlyContinue }
}

$gpu = @{}
foreach ($line in (Get-Content -LiteralPath $run.Log)) {
    if ($line -match 'Frame window (?<label>\S+): .*GPU mean (?<gpu>[\d.]+) ms') { $gpu[$Matches.label] = [double]$Matches.gpu }
}
$missing = @($labels | Where-Object { -not $gpu.ContainsKey($_) })
if ($missing.Count -gt 0) { throw "no Frame window line for $($missing -join ', ') (windows overlapped?); see $($run.Log)" }
$bad = @(Select-String -LiteralPath $run.Log -Pattern "Command not recognized" | ForEach-Object { $_.Line })
if ($bad.Count -gt 0) { throw "a scheduled command was not run: $($bad[0]); see $($run.Log)" }
function Get-Median([double[]]$v) {
    $s = $v | Sort-Object; $n = $s.Count
    if ($n % 2) { $s[[math]::Floor($n / 2)] } else { ($s[$n / 2 - 1] + $s[$n / 2]) / 2 }
}
$onMs = @($labels | Where-Object { $_ -like "on_*" } | ForEach-Object { $gpu[$_] })
$offMs = @($labels | Where-Object { $_ -like "off_*" } | ForEach-Object { $gpu[$_] })
$diff = @(for ($r = 1; $r -le $Rounds; $r++) { $gpu["on_$r"] - $gpu["off_$r"] })
Write-Host ("GPU mean ms: effects on {0:n2} (median of {1}), off {2:n2}, on - off {3:n2} (per round: {4})" -f (Get-Median $onMs), $Rounds,
    (Get-Median $offMs), (Get-Median $diff), (($diff | ForEach-Object { $_.ToString("n2") }) -join ", "))
