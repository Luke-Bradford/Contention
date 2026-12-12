# Grey-card ratio of the #705 light rigs: ground the sun reaches against ground it cannot reach, both under the same open sky.
# Two 0.18 grey cards (Contention.Cards): A on open ground, B on ground a 6 m x 8 m shade board hides from the sun (the board stands
# 6 m / tan(sun elevation) up-sun of it), the sky otherwise open. One overhead HDR dump per rig (`HighResShot 1 0 0 0 0 0 1 1`,
# uncompressed EXR); cards are found by their base colour; see meter_cards.py. The board takes a share of B's sky (about a tenth);
# that is how a building's shadow behaves too. Tried and dropped: switching the sun off to read the sky alone (a frozen sky capture
# is black), and a 10 m x 14 m board (it measured its own share of the sky: ratio 1.75 whatever the sun did).
# Targets (REVIEW.md section 4): overcast 1.1-1.5 : 1, low sun 2.5-4 : 1.
# Usage: & tools/unreal/run_705_meter.ps1 -Out D:\Contention\work\705\meter [-Variants "overcast sky=3","lowsun"]
param([Parameter(Mandatory = $true)][string]$Out, [string[]]$Extra = @(), [string]$Engine = "D:\UE\5.8",
      [string]$A = "430 485", [string]$B = "452 485", [switch]$Level,
      [string[]]$Variants = @("overcast", "lowsun"))   # each: a Contention.LightRig argument string, e.g. "overcast sky=4 sun=800"
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$repo = (Resolve-Path "$PSScriptRoot\..\..").Path
$shots = "$repo\Saved\Screenshots\WindowsEditor"
$names = @($Variants | ForEach-Object { ($_ -replace "[^A-Za-z0-9=.]+", "_") })
if (@($names | Select-Object -Unique).Count -ne $names.Count) { throw "variants map to the same output name: $($names -join ', ')" }
$s = @("2=showhud", "50=Contention.CameraLook 441 485 -90", "50.2=Contention.CameraHeight 45", "50.4=Contention.CameraPitch -89", "50.6=r.SaveEXR.CompressionQuality 0")
$t = 51.0
foreach ($v in $Variants) {
    $s += "$t=$(if ($Level) { "Contention.LookSun $v" } else { "Contention.LightRig $v" })"
    $s += "$($t + 1)=Contention.Cards $A $B"
    $s += "$($t + 10)=HighResShot 1 0 0 0 0 0 1 1"
    $t += 14.0
}
$stamp = Get-Date
# HighResShot is not a "Shot" entry, so the launcher's count check complains about stills it did not schedule; the dumps are
# collected from the screenshot folder instead.
try { $null = Invoke-ContentionCapture -Out $Out -Name "meter" -Schedule $s -Seconds ([int]($t + 4)) -GameArgs $Extra -LogPattern "Cards|LightRig|Error:" -Engine $Engine *> $null } catch { }
$dumps = @(Get-ChildItem $shots -Filter "HighresScreenshot*_PreTonemapHDRColor.exr" | Where-Object { $_.LastWriteTime -ge $stamp } | Sort-Object LastWriteTime)
if ($dumps.Count -ne $Variants.Count) { throw "expected $($Variants.Count) HDR dumps, found $($dumps.Count)" }
New-Item -ItemType Directory -Force $Out | Out-Null
for ($i = 0; $i -lt $dumps.Count; $i++) {
    $base = $dumps[$i].Name -replace "_PreTonemapHDRColor.exr", ""
    $tag = $names[$i]
    Copy-Item "$shots\${base}_PreTonemapHDRColor.exr" "$Out\${tag}_pre.exr"
    Copy-Item "$shots\${base}_BaseColor.exr" "$Out\${tag}_base.exr"
    Copy-Item "$shots\$base.png" "$Out\$tag.png" -ErrorAction SilentlyContinue
}
python "$PSScriptRoot\meter_cards.py" $Out @($names)
Get-ChildItem $shots -Filter "HighresScreenshot*" | Where-Object { $_.LastWriteTime -ge $stamp } | Remove-Item -ErrorAction SilentlyContinue
