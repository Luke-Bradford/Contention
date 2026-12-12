# Buffer views of the #705 after frames: for each named view and preset, one `HighResShot 1 0 0 0 0 0 1 1` (uncompressed EXR of every
# buffer visualisation target) and, from it, a sheet beauty | base colour | roughness | world normal (buffer_<view>_<preset>.jpg), plus
# roughness percentiles (p5 / p50 / p95) over a wall crop and a roof crop of the frame (roughness_<view>_<preset>.txt).
# Views: house2_obl, church_obl (as run_705_shots.ps1). Uses the #705 rigs. Usage: & tools/unreal/run_705_buffers.ps1 -Out D:\Contention\work\705\buffers
param([Parameter(Mandatory = $true)][string]$Out, [string[]]$Extra = @(), [string]$Engine = "D:\UE\5.8")
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$repo = (Resolve-Path "$PSScriptRoot\..\..").Path
$shots = "$repo\Saved\Screenshots\WindowsEditor"
$views = [ordered]@{ house2_obl = @("494 490 160", 6, -20); church_obl = @("470 524 -35", 12, -14) }
$s = @("2=showhud", "50=r.SaveEXR.CompressionQuality 0")
$t = 51.0
$names = @()
foreach ($preset in @("overcast", "lowsun")) {
    $s += "$t=Contention.LightRig $preset"
    $t += 7.0
    foreach ($v in $views.Keys) {
        $c = $views[$v]
        $s += "$t=Contention.CameraLook $($c[0])"
        $s += "$($t + 0.2)=Contention.CameraHeight $($c[1])"
        $s += "$($t + 0.4)=Contention.CameraPitch $($c[2])"
        $t += 3.0
        $s += "$t=HighResShot 1 0 0 0 0 0 1 1"
        $names += "${v}_$preset"
        $t += 2.0
    }
    $t += 1.0
}
$stamp = Get-Date
try { $null = Invoke-ContentionCapture -Out $Out -Name "buf" -Schedule $s -Seconds ([int]($t + 4)) -GameArgs $Extra -LogPattern "LightRig|Error:" -Engine $Engine *> $null } catch { }
$dumps = @(Get-ChildItem $shots -Filter "HighresScreenshot*_PreTonemapHDRColor.exr" | Where-Object { $_.LastWriteTime -ge $stamp } | Sort-Object LastWriteTime)
if ($dumps.Count -ne $names.Count) { throw "expected $($names.Count) dumps, found $($dumps.Count)" }
New-Item -ItemType Directory -Force $Out | Out-Null
for ($i = 0; $i -lt $dumps.Count; $i++) {
    $base = $dumps[$i].Name -replace "_PreTonemapHDRColor.exr", ""
    foreach ($b in @("BaseColor", "Roughness", "WorldNormal")) { Copy-Item "$shots\${base}_$b.exr" "$Out\$($names[$i])_$b.exr" }
    Copy-Item "$shots\$base.png" "$Out\$($names[$i])_beauty.png"
}
python "$PSScriptRoot\buffer_sheets.py" $Out @($names)
Get-ChildItem $shots -Filter "HighresScreenshot*" | Where-Object { $_.LastWriteTime -ge $stamp } | Remove-Item -ErrorAction SilentlyContinue
