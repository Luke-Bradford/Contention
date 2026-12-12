# Probe-sphere metering of the TownEdge light (#754): the 2 m grey sphere Contention.LightCards puts beside the first card place, seen from the sun side and from the
# other, one scene-linear HDR dump (HighResShot: pre-tonemap colour, base colour, world normal) per view, then town_edge_probe.py reads them into probe.txt: the light by
# the direction of the surface normal (where the sky's light comes from; what the ground bounces up). Same quiet launcher as every capture (#461).
# Usage: & tools/unreal/run_town_edge_probe.ps1 -Out D:\Contention\work\754\probe_A [-Rig "Contention.LightRig lowsun ..."] [-Label "arm A"]
param([Parameter(Mandatory = $true)][string]$Out, [string]$Rig = "", [string]$Label = "", [int]$Scalability = 2, [string]$Engine = "D:\UE\5.8")
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$repo = (Resolve-Path "$PSScriptRoot\..\..").Path
$shots = "$repo\Saved\Screenshots\WindowsEditor"
$rig = if ($Rig -ne "") { $Rig } else { (python "$PSScriptRoot\town_edge_rig.py") }
if ($rig -notmatch '^Contention\.LightRig lowsun ') { throw "no rig line: '$rig'" }
$flat = (python -c "import sys; sys.path.insert(0, r'$PSScriptRoot'); import town_edge_tables as T; print(' '.join(f'{x:g} {y:g}' for x, y in T.CARD_PLACES[:1]))")
$plan = @(python "$PSScriptRoot\town_edge_probe.py" schedule)
$s = @("1.0=$rig", "2=showhud", "3=r.SaveEXR.CompressionQuality 0", "3.5=Contention.LightCards $flat")
$t = 5.5
$names = @()
foreach ($line in $plan) {
    $name, $cmd = $line -split "\|", 2
    $s += "$t=$cmd"
    $s += "$($t + 4.0)=HighResShot 1 0 0 0 0 0 1 1"
    $names += $name
    $t += 7.0
}
$stamp = Get-Date
try { $null = Invoke-ContentionCapture -Out $Out -Name "probe" -Schedule $s -Seconds ([int]($t + 3)) -Level TownEdge -Scalability $Scalability -LogPattern "LightRig|LightCards|CameraMatch|Error:" -Engine $Engine *> $null } catch { }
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
$text = @(python "$PSScriptRoot\town_edge_probe.py" measure $Out --out "$Out\probe.txt" --label "[$Label]")
$text
