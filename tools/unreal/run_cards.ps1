# Grey-card metering on any level (#725): the #705 meter (run_705_meter.ps1) with the level and the card positions as parameters, and the
# result in cards.txt. Two 0.18 grey cards (Contention.Cards): A on open ground, B on ground a shade board hides from the sun, one overhead
# scene-linear dump (HighResShot, uncompressed EXR) per light preset; meter_cards.py finds the cards by their base colour in the base-colour
# buffer and reads their luminance from the pre-tonemap colour. The ratio A : B is the sun against the sky (targets, REVIEW.md section 4:
# overcast 1.1-1.5 : 1, low sun 2.5-4 : 1). The level needs the rig's actors (tools/unreal/scene_light.py ensure_lights) and open ground at the
# cards; cards sit 22 m apart (A west of the centre, B east), the camera looks straight down from 45 m.
# Usage: & tools/unreal/run_cards.ps1 -Out D:\Contention\work\725\cards [-Level LookDev|Street|<level>] [-Centre "0 0"] [-Presets overcast,lowsun] [-RigArgs "sun=100000 pitch=-28 yaw=165 ev=14.2"]
param([Parameter(Mandatory = $true)][string]$Out, [string]$Level = "LookDev", [string]$Centre = "0 0", [string[]]$Presets = @("overcast", "lowsun"),
      [string[]]$Extra = @(), [string]$RigArgs = "", [string]$Engine = "D:\UE\5.8")
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$repo = (Resolve-Path "$PSScriptRoot\..\..").Path
$shots = "$repo\Saved\Screenshots\WindowsEditor"
$cx, $cy = $Centre -split "\s+" | ForEach-Object { [double]$_ }
$a = "{0} {1}" -f ($cx - 11), $cy
$b = "{0} {1}" -f ($cx + 11), $cy
$s = @("2=showhud", "4=Contention.CameraLook $cx $cy -90", "4.2=Contention.CameraHeight 45", "4.4=Contention.CameraPitch -89", "4.6=r.SaveEXR.CompressionQuality 0")
$t = 5.0
foreach ($p in $Presets) {
    $s += "$t=Contention.LightRig $p $RigArgs"
    $s += "$($t + 1)=Contention.Cards $a $b"
    $s += "$($t + 10)=HighResShot 1 0 0 0 0 0 1 1"
    $t += 14.0
}
$stamp = Get-Date
# HighResShot is not a "Shot" entry: the launcher's count check complains about stills it did not schedule, so its error is expected here.
try { $null = Invoke-ContentionCapture -Out $Out -Name "cards" -Schedule $s -Seconds ([int]($t + 4)) -Level $Level -GameArgs $Extra -LogPattern "Cards|LightRig|Error:" -Engine $Engine *> $null } catch { }
$dumps = @(Get-ChildItem $shots -Filter "HighresScreenshot*_PreTonemapHDRColor.exr" | Where-Object { $_.LastWriteTime -ge $stamp } | Sort-Object LastWriteTime)
if ($dumps.Count -ne $Presets.Count) { throw "expected $($Presets.Count) HDR dumps, found $($dumps.Count)" }
New-Item -ItemType Directory -Force $Out | Out-Null
for ($i = 0; $i -lt $dumps.Count; $i++) {
    $base = $dumps[$i].Name -replace "_PreTonemapHDRColor.exr", ""
    Copy-Item "$shots\${base}_PreTonemapHDRColor.exr" "$Out\$($Presets[$i])_pre.exr"
    Copy-Item "$shots\${base}_BaseColor.exr" "$Out\$($Presets[$i])_base.exr"
    Copy-Item "$shots\$base.png" "$Out\$($Presets[$i]).png" -ErrorAction SilentlyContinue
}
$text = @("grey cards, level $Level, cards at ($a) and ($b), scene-linear (pre-tonemap) luminance", "") + @(python "$PSScriptRoot\meter_cards.py" $Out @($Presets))
$text | Set-Content "$Out\cards.txt"
$text
Get-ChildItem $shots -Filter "HighresScreenshot*" | Where-Object { $_.LastWriteTime -ge $stamp } | Remove-Item -ErrorAction SilentlyContinue
