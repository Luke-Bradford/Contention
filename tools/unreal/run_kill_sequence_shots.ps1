# The vehicle kill sequence in the battle (#907 step 5): penetration and bounce on the hull face the sim's contact names, the
# penetration's smoke out of its hole, the brew-up's fireball, the crew bailing out of the hatches. Through the #461 launcher (off
# screen, low priority), the battle map at a fixed 1/60 s step, staged as run_wreck_kit_shots.ps1 -Set battle: -Tanks ADC MBTs at
# y 140 against as many EDP MBTs at -EnemyY (28 m apart from x 378). Usage (PowerShell tool, repo root):
#   & tools/unreal/run_kill_sequence_shots.ps1 -Out D:\Contention\work\907\step5\scan -Set scan
#   & tools/unreal/run_kill_sequence_shots.ps1 -Out D:\Contention\work\907\step5\h40 -Set shots -Height 40 `
#       -Shots "pen_flash@378,90,53.1", "brew_fireball@378,90,53.5"
#
# -Set scan: the fight with `log LogContention Verbose` and no stills; prints the log's "Armour hit" (bounce or penetration, where,
#   whether on the contact's hull face, game time), "Vehicle damage" (fate, place, tick), "Crew bail-out drawn" and the summary
#   lines. Nothing here picks a hit or a fate: they are the sim's rolls; read them, then frame the shots.
# -Set shots: one still per -Shots entry "name@x,y,t" (sim metres, game seconds), the game camera on (x, y) from -Height m, moved
#   there 1.4 s before; entries are sorted by time and need 1.45 s between them, so each move comes after the last still
#   (run twice to get more).
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("scan", "shots")][string]$Set = "scan",
    [ValidateRange(1, 8)][int]$Tanks = 4,
    [ValidateRange(0, 1000)][int]$EnemyY = 90,
    [ValidateSet(40, 150)][int]$Height = 40,
    [ValidatePattern('^[a-z0-9_]+@[0-9.]+,[0-9.]+,[0-9.]+\z')][string[]]$Shots = @(),
    [ValidateRange(52, 200)][int]$Seconds = 80,
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

$inv = [cultureinfo]::InvariantCulture
$f = { param($t) $t.ToString("0.0##", $inv) }
$spacing = 28; $west = 378; $ownY = 140
$at = @("1=log LogContention Verbose", "46=showhud")
for ($i = 0; $i -lt $Tanks; $i++) {
    $x = $west + $i * $spacing
    $at += "$(50 + $i * 0.1)=Contention.Order spawn adc_mbt 0 $x $ownY"
    $at += "$(50.5 + $i * 0.1)=Contention.Order spawn edp_mbt 1 $x $EnemyY"
}
$pattern = "Armour hit|Vehicle damage|Crew bail-out|Combat effects|Battle view done|LogMaterial|Error:"
if ($Set -eq "scan") {
    $run = Invoke-ContentionCapture -Out $Out -Name "ks" -Schedule $at -Seconds $Seconds -GameArgs @("-UseFixedTimeStep", "-FPS=60") `
        -LogPattern $pattern -Engine $Engine
    Get-Content $run.Log | Select-String "Armour hit|Vehicle damage|Crew bail-out|Crew bail-outs|Combat effects" | ForEach-Object { $_.Line }
    return
}
if ($Shots.Count -eq 0) { throw "-Set shots needs -Shots ""name@x,y,t"", ..." }
$list = $Shots | ForEach-Object {
    $name, $where = $_ -split "@"
    $x, $y, $t = $where -split "," | ForEach-Object { [double]::Parse($_, $inv) }
    if ($t -lt 51.5) { throw "$_ : a shot before 51.5 s moves the camera before the tanks spawn at 50 s" }
    [pscustomobject]@{ Name = $name; X = $x; Y = $y; T = $t }
} | Sort-Object T
for ($i = 1; $i -lt $list.Count; $i++) {
    if ($list[$i].T - $list[$i - 1].T -lt 1.45) { throw "$($list[$i].Name) is under 1.45 s after $($list[$i - 1].Name): split the run" }
}
foreach ($s in $list) {
    $at += "$(& $f ($s.T - 1.4))=Contention.CameraLook $($s.X) $($s.Y) -90"
    $at += "$(& $f ($s.T - 1.1))=Contention.CameraGame $Height"
    $at += "$(& $f $s.T)=Shot"
}
$views = @($list | ForEach-Object { "$($_.Name)_$Height" })
$last = ($list | Select-Object -Last 1).T
$run = Invoke-ContentionCapture -Out $Out -Name "ks$Height" -Schedule $at -ShotNames $views -Seconds ([int][math]::Ceiling($last) + 2) `
    -GameArgs @("-UseFixedTimeStep", "-FPS=60") -LogPattern $pattern -Engine $Engine
Write-Output "stills: $($run.Stills.Count) ($($views -join ', '))"
