# Look-dev shots of the vehicle models (#379): the Contention.LookDev lineup (every slice vehicle per faction, plus the
# destroyed row when the build has one) at ~30 m, the reference framing (100 m) and the RTS preset (150 m), then close
# three-quarter views, then the real slice vehicles at their start zone. Copies the screenshots to an output folder as
# veh_<n>.png with the game log. Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_vehicle_shots.ps1 -Out D:\build\379\after [-Extra "-arg"]
# shots: 1 lineup ~30 m   2 lineup 100 m (ref100)   3 lineup 150 m (rts150)   4 ADC row close   5 EDP row close
#        6 wreck row close (blank before #379)      7 slice ADC start zone ref100   8 the same, rts150
#        9 ADC tank close side-on   10 the same after Contention.LookDevDrive 0.6 12 (wheels turned, gun up; #379 only)
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [string[]]$Extra = @(),
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
$repo = (Resolve-Path "$PSScriptRoot\..\..").Path
$shots = Join-Path $repo "Saved\Screenshots\WindowsEditor"
New-Item -ItemType Directory -Force $Out | Out-Null
# The lineup: soldiers at y 150, ADC vehicles at y 160, EDP at y 174, wrecks (if any) at y 188; x 420 to ~456.
$at = @(
    "44=Contention.LookDev 420 150", "45=Contention.CameraPreset off", "45.5=Contention.CameraLook 438 170 -75",
    "46=Contention.CameraHeight 30", "46.5=Contention.CameraPitch -40", "52=Shot showui",
    "53=Contention.CameraPreset ref100", "59=Shot showui",
    "60=Contention.CameraPreset rts150", "66=Shot showui",
    "67=Contention.CameraPreset off", "67.5=Contention.CameraLook 430 161 -60", "68=Contention.CameraHeight 9",
    "68.5=Contention.CameraPitch -22", "74=Shot showui",
    "75=Contention.CameraLook 430 175 -60", "81=Shot showui",
    "82=Contention.CameraLook 430 189 -60", "88=Shot showui",
    "89=Contention.CameraLook 512 80 -90", "89.5=Contention.CameraPreset ref100", "95=Shot showui",
    "96=Contention.CameraPreset rts150", "102=Shot showui",
    "103=Contention.CameraPreset off", "103.5=Contention.CameraLook 420 158 -88", "104=Contention.CameraHeight 7",
    "104.5=Contention.CameraPitch -12", "110=Shot showui", "111=Contention.LookDevDrive 0.6 12", "113=Shot showui"
) -join ";"
$start = Get-Date
$gameArgs = @("$repo\Contention.uproject", "/Game/Maps/Battle", "-game", "-windowed", "-ResX=1920", "-ResY=1080",
    "-ContentionBattle", "-ContentionScenario=slice", "-ContentionNoFog", "-ContentionSeconds=115",
    "-ContentionAt=`"$at`"", "-log") + $Extra
$game = Start-Process -PassThru -FilePath "$Engine\Engine\Binaries\Win64\UnrealEditor.exe" -ArgumentList $gameArgs
$game.WaitForExit()
$i = 1
Get-ChildItem $shots -Filter *.png -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -gt $start } |
    Sort-Object LastWriteTime | ForEach-Object { Copy-Item $_.FullName (Join-Path $Out "veh_$i.png"); $i++ }
Copy-Item (Join-Path $repo "Saved\Logs\Contention.log") (Join-Path $Out "veh.log")
Select-String -Path (Join-Path $Out "veh.log") -Pattern "fps|hash|drawn with|look-dev|Error" | Select-Object -Last 20 |
    ForEach-Object { $_.Line }
Write-Output "shots: $($i - 1) -> $Out"
