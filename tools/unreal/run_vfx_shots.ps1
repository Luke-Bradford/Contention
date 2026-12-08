# Combat effects check (#223): runs the map 01 battle (every squad advances on 512,520, as the `map 01 battle` reference
# run) and takes before/after screenshot pairs mid-firefight at the standard framings: each pair is taken half a second
# apart, first with the effects hidden (`Contention.Vfx 0`, the view as it was before #223), then shown (camera framing
# is not repeatable between runs, so both come from one run).
# Usage (from the repo root):  pwsh tools/unreal/run_vfx_shots.ps1 -Out D:\build\223\after [-Staged] [-Rounds 56,75]
#   [-Extra "-ContentionOverlay=shots"]   (call it with `&` from PowerShell to pass a list to -Rounds)
# Default: the camera follows the fighting (follow on to frame it, off a moment before each pair, so the pair shares one
# still framing and a moving camera does not smear it). On map 01 the fighting is heaviest at about 55-95 s and again
# at 200-220 s (the first ~45 s are shader preparation).
# -Staged instead stages one small fight where the camera can hold it (the reference battle spreads its fighting over
# the map): at 2 s an ADC guided mortar section spawns at (420, 150) (squad 14, after the demo's 0-13); at 30 s an ADC
# rifle squad and MG team (15, 16) and an EDP pair (17, 18) spawn 70 m apart in the open field south of the village,
# both north of the hedge at y 312 (which would block their sight); at 37 s the mortar fires a mission on the EDP squad
# and at 44 s the ADC rifle squad throws a smoke grenade 20 m ahead. The camera looks at the middle of the fight
# (445, 370) for every pair (the close one at the ADC squads, 440, 345); the default rounds become 38 and 58 (fire
# fight; mortar and smoke). A round takes 17.5 s: keep rounds at least that far apart.
# Screenshots land in Saved/Screenshots/WindowsEditor first; the ones newer than the launch are copied, in order, as
# shot_<n>.png, and the game log as game.log (the summary lines have the fps and the effect counts).
# Per round: pairs at 1 reference framing (Contention.CameraPreset ref100: 100 m at 45 degrees), 2 close (40 m),
# 3 tactical (rts150), 4 far (600 m, operational band); then 5 stat unit at ref100 (effects on).
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [string[]]$Extra = @(),
    [double[]]$Rounds = @(),
    [switch]$Staged,
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
$repo = (Resolve-Path "$PSScriptRoot\..\..").Path
if ($Rounds.Count -eq 0) { $Rounds = if ($Staged) { @(38, 58) } else { @(56, 75, 200) } }
$frame = if ($Staged) { "Contention.CameraLook 445 370 -90" } else { "Contention.CameraFollow 1" }
$hold = if ($Staged) { "Contention.CameraLook 445 370 -90" } else { "Contention.CameraFollow 0" }
$framings = @(
    @("Contention.CameraPreset ref100"),
    @("Contention.CameraPreset off", "Contention.CameraHeight 40"),
    @("Contention.CameraPreset rts150"),
    @("Contention.CameraPreset off", "Contention.CameraHeight 600")
)
$at = @()
if ($Staged) {
    $at += @("30=Contention.Order spawn adc_rifle_squad 0 430 335", "30.1=Contention.Order spawn adc_mg_team 0 460 330",
        "30.2=Contention.Order spawn edp_rifle_squad 1 430 405", "30.3=Contention.Order spawn edp_mg_team 1 462 410",
        "2.4=Contention.Order spawn adc_guided_mortar 0 420 150", "37=Contention.Order mission 14 440 408",
        "44=Contention.Order smoke 15 0 20")
}
foreach ($t in $Rounds) {
    foreach ($f in $framings) {
        $look = if ($Staged -and $f.Count -gt 1 -and $f[1] -eq "Contention.CameraHeight 40") { "Contention.CameraLook 440 345 -90" } else { $hold }
        $at += @("$t=$frame", "$t=$($f[0])")
        if ($f.Count -gt 1) { $at += "$($t + 0.5)=$($f[1])" }
        $at += @("$($t + 1.2)=$look", "$($t + 1.5)=Contention.Vfx 0", "$($t + 2)=Shot showui", "$($t + 2.5)=Contention.Vfx 1",
            "$($t + 3)=Shot showui")
        $t += 3.5
    }
    $at += @("$t=$frame", "$t=Contention.CameraPreset ref100", "$($t + 0.5)=stat unit", "$($t + 2.5)=Shot showui",
        "$($t + 3)=stat unit")
}
$seconds = [int](($Rounds | Measure-Object -Maximum).Maximum + 20)
$atText = $at -join ";"
New-Item -ItemType Directory -Force $Out | Out-Null
$shots = Join-Path $repo "Saved\Screenshots\WindowsEditor"
$start = Get-Date
$gameArgs = @("$repo\Contention.uproject", "/Game/Maps/Battle", "-game", "-windowed", "-ResX=1920", "-ResY=1080",
    "-ContentionBattle", "-ContentionAdvanceTo=512,520", "-ContentionSeconds=$seconds", "-ContentionAt=`"$atText`"",
    "-log") + $Extra
if (-not $Staged) { $gameArgs += "-ContentionFollow" }
# Wait for the game itself only: -Wait would also wait for helper processes it leaves running (shader workers).
$game = Start-Process -PassThru -FilePath "$Engine\Engine\Binaries\Win64\UnrealEditor.exe" -ArgumentList $gameArgs
$game.WaitForExit()
$i = 1
Get-ChildItem $shots -Filter *.png -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -gt $start } |
    Sort-Object LastWriteTime | ForEach-Object { Copy-Item $_.FullName (Join-Path $Out "shot_$i.png"); $i++ }
Copy-Item (Join-Path $repo "Saved\Logs\Contention.log") (Join-Path $Out "game.log")
Select-String -Path (Join-Path $Out "game.log") -Pattern "Battle view done|Combat effects|hash|LogMaterial|Error:" |
    Select-Object -Last 25 | ForEach-Object { $_.Line }
Write-Output "shots copied: $($i - 1) -> $Out"
