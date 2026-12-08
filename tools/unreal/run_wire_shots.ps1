# Screenshots of map 01's power lines at the 100 m camera (#372: trees kept out of the wire spans, map01-dressing.md
# 2.6.1), for before/after checks.
# Usage (from the repo root):  & tools/unreal/run_wire_shots.ps1 -Out D:\build\372\after
# Screenshots land in Saved/Screenshots/WindowsEditor first; the ones newer than the launch are copied, in order, as
# wire_<n>.png, with the game log as game.log. The views (seconds of game time; the first ~45 s are shader preparation),
# each at 100 m and 45 degrees (Contention.CameraPreset ref100) looking north:
#   1 main_road south of the village (avenue + pole line)   2 main_road north of the village
#   3 the village street (service drops to the houses)        4 track_farm, middle   5 track_farm at the farmhouse
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [string[]]$Extra = @(),
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
$repo = (Resolve-Path "$PSScriptRoot\..\..").Path
$views = @("506 230", "518 800", "512 500", "330 470", "240 415")
$at = @()
$t = 48
foreach ($v in $views) {
    $at += @("$t=Contention.CameraLook $v -90", "$($t + 0.5)=Contention.CameraPreset ref100", "$($t + 4)=Shot showui")
    $t += 5
}
$atText = $at -join ";"
New-Item -ItemType Directory -Force $Out | Out-Null
$shots = Join-Path $repo "Saved\Screenshots\WindowsEditor"
$start = Get-Date
$gameArgs = @("$repo\Contention.uproject", "/Game/Maps/Battle", "-game", "-windowed", "-ResX=1920", "-ResY=1080",
    "-ContentionBattle", "-ContentionSeconds=$($t + 1)", "-ContentionAt=`"$atText`"", "-log") + $Extra
# Wait for the game itself only: -Wait would also wait for helper processes it leaves running (shader workers).
$game = Start-Process -PassThru -FilePath "$Engine\Engine\Binaries\Win64\UnrealEditor.exe" -ArgumentList $gameArgs
$game.WaitForExit()
$i = 1
Get-ChildItem $shots -Filter *.png -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -gt $start } |
    Sort-Object LastWriteTime | ForEach-Object { Copy-Item $_.FullName (Join-Path $Out "wire_$i.png"); $i++ }
Copy-Item (Join-Path $repo "Saved\Logs\Contention.log") (Join-Path $Out "game.log")
Select-String -Path (Join-Path $Out "game.log") -Pattern "fps|wire|dressing \d+ objects|Error" | Select-Object -Last 25 |
    ForEach-Object { $_.Line }
Write-Output "shots copied: $($i - 1) -> $Out"
