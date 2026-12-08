# Combat effects check (#223): runs the map 01 battle (every squad advances on 512,520, as the `map 01 battle` reference
# run) with the camera following the fighting, and takes screenshots mid-firefight at the standard framings.
# Usage (from the repo root):  pwsh tools/unreal/run_vfx_shots.ps1 -Out D:\build\223\after [-Extra "-ContentionOverlay=shots"]
# Screenshots land in Saved/Screenshots/WindowsEditor first; the ones newer than the launch are copied, in order, as
# shot_<n>.png, and the game log as game.log (the summary line has the fps and the effect counts).
# The views (seconds of game time; the first ~45 s are shader preparation, the first shots are fired at about 100 s):
#   per round: 1 reference framing (Contention.CameraPreset ref100: 100 m at 45 degrees)
#              2 close (40 m)      3 tactical (rts150)      4 far (600 m, operational band)      5 stat unit at ref100
# -Smoke also throws a smoke grenade from an ADC squad at the fighting (Contention.Smoke, if built) before the rounds.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [string[]]$Extra = @(),
    [int[]]$Rounds = @(110, 150, 190),
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
$repo = (Resolve-Path "$PSScriptRoot\..\..").Path
$at = @()
foreach ($t in $Rounds) {
    $at += @(
        "$t=Contention.CameraPreset ref100", "$($t + 4)=Shot showui",
        "$($t + 5)=Contention.CameraPreset off", "$($t + 5.5)=Contention.CameraHeight 40", "$($t + 9)=Shot showui",
        "$($t + 10)=Contention.CameraPreset rts150", "$($t + 14)=Shot showui",
        "$($t + 15)=Contention.CameraPreset off", "$($t + 15.5)=Contention.CameraHeight 600", "$($t + 19)=Shot showui",
        "$($t + 20)=Contention.CameraPreset ref100", "$($t + 20.5)=stat unit", "$($t + 24)=Shot showui", "$($t + 24.5)=stat unit"
    )
}
$seconds = ($Rounds | Measure-Object -Maximum).Maximum + 27
$atText = $at -join ";"
New-Item -ItemType Directory -Force $Out | Out-Null
$shots = Join-Path $repo "Saved\Screenshots\WindowsEditor"
$start = Get-Date
$gameArgs = @("$repo\Contention.uproject", "/Game/Maps/Battle", "-game", "-windowed", "-ResX=1920", "-ResY=1080",
    "-ContentionBattle", "-ContentionAdvanceTo=512,520", "-ContentionFollow", "-ContentionSeconds=$seconds",
    "-ContentionAt=`"$atText`"", "-log") + $Extra
# Wait for the game itself only: -Wait would also wait for helper processes it leaves running (shader workers).
$game = Start-Process -PassThru -FilePath "$Engine\Engine\Binaries\Win64\UnrealEditor.exe" -ArgumentList $gameArgs
$game.WaitForExit()
$i = 1
Get-ChildItem $shots -Filter *.png -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -gt $start } |
    Sort-Object LastWriteTime | ForEach-Object { Copy-Item $_.FullName (Join-Path $Out "shot_$i.png"); $i++ }
Copy-Item (Join-Path $repo "Saved\Logs\Contention.log") (Join-Path $Out "game.log")
Select-String -Path (Join-Path $Out "game.log") -Pattern "fps|hash|Combat effects|Error" | Select-Object -Last 25 |
    ForEach-Object { $_.Line }
Write-Output "shots copied: $($i - 1) -> $Out"
