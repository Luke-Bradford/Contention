# Close-up screenshots of map 01's props (#307: vehicles, sheds, piles, bales, garden fences), for before/after checks.
# Usage (from the repo root):  & tools/unreal/run_prop_shots.ps1 -Out D:\build\307\after [-Extra "-ContentionOverlay=cells"]
# Screenshots land in Saved/Screenshots/WindowsEditor first; the ones newer than the launch are copied, in order, as
# prop_<n>.png, with the game log as game.log. The views (seconds of game time; the first ~45 s are shader preparation):
#   1 village, 100 m at 45 degrees (Contention.CameraPreset ref100)   2 farm yard: tractor, trailer, car, woodpiles
#   3 village street: bus shelter, burnt car, parked cars              4 west gardens: shed, fence, woodpile
#   5 hay bales in the south-west field                                6 east gardens: fences, shed, woodpile, car
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [string[]]$Extra = @(),
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
$repo = (Resolve-Path "$PSScriptRoot\..\..").Path
$at = @(
    "48=Contention.CameraLook 512 470 -90", "48.5=Contention.CameraPreset ref100", "52=Shot showui",
    "53=Contention.CameraLook 205 392 -60", "53.5=Contention.CameraHeight 40", "57=Shot showui",
    "58=Contention.CameraLook 512 462 -90", "58.5=Contention.CameraHeight 35", "62=Shot showui",
    "63=Contention.CameraLook 466 488 -45", "63.5=Contention.CameraHeight 30", "67=Shot showui",
    "68=Contention.CameraLook 362 236 -90", "68.5=Contention.CameraHeight 22", "72=Shot showui",
    "73=Contention.CameraLook 565 520 -90", "73.5=Contention.CameraHeight 60", "77=Shot showui"
) -join ";"
New-Item -ItemType Directory -Force $Out | Out-Null
$shots = Join-Path $repo "Saved\Screenshots\WindowsEditor"
$start = Get-Date
$gameArgs = @("$repo\Contention.uproject", "/Game/Maps/Battle", "-game", "-windowed", "-ResX=1920", "-ResY=1080",
    "-ContentionBattle", "-ContentionSeconds=80", "-ContentionAt=`"$at`"", "-log") + $Extra
# Wait for the game itself only: -Wait would also wait for helper processes it leaves running (shader workers).
$game = Start-Process -PassThru -FilePath "$Engine\Engine\Binaries\Win64\UnrealEditor.exe" -ArgumentList $gameArgs
$game.WaitForExit()
$i = 1
Get-ChildItem $shots -Filter *.png -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -gt $start } |
    Sort-Object LastWriteTime | ForEach-Object { Copy-Item $_.FullName (Join-Path $Out "prop_$i.png"); $i++ }
Copy-Item (Join-Path $repo "Saved\Logs\Contention.log") (Join-Path $Out "game.log")
Select-String -Path (Join-Path $Out "game.log") -Pattern "fps|hash|props|prop mesh|Error" | Select-Object -Last 25 |
    ForEach-Object { $_.Line }
Write-Output "shots copied: $($i - 1) -> $Out"
