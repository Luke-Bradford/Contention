# Only the intact house in the independent Timber copy. Match the six opening cameras.
param([string]$Engine="D:\UE\5.8")
$Mode="Timber"
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Field\Fall\Timber"
$trial="$work\Trial"
$dest="$work\$Mode"
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge"
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
$bad=': Error:|LogMaterial: Warning|Failed to compile Material|LoadErrors: While trying to load package|FPackageName: Skipped package /Game/|LightRig: (ignoring|unknown key|the level lacks)'
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) { throw "Editor in use" }
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    if ((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $version) {
        throw "Select matching runtime"
    }
    python "$PSScriptRoot\fall_timber.py" Reopen
    if ($LASTEXITCODE) {throw "Check Timber package"}
    if (-not (Select-String -Path "$work\Reopen.log" -SimpleMatch "Verified Timber Reopen")) {throw "Reopen Timber first"}
    $hashes=[ordered]@{}
    foreach ($file in @("Binaries/Win64/UnrealEditor-Contention.dll","Content/Maps/Battle.umap","Config/DefaultGame.ini",
           "data/maps/greybox_01/scenario_slice.json","data/maps/greybox_01/map.json","data/maps/greybox_01/dressing.json",
           "tools/unreal/ContentionCapture.ps1","Content/Environment/Buildings/Meshes/SM_village_house_5.uasset",
           "Content/Environment/Buildings/Meshes/SM_village_house_4.uasset")) {
        $hashes[$file]=(Get-FileHash -LiteralPath "$trial\$file").Hash.ToLowerInvariant()
    }
    . "$trial\tools\unreal\ContentionCapture.ps1"
    $day=Get-Content "$PSScriptRoot\daylight.json" -Raw | ConvertFrom-Json
    $schedule=@("1=showhud","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
        "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0",
        "2=Contention.LightRig $($day.cloud) $($day.Village.cloud)")
    $features=(Get-Content "$trial\data\maps\greybox_01\map.json" -Raw | ConvertFrom-Json).features
    $index=@($features | Where-Object type -eq "building" | Select-Object -ExpandProperty id).IndexOf("village_house_4")
    if ($index -ne 7) {throw "Verify the surveyed map index"}
    $poses=[ordered]@{
        game150="535 472 36"
        game90="535 472 36"
        game40="535 472 36"
        street="513.5 477.7 1.64 2 25.8 64"
        corner="519.65 483.95 6.43 -12.2 44.5 66"
        game40Sun="535 472 36"
    }
    $keys=@()
    $t=22
    $order=[ordered]@{whole=0}
    foreach ($stage in $order.Keys) {
        $schedule+="$t=Contention.BuildingState $index $($order[$stage])"
        $t+=3
        foreach ($view in $poses.Keys) {
            $key=$stage+"_"+$view
            if ($view -eq "game40Sun") {

                $schedule+="$t=Contention.LightRig $($day.sun) $($day.Village.sun)"
                $t+=2
            }
            if ($view -match '^game(\d+)') {
                $schedule+="$t=Contention.CameraGame $($Matches[1])"
                $schedule+="$($t+0.35)=Contention.CameraLook $($poses[$view])"
                $t+=1
            } else {
                $schedule+="$t=Contention.CameraMatch $($poses[$view])"
            }
            $keys+=$key
            $write=("$dest\$key.json").Replace("\","/")
            $schedule+="$($t+1.87)=Contention.CameraWrite $write"
            $schedule+="$($t+2.18)=Shot"
            $t+=3
            if ($view -eq "game40Sun") {
                $schedule+="$t=Contention.LightRig $($day.cloud) $($day.Village.cloud)"
                $t+=2
            }
        }
    }
    if ($keys.Count -ne 6) { throw "Check shot sequence" }
    $run=Invoke-ContentionCapture -Name $Mode -Out $dest -Engine $Engine -Scalability 2 -LightPreset overcast -GameArgs @($off,"-ContentionScenario=slice","-ContentionNoFog","-NoTextureStreaming") -Schedule $schedule -ShotNames $keys -Seconds ([int]$t+2) -LogPattern "Battle view done|Map view: props|Error:"
    if ($run.ExitCode -or (Select-String -LiteralPath "$dest\$Mode.log" -Pattern $bad)) {throw "Check $Mode.log"}
    $hashes | ConvertTo-Json | Set-Content -Encoding ascii "$dest\files.json"
    (Get-FileHash -LiteralPath "$PSCommandPath").Hash | Set-Content "$dest\script.sha256"
    $run | Select-Object ExitCode,WallSeconds,PeakMemoryMB
} finally {
    $lock.Delete($false)
}
