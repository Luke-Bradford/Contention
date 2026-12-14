# Inspect each authored distance mesh without moving the camera.
param([string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Field\Motor"
$trial="$work\Trial"
$dest="$work\Detail"
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge"
$bad=': Error:|LogMaterial: Warning|Failed to compile Material|LoadErrors: While trying to load package|FPackageName: Skipped package /Game/|LightRig: (ignoring|unknown key|the level lacks)'
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) { throw "Editor in use" }
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    if ((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $version) {
        throw "Select a compatible build before capturing"
    }
    python "$PSScriptRoot\motor_project.py" --mode Motor
    if ($LASTEXITCODE) { throw "Check vehicle project" }
    [void][IO.Directory]::CreateDirectory($dest)
    . "$trial\tools\unreal\ContentionCapture.ps1"
    $schedule=@("1=showhud","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
        "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0",
        "2=Contention.LightRig overcast pitch=-32 yaw=123 sky=7 angle=8 ev=11.45",
        "3=Contention.LookDev 0 0","3.5=Contention.CameraPreset off")
    $poses=[ordered]@{cab="6.3 5.1 2.05 -5 -142.12 54";high="6.7 5.8 9.6 -46.44 -147.93 45"}
    $t=5
    $names=@()
    foreach ($key in $poses.Keys) {
        $schedule+="$t=Contention.CameraMatch $($poses[$key])"
        $t+=1
        foreach ($i in 0,1,2,0) {
            $tag=$key+$i
            if ($names -contains $tag) { $tag+="repeat" }
            $schedule+="$t=r.ForceLOD $i"
            $path=("$dest\$tag.json").Replace("\","/")
            $schedule+="$($t+2.0)=Contention.CameraWrite $path"
            $schedule+="$($t+2.35)=Shot"
            $names+=$tag
            $t+=3
        }
    }
    Invoke-ContentionCapture -LookDev -Name Detail -Out $dest -Engine $Engine -Scalability 3 -LightPreset overcast -GameArgs @($off,"-NoTextureStreaming") -Schedule $schedule -ShotNames $names -Seconds ($t+2) -LogPattern "Battle view done|look-dev lineup|Error:" | Select-Object ExitCode,WallSeconds,PeakMemoryMB
    if (Select-String -LiteralPath "$dest\Detail.log" -Pattern $bad) { throw "Check Detail.log" }
    (Get-FileHash -LiteralPath "$trial\Content\Units\Vehicles\SM_adc_ltv_Hull.uasset").Hash | Set-Content "$dest\mesh.sha256"
    (Get-FileHash -LiteralPath "$trial\Binaries\Win64\UnrealEditor-Contention.dll").Hash | Set-Content "$dest\runtime.sha256"
    (Get-FileHash -LiteralPath "$PSCommandPath").Hash | Set-Content "$dest\script.sha256"
} finally {
    $lock.Delete($false)
}
