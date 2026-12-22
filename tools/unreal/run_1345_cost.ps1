# The GPU cost of HE bursts at the 40 m game camera (#1345): one 120 mm round, and four at once.
#
#   & tools/unreal/run_1345_cost.ps1 -Out D:\Contention\work\1345\cost_after [-Rounds 5]
#
# greybox_01, the slice scenario with no AI, fog off: nothing else happens. Fixed 1/30 s step, no frame cap, 1920x1080. The blasts are
# Contention.FxImpact (the drawing only, no sim round: no crater, nobody hit), on the open ground at (488, 446), the four within 12 m.
# Per round three frame windows (Contention.FrameWindow, 0.5 s of wall time): quiet, one round, four rounds; the last two open on the
# frame of the blast. 15 game seconds pass after each blast, so the next window starts with its smoke gone.
#
# Prints, as medians over the rounds, each window's mean and p95 GPU frame (p95 of so few frames is about its second worst: the peak) and
# what the blasts add to the quiet window of the same round. To compare
# two builds run it on both. The editor lock (CLAUDE.md, shared machine) is taken for the run as run_film.ps1 takes it.
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateRange(1, 9)][int]$Rounds = 5,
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

$inv = [cultureinfo]::InvariantCulture
function Format-Seconds([double]$v) { $v.ToString("0.0#", $inv) }
$kinds = @("quiet", "one", "four")
# The first blast of a run loads and compiles what it draws: one unmeasured pair first.
$schedule = @("0.5=showhud", "10=Contention.CameraLook 488 446", "10.5=Contention.CameraGame 40",
    "14=Contention.FxImpact mortar_120_guided 488 446", "14=Contention.FxImpact mortar_120_guided 494 440")
$t = 40.0
for ($r = 1; $r -le $Rounds; $r++) {
    $schedule += "$(Format-Seconds $t)=Contention.FrameWindow 0.5 quiet_$r"
    foreach ($kind in "one", "four") {
        $t += 5
        $points = if ($kind -eq "one") { @("488 446") } else { @("482 440", "494 440", "482 452", "494 452") }
        foreach ($p in $points) { $schedule += "$(Format-Seconds $t)=Contention.FxImpact mortar_120_guided $p" }
        $schedule += "$(Format-Seconds $t)=Contention.FrameWindow 0.5 $($kind)_$r"
        $t += 15
    }
}
$gameArgs = @("-UseFixedTimeStep", "-FPS=30", "-ContentionMap=greybox_01", "-ContentionScenario=slice", "-ContentionSeed=1",
    "-ContentionNoAI", "-ContentionNoFog")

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
    $run = Invoke-ContentionCapture -Out $Out -Name "cost" -Schedule $schedule -Seconds ([int]$t + 3) -GameArgs $gameArgs -MaxFps 0 `
        -Engine $Engine -LogPattern "Frame window|Error"
} finally {
    if ($held) { Remove-Item -LiteralPath $LockDir -Force -ErrorAction SilentlyContinue }
}

$mean = @{}; $peak = @{}
foreach ($line in (Get-Content -LiteralPath $run.Log)) {
    if ($line -match 'Frame window (?<label>\w+): .*GPU mean (?<mean>[\d.]+) ms, p95 (?<p95>[\d.]+) ms') {
        $mean[$Matches.label] = [double]::Parse($Matches.mean, $inv)
        $peak[$Matches.label] = [double]::Parse($Matches.p95, $inv)
    }
}
$missing = @(foreach ($kind in $kinds) { foreach ($r in 1..$Rounds) { if (-not $mean.ContainsKey("$($kind)_$r")) { "$($kind)_$r" } } })
if ($missing.Count -gt 0) { throw "no Frame window line for $($missing -join ', ') (windows overlapped?); see $($run.Log)" }
$bad = @(Select-String -LiteralPath $run.Log -Pattern "Command not recognized" | ForEach-Object { $_.Line })
if ($bad.Count -gt 0) { throw "a scheduled command was not run: $($bad[0]); see $($run.Log)" }
function Get-Median([double[]]$v) {
    $s = @($v | Sort-Object); $n = $s.Count
    if ($n % 2) { $s[[math]::Floor($n / 2)] } else { ($s[$n / 2 - 1] + $s[$n / 2]) / 2 }
}
foreach ($kind in $kinds) {
    $means = @(1..$Rounds | ForEach-Object { $mean["$($kind)_$_"] })
    $peaks = @(1..$Rounds | ForEach-Object { $peak["$($kind)_$_"] })
    $added = @(1..$Rounds | ForEach-Object { $mean["$($kind)_$_"] - $mean["quiet_$_"] })
    $addedPeak = @(1..$Rounds | ForEach-Object { $peak["$($kind)_$_"] - $peak["quiet_$_"] })
    Write-Host ("{0,-5} GPU mean {1:n2} ms, p95 {2:n2} ms; over quiet: mean {3:n2} ms, p95 {4:n2} ms (medians of {5})" -f $kind,
        (Get-Median $means), (Get-Median $peaks), (Get-Median $added), (Get-Median $addedPeak), $Rounds)
}
