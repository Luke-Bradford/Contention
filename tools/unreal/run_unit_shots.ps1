# Look-dev shots of the unit models (#360): the M5 slice on map 01 (both sides at their start zones, fog off), then the
# plain demo skirmish for a firefight. Copies the screenshots to an output folder as <set>_<n>.png with the game logs.
# Usage (PowerShell tool, from the repo root):  & tools/unreal/run_unit_shots.ps1 -Out D:\build\360\after [-Set slice|fight|both]
#   [-Extra "-arg"]   (-Extra: more game arguments, one array element each; a local developer tool)
# slice views (game seconds; the first ~45 s are shader preparation; 5 s after each camera move so it settles):
#   1 ADC vehicles and squads, reference framing (100 m, 45 degrees)   2 the same from the RTS preset (150 m)
#   3 EDP vehicles and squads, reference framing                       4 the same from the RTS preset
#   5 ADC rifle squad close (~20 m)    6 ADC vehicles close (~25 m)    7 EDP rifle squad close    8 EDP vehicles close
#   9-11 (after #360 only) Contention.LookDev lineup: soldiers, ADC vehicles, EDP vehicles, each ~20 m
# fight views: the plain demo's infantry clash at ~41-47 s (reference framing twice, then ~30 m) and the summary line.
# -Set poses (#378, not part of "both"): the Contention.LookDev soldier lineup on map 01 in each combat clip
#   (Contention.LookDevPose), seen ~20 m wide (a long lens: the RTS camera keeps its height, fov 12), side tint off; two
#   shots per clip, 0.7 s apart: Idle Kneel KneelFire Prone ProneFire Crawl Walk Run Hit Dead from the front quarter, then
#   Prone ProneFire Crawl Dead (killed lying) Kneel side on.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("slice", "fight", "both", "poses")][string]$Set = "both",
    [string[]]$Extra = @(),
    [string]$At = "",      # replaces the set's -ContentionAt list (one set only), for quick look-dev framings
    [int]$Seconds = 0,     # with -At: game seconds to run
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
$repo = (Resolve-Path "$PSScriptRoot\..\..").Path
$shots = Join-Path $repo "Saved\Screenshots\WindowsEditor"
New-Item -ItemType Directory -Force $Out | Out-Null

function Invoke-Run([string]$Name, [string[]]$RunArgs, [string]$At, [int]$Seconds) {
    $start = Get-Date
    $gameArgs = @("$repo\Contention.uproject", "/Game/Maps/Battle", "-game", "-windowed", "-ResX=1920", "-ResY=1080",
        "-ContentionBattle", "-ContentionSeconds=$Seconds", "-ContentionAt=`"$At`"", "-log") + $RunArgs + $Extra
    $game = Start-Process -PassThru -FilePath "$Engine\Engine\Binaries\Win64\UnrealEditor.exe" -ArgumentList $gameArgs
    $game.WaitForExit()
    $i = 1
    Get-ChildItem $shots -Filter *.png -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -gt $start } |
        Sort-Object LastWriteTime | ForEach-Object { Copy-Item $_.FullName (Join-Path $Out "$($Name)_$i.png"); $i++ }
    Copy-Item (Join-Path $repo "Saved\Logs\Contention.log") (Join-Path $Out "$Name.log")
    Select-String -Path (Join-Path $Out "$Name.log") -Pattern "fps|hash|drawn with|Error" | Select-Object -Last 20 |
        ForEach-Object { $_.Line }
    Write-Output "$Name shots: $($i - 1) -> $Out"
}

if ($At -ne "") {
    $runArgs = if ($Set -eq "fight") { @("-ContentionMap=plain") } else { @("-ContentionScenario=slice", "-ContentionNoFog") }
    Invoke-Run "custom" $runArgs $At ($(if ($Seconds -gt 0) { $Seconds } else { 60 }))
    exit 0
}
if ($Set -eq "poses") {
    $list = @("45=Contention.LookDev 420 150", "45.5=Contention.SoldierTint 0", "46=Contention.CameraLook 424.5 150 -60",
        "46.5=Contention.CameraHeight 4", "47=Contention.CameraPitch -12", "47.5=fov 12")
    $t = 50
    $views = @(
        @("-60", @("Idle", "Kneel", "KneelFire", "Prone", "ProneFire", "Crawl", "Walk", "Run", "Hit", "Dead")),
        @("-25", @("Prone", "ProneFire", "Crawl", "Dead", "Kneel"))
    )
    foreach ($v in $views) {
        $list += "$($t - 0.5)=Contention.CameraLook 424.5 150 $($v[0])"
        foreach ($p in $v[1]) {
            $list += @("$t=Contention.LookDevPose $p", "$($t + 2.6)=Shot showui", "$($t + 3.3)=Shot showui")
            $t += 4
        }
    }
    Invoke-Run "poses" @("-ContentionScenario=slice", "-ContentionNoFog") ($list -join ";") ($t + 2)
    exit 0
}
if ($Set -ne "fight") {
    $at = @(
        "44=Contention.CameraLook 512 80 -90", "44.5=Contention.CameraPreset ref100", "50=Shot showui",
        "51=Contention.CameraPreset rts150", "56=Shot showui",
        "57=Contention.CameraLook 512 950 90", "57.5=Contention.CameraPreset ref100", "63=Shot showui",
        "64=Contention.CameraPreset rts150", "69=Shot showui",
        "70=Contention.CameraPreset off", "70.5=Contention.CameraLook 400 62 -90", "71=Contention.CameraHeight 12",
        "71.5=Contention.CameraPitch -40", "77=Shot showui",
        "78=Contention.CameraLook 512 80 -90", "78.5=Contention.CameraHeight 16", "84=Shot showui",
        "85=Contention.CameraLook 300 962 90", "85.5=Contention.CameraHeight 12", "91=Shot showui",
        "92=Contention.CameraLook 512 940 90", "92.5=Contention.CameraHeight 16", "98=Shot showui",
        "99=Contention.LookDev 420 150", "99.5=Contention.CameraLook 425 150 -90", "100=Contention.CameraHeight 10",
        "100.5=Contention.CameraPitch -30", "106=Shot showui",
        "107=Contention.CameraLook 438 160 -90", "107.5=Contention.CameraHeight 14", "113=Shot showui",
        "114=Contention.CameraLook 438 174 -90", "120=Shot showui"
    ) -join ";"
    Invoke-Run "slice" @("-ContentionScenario=slice", "-ContentionNoFog") $at 123
}
if ($Set -ne "slice") {
    $at = @(
        "34=Contention.CameraLook 0 60 -90", "34.5=Contention.CameraPreset ref100", "41=Shot showui", "42.5=Shot showui",
        "43=Contention.CameraPreset off", "43.5=Contention.CameraHeight 30", "44=Contention.CameraPitch -35",
        "47=Shot showui"
    ) -join ";"
    Invoke-Run "fight" @("-ContentionMap=plain") $at 50
}
