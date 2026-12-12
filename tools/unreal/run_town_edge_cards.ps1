# Grey-card metering of the TownEdge light (#748): three sets of six 2 m cards (0.18 and 0.80, facing up / the sun / away from it), each metered from the
# side it faces, one scene-linear HDR dump (HighResShot, uncompressed EXR: pre-tonemap colour, base colour, world normal) per view, then
# town_edge_cards.py reads them into cards.txt. The cards exist only for this run (Contention.LightCards), so look captures never show them.
# Same quiet launcher as every capture (#461): off-screen, below-normal priority, High tier. The rig is the scene's (town_edge_rig.py); -Rig replaces it for a tuning run.
# Usage: & tools/unreal/run_town_edge_cards.ps1 -Out D:\Contention\work\748\cards_before [-Rig "Contention.LightRig lowsun ..."] [-Label "sky 1"]
param([Parameter(Mandatory = $true)][string]$Out, [string]$Rig = "", [string]$Label = "", [int]$Scalability = 2, [string]$Engine = "D:\UE\5.8")
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$repo = (Resolve-Path "$PSScriptRoot\..\..").Path
$shots = "$repo\Saved\Screenshots\WindowsEditor"
$rig = if ($Rig -ne "") { $Rig } else { (python "$PSScriptRoot\town_edge_rig.py") }
if ($LASTEXITCODE -ne 0 -or $rig -notmatch '^Contention\.LightRig lowsun ') { throw "town_edge_rig.py gave no rig line (exit $LASTEXITCODE): '$rig'" }
$plan = @(python "$PSScriptRoot\town_edge_cards.py" schedule)
$s = @("1.0=$rig", "2=showhud", "3=r.SaveEXR.CompressionQuality 0")
$t = 3.5
$names = @()
foreach ($line in $plan) {
    $name, $cmds = $line -split "\|", 2
    foreach ($c in ($cmds -split ";")) { $s += "$t=$c" }
    if ($name -eq "cards") { $t += 2.0; continue }
    $s += "$($t + 4.0)=HighResShot 1 0 0 0 0 0 1 1"
    $names += $name
    $t += 7.0
}
$stamp = Get-Date
# HighResShot is not a "Shot" entry: the launcher's count check complains about stills it did not schedule, so its error is expected here.
try { $null = Invoke-ContentionCapture -Out $Out -Name "cards" -Schedule $s -Seconds ([int]($t + 3)) -Level TownEdge -Scalability $Scalability -LogPattern "LightRig|LightCards|CameraMatch|Error:" -Engine $Engine *> $null } catch { }
$dumps = @(Get-ChildItem $shots -Filter "HighresScreenshot*_PreTonemapHDRColor.exr" | Where-Object { $_.LastWriteTime -ge $stamp } | Sort-Object LastWriteTime)
if ($dumps.Count -ne $names.Count) { throw "expected $($names.Count) HDR dumps, found $($dumps.Count)" }
New-Item -ItemType Directory -Force $Out | Out-Null
for ($i = 0; $i -lt $dumps.Count; $i++) {
    $base = $dumps[$i].Name -replace "_PreTonemapHDRColor.exr", ""
    Copy-Item "$shots\${base}_PreTonemapHDRColor.exr" "$Out\$($names[$i])_pre.exr"
    Copy-Item "$shots\${base}_BaseColor.exr" "$Out\$($names[$i])_base.exr"
    Copy-Item "$shots\${base}_WorldNormal.exr" "$Out\$($names[$i])_normal.exr"
    Copy-Item "$shots\$base.png" "$Out\$($names[$i]).png" -ErrorAction SilentlyContinue
}
Get-ChildItem $shots -Filter "HighresScreenshot*" | Where-Object { $_.LastWriteTime -ge $stamp } | Remove-Item -ErrorAction SilentlyContinue
Set-Content "$Out\rig.txt" $rig
$text = @(python "$PSScriptRoot\town_edge_cards.py" measure $Out --out "$Out\cards.txt" --label "[$Label] $rig")
$text
