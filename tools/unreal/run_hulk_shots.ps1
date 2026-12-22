# Vehicle hulks in the battle (#1337, docs/design/wrecks.md 9): a brewed-up tank burning, dying down and out as its hulk turns cold
# in the sim, and a knocked-out one never alight. Through the #461 launcher (off screen, low priority), the battle map at a fixed
# 1/30 s step, staged as run_kill_sequence_shots.ps1: -Tanks ADC MBTs at y 140 against as many EDP MBTs at -EnemyY (28 m apart from
# x 378). Take the editor lock first (CLAUDE.md, shared machine). Usage (PowerShell tool, repo root):
#   & tools/unreal/run_hulk_shots.ps1 -Out D:\Contention\work\1337\scan -Set scan
#   & tools/unreal/run_hulk_shots.ps1 -Out D:\Contention\work\1337\shots -Set shots -Brew "379,139,50.55" -Ko "434,141,59.25"
#
# (Those places are the default staging's, at #1337. With -EnemyY 90 no tank brewed up.)
#
# -Set scan: the fight without stills; prints the log's "Vehicle damage" (fate, place, tick: tick / 20 is the game second) and
#   "Hulk fire" lines. The fates are the sim's rolls; read them, then pass one of each as "x,y,seconds".
# -Set shots: stills from 40 m of the brew-up 15 s, 100 s, 165 s (half way through the fade), 176 s, 183 s (cold for 3 s) and
#   215 s after its death, and of the knocked-out tank 20 s, 45 s and 120 s after its own (the old look caught fire at 8 to 30 s).
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("scan", "shots")][string]$Set = "scan",
    [ValidateRange(1, 8)][int]$Tanks = 4,
    [ValidateRange(0, 1000)][int]$EnemyY = 100,
    [ValidatePattern('^([0-9.]+,[0-9.]+,[0-9.]+)?\z')][string]$Brew = "",
    [ValidatePattern('^([0-9.]+,[0-9.]+,[0-9.]+)?\z')][string]$Ko = "",
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

$inv = [cultureinfo]::InvariantCulture
$f = { param($t) $t.ToString("0.0##", $inv) }
$at = @("1=log LogContention Verbose", "46=showhud")
for ($i = 0; $i -lt $Tanks; $i++) {
    $x = 378 + $i * 28
    $at += "$(& $f (50 + $i * 0.1))=Contention.Order spawn adc_mbt 0 $x 140"
    $at += "$(& $f (50.5 + $i * 0.1))=Contention.Order spawn edp_mbt 1 $x $EnemyY"
}
$pattern = "Vehicle damage|Hulk fire|Combat effects|LogMaterial|Error:"
$step = @("-UseFixedTimeStep", "-FPS=30")
if ($Set -eq "scan") {
    $run = Invoke-ContentionCapture -Out $Out -Name "hulk" -Schedule $at -Seconds 100 -GameArgs $step -LogPattern $pattern -Engine $Engine
    Get-Content $run.Log | Select-String "Vehicle damage|Hulk fire" | ForEach-Object { $_.Line }
    return
}
if ($Brew -eq "" -or $Ko -eq "") { throw "-Set shots needs -Brew ""x,y,seconds"" and -Ko ""x,y,seconds"" (from -Set scan)" }
$views = @()
foreach ($v in @(@("brew", $Brew, @(15, 100, 165, 176, 183, 215)), @("ko", $Ko, @(20, 45, 120)))) {
    $x, $y, $t = $v[1] -split "," | ForEach-Object { [double]::Parse($_, $inv) }
    foreach ($after in $v[2]) { $views += [pscustomobject]@{ Name = "$($v[0])_$after"; X = $x; Y = $y; T = $t + $after } }
}
$views = @($views | Sort-Object T)
for ($i = 1; $i -lt $views.Count; $i++) {
    if ($views[$i].T - $views[$i - 1].T -lt 2) { throw "$($views[$i].Name) is under 2 s after $($views[$i - 1].Name): pick another tank" }
}
foreach ($s in $views) {
    $at += "$(& $f ($s.T - 1.8))=Contention.CameraLook $(& $f $s.X) $(& $f $s.Y) -90"
    $at += "$(& $f ($s.T - 1.5))=Contention.CameraGame 40"
    $at += "$(& $f $s.T)=Shot"
}
$run = Invoke-ContentionCapture -Out $Out -Name "hulk" -Schedule $at -ShotNames @($views | ForEach-Object Name) `
    -Seconds ([int][math]::Ceiling($views[-1].T) + 2) -GameArgs $step -LogPattern $pattern -Engine $Engine
Get-Content $run.Log | Select-String "Vehicle damage|Hulk fire" | ForEach-Object { $_.Line }
Write-Output "stills: $($run.Stills.Count)"
