# Uncapped timings on the two validated village copies. No screenshots.
param([ValidateSet("Control","Timber")][string]$Mode="Timber",[string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Field\Picket"
$trial="$work\Timing\$Mode\Trial"
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge"
$dest="$work\Timing\$Mode"
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) { throw "Editor in use" }
    python "$PSScriptRoot\picket_clock.py" $Mode --full
    if ($LASTEXITCODE) { throw "Check the timing inputs" }
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    if ((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $version) {
        throw "Pin a matching build before capturing"
    }
    . "$trial\tools\unreal\ContentionCapture.ps1"
    [void][IO.Directory]::CreateDirectory($dest)
    $day=Get-Content "$PSScriptRoot\daylight.json" -Raw | ConvertFrom-Json
    $schedule=@("1=showhud","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
        "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0",
        "3=Contention.LightRig $($day.cloud) $($day.Village.cloud)")
    $poses=[ordered]@{game40="526 499 36"; game90="526 499 36"; game150="526 499 36"}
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
    $run=Invoke-ContentionCapture -Name $Mode -Out $dest -Engine $Engine -Scalability 2 -LightPreset overcast -GameArgs @($off,"-ContentionScenario=slice","-ContentionNoFog","-NoTextureStreaming") -Schedule $schedule -Seconds ($t+2) -MaxFps 0 -LogPattern "Battle view done|Error:"
    if ($run.ExitCode -or (Select-String -LiteralPath "$dest\$Mode.log" -Pattern ': Error:|LogMaterial: Warning|Failed to compile Material')) {throw "Check $Mode.log"}
    $run | Select-Object ExitCode,WallSeconds,PeakMemoryMB | ConvertTo-Json | Set-Content "$dest\result.json"
    (Get-FileHash "$PSCommandPath").Hash | Set-Content "$dest\script.sha256"
    python "$PSScriptRoot\picket_clock.py" $Mode --full
    if ($LASTEXITCODE) { throw "Check timing inputs after run" }
    (Get-FileHash "$work\$Mode\files.json").Hash | Set-Content "$dest\inputs.sha256"
    (Get-FileHash "$dest\runtime.json").Hash | Set-Content "$dest\runtime.sha256"
    if ($Mode -eq "Timber") {
        (Get-FileHash "$work\Timber\packages.json").Hash | Set-Content "$dest\packages.sha256"
    }
} finally {
    $lock.Delete($false)
}
