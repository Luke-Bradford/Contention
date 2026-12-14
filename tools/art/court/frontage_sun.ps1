# Low sun and a repeated game camera at the corner, with three separate private projects.
param([ValidateSet("Control","Frontage","Distance")][string]$Mode,[string]$Engine="D:\UE\5.8")
if (!$Mode) { throw "Choose Control, Frontage or Distance" }
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Field\Frontage\Distance"
$trial=switch ($Mode) {
    "Control"  { "$root\Saved\Court\Field\Bloom\Trial" }
    "Frontage" { "$root\Saved\Court\Field\Frontage\Trial" }
    "Distance" { "$work\Trial" }
}
$dest="$work\Sun\$Mode"
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge"
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
$bad=': Error:|LogMaterial: Warning|Failed to compile Material|LoadErrors: While trying to load package|FPackageName: Skipped package /Game/|LightRig: (ignoring|unknown key|the level lacks)'
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) { throw "Editor in use" }
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    if ((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $version) {
        throw "Select matching runtime"
    }
    python "$PSScriptRoot\frontage_far_check.py"
    if ($LASTEXITCODE) {throw "Check isolated project"}
    [void][IO.Directory]::CreateDirectory($dest)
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
    $poses=[ordered]@{
        game90Sun="538 530 36"; game40Sun="538 530 36"; game150Sun="538 530 36"
        game90CarSun="535 472 36"; game40CarSun="535 472 36"; game150CarSun="535 472 36"
        game90ReturnSun="538 530 36"
    }
    $schedule+="5=Contention.LightRig $($day.sun) $($day.Village.sun)"
    $t=8
    foreach ($key in $poses.Keys) {
        if ($key -notmatch '^game(\d+)') { throw "Unknown viewpoint $key" }
        $schedule+="$t=Contention.CameraGame $($Matches[1])"
        $schedule+="$($t+0.35)=Contention.CameraLook $($poses[$key])"
        $t+=1.5
        $write=("$dest\$key.json").Replace("\","/")
        $schedule+="$($t+2.0)=Contention.CameraWrite $write"
        $schedule+="$($t+2.35)=Shot"
        $t+=3
    }
    $run=Invoke-ContentionCapture -Name $Mode -Out $dest -Engine $Engine -Scalability 2 -LightPreset overcast -GameArgs @($off,"-ContentionScenario=slice","-ContentionNoFog","-NoTextureStreaming") -Schedule $schedule -ShotNames @($poses.Keys) -Seconds ([int]$t+2) -LogPattern "Battle view done|Map view: props|Error:"
    if ($run.ExitCode -or (Select-String -LiteralPath "$dest\$Mode.log" -Pattern $bad)) {throw "Check $Mode.log"}
    $hashes | ConvertTo-Json | Set-Content -Encoding ascii "$dest\files.json"
    (Get-FileHash -LiteralPath "$PSCommandPath").Hash | Set-Content "$dest\script.sha256"
    $run | Select-Object ExitCode,WallSeconds,PeakMemoryMB
} finally {
    $lock.Delete($false)
}
