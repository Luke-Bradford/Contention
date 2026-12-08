# Runs the battle map in -game, takes the standard set of look screenshots, and copies them to an output folder.
# Usage (from the repo root):  pwsh tools/unreal/run_shots.ps1 -Out D:\build\222\before [-Extra "-ContentionOverlay=cells"]
# (-Extra is extra game arguments, one array element each; this is a local developer tool.)
# Screenshots land in Saved/Screenshots/WindowsEditor first; only the ones newer than the launch are copied, in order,
# as shot_<n>.png. The game's log is copied as game.log (look for "fps" on the summary line and the hash lines).
# The views (seconds of game time; the first ~45 s are shader preparation):
#   1 default camera (tactical, the player's forces)   2 village from the south, 120 m
#   3 low-angle horizon up the road (12 m, pitch -5)  4 farm, 90 m
#   5 edge of the north-west wood, 40 m                6 stat unit over the village (frame and GPU ms)
#   7 reference framing over the village (#269: Contention.CameraPreset ref100, 100 m at 45 degrees)
#   8 reference framing where the farm track crosses the west hedge (ruts, gateway, verges, stubble)
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [string[]]$Extra = @(),
    [int]$Seconds = 92,  # 82 s before #269 added shots 7 and 8 (5 s each)
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
$repo = (Resolve-Path "$PSScriptRoot\..\..").Path
$at = @(
    "50=Shot showui",
    "51=Contention.CameraLook 512 430 -90", "51.5=Contention.CameraHeight 120", "55=Shot showui",
    "56=Contention.CameraLook 512 410 -90", "56.5=Contention.CameraHeight 12", "57=Contention.CameraPitch -5",
    "60=Shot showui",
    "61=Contention.CameraPitch off", "61.5=Contention.CameraLook 206 360 -60", "62=Contention.CameraHeight 90",
    "65=Shot showui",
    "66=Contention.CameraLook 200 690 -20", "66.5=Contention.CameraHeight 40", "70=Shot showui",
    "71=Contention.CameraLook 512 470 -90", "71.5=Contention.CameraHeight 90", "72=stat unit", "76=Shot showui",
    "77=stat unit", "77.5=Contention.CameraLook 512 500 -90", "78=Contention.CameraPreset ref100", "82=Shot showui",
    "83=Contention.CameraLook 300 425 -90", "83.5=Contention.CameraPreset ref100", "88=Shot showui"
) -join ";"
New-Item -ItemType Directory -Force $Out | Out-Null
$shots = Join-Path $repo "Saved\Screenshots\WindowsEditor"
$start = Get-Date
$gameArgs = @("$repo\Contention.uproject", "/Game/Maps/Battle", "-game", "-windowed", "-ResX=1920", "-ResY=1080",
    "-ContentionBattle", "-ContentionSeconds=$Seconds", "-ContentionAt=`"$at`"", "-log") + $Extra
# Wait for the game itself only: -Wait would also wait for helper processes it leaves running (shader workers).
$game = Start-Process -PassThru -FilePath "$Engine\Engine\Binaries\Win64\UnrealEditor.exe" -ArgumentList $gameArgs
$game.WaitForExit()
$i = 1
Get-ChildItem $shots -Filter *.png -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -gt $start } |
    Sort-Object LastWriteTime | ForEach-Object { Copy-Item $_.FullName (Join-Path $Out "shot_$i.png"); $i++ }
Copy-Item (Join-Path $repo "Saved\Logs\Contention.log") (Join-Path $Out "game.log")
Select-String -Path (Join-Path $Out "game.log") -Pattern "fps|hash|Map view|Dressing|Error" | Select-Object -Last 25 |
    ForEach-Object { $_.Line }
Write-Output "shots copied: $($i - 1) -> $Out"
