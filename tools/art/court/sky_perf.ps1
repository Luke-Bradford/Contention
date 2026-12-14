# CameraWrite marks four frames spanning six seconds per settled view.
param([ValidateSet("Control","Blocks")][string]$Mode="Control",
      [string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Skyline"
$trial=if ($Mode -eq "Control") {"$root\Saved\Court\Daylight\Trial"} else {"$work\Trial"}
$dest="$work\Timing\$Mode"
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge"
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) { throw "Editor in use" }
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    if ((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $version -or
        (Get-FileHash "$trial\Content\Maps\BenchmarkCourtWorks.umap").Hash -ne (Get-Content "$work\$Mode\map.sha256") -or
        (Get-FileHash "$trial\Binaries\Win64\UnrealEditor-Contention.dll").Hash -ne (Get-Content "$work\$Mode\runtime.sha256")) {
        throw "Check map and binary before measuring"
    }
    . "$trial\tools\unreal\ContentionCapture.ps1"
    $settings=Get-Content "$PSScriptRoot\daylight.json" -Raw | ConvertFrom-Json
    $schedule=@("1=showhud","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
        "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0",
        "3=Contention.LightRig $($settings.cloud) $($settings.City.cloud)")
    $poses=[ordered]@{game40=$settings.City.poses.game40; gardens90="-13 43 -116"; district150="-7 36 -57"}
    $t=6
    foreach ($i in 1..3) {
        foreach ($key in $poses.Keys) {
            $height=$key -replace '\D',''
            $schedule+="$t=Contention.CameraGame $height"
            $schedule+="$($t+0.35)=Contention.CameraLook $($poses[$key])"
            foreach ($j in 0..3) {
                $file=("$dest\$($key)_$($i)_$j.json").Replace("\","/")
                $schedule+="$($t+3+2*$j)=Contention.CameraWrite $file"
            }
            $t+=10
        }
    }
    $run=Invoke-ContentionCapture -Name $Mode -Level BenchmarkCourtWorks -Out $dest -Engine $Engine -Scalability 3 -LightPreset overcast -GameArgs @($off,"-NoTextureStreaming") -Schedule $schedule -Seconds ($t+2) -MaxFps 0 -LogPattern "Battle view done|Error:"
    if ($run.ExitCode -or (Select-String -LiteralPath "$dest\$Mode.log" -Pattern ': Error:|LogMaterial: Warning|Failed to compile Material')) {throw "Check $Mode.log"}
    $run | Select-Object ExitCode,WallSeconds,PeakMemoryMB | ConvertTo-Json | Set-Content "$dest\result.json"
    (Get-FileHash "$PSCommandPath").Hash | Set-Content "$dest\script.sha256"
    foreach ($key in "map","runtime","settings") {
        Copy-Item "$work\$Mode\$key.sha256" "$dest\$key.sha256" -Force
    }
} finally {
    $lock.Delete($false)
}
