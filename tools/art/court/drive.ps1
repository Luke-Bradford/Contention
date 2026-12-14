# Capture one clean starting field using the built presentation and player controls.
param([Parameter(Mandatory)][ValidateSet("Original","Current")][string]$Mode,[string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Field\Drive"
$trial="$work\$Mode\Trial"
$dest="$work\Stills\$Mode"
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge"
[void][IO.Directory]::CreateDirectory($dest)
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) { throw "Editor in use" }
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    if ((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $version) {
        throw "Check the build before capturing"
    }
    python "$PSScriptRoot\drive_project.py" $Mode
    if ($LASTEXITCODE) { throw "Check vehicle project" }
    $sha=(Get-FileHash -LiteralPath "$work\$Mode\model.json").Hash
    . "$trial\tools\unreal\ContentionCapture.ps1"
    $schedule=@("1=showhud","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
        "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0",
        "1.6=Contention.SoldierTint 0","2=Contention.LightRig overcast pitch=-32 yaw=123 sky=7 angle=8 ev=11.45")
    $names=@()
    $poses=Get-Content "$PSScriptRoot\drive_views.json" -Raw | ConvertFrom-Json -AsHashtable
    (Get-FileHash -LiteralPath "$PSScriptRoot\drive_views.json").Hash | Set-Content "$dest\views.sha256"
    $t=7
    foreach($key in $poses.Keys){
        if ($key -eq "sun") {
            $schedule+="$t=Contention.LightRig lowsun pitch=-26 yaw=52 sky=2.6 angle=1.5 ev=12.21"
            $t+=2
        }
        if ($key -match '^game(\d+)$') {
            $schedule+="$t=Contention.CameraGame $($Matches[1])"
            $schedule+="$($t+0.35)=Contention.CameraLook $($poses[$key])"
            $t+=1
        } else {
            $schedule+="$t=Contention.CameraMatch $($poses[$key])"
        }
        $file=("$dest\$key.json").Replace("\","/")
        $schedule+="$($t+1.95)=Contention.CameraWrite $file"
        $schedule+="$($t+2.3)=Shot"
        $names+=$key
        $t+=3
    }
    $duration=$t+2
    $run=Invoke-ContentionCapture -Name $Mode -Out $dest -Engine $Engine -Scalability 2 -LightPreset overcast -GameArgs @($off,"-ContentionScenario=slice","-ContentionNoFog","-NoTextureStreaming","-UseFixedTimeStep","-FPS=30") -Schedule $schedule -ShotNames $names -Seconds $duration -LogPattern "Battle view done|Selection: squads|Orders:|Error:" | Select-Object ExitCode,WallSeconds,PeakMemoryMB
    $run
    if ($run.ExitCode -or (Select-String -LiteralPath "$dest\$Mode.log" -Pattern ': Error:|LogMaterial: Warning|Failed to compile Material|usage: Contention\.')) { throw "Check $Mode.log" }
    $sha | Set-Content "$dest\report.sha256"
    (Get-FileHash -LiteralPath "$trial\Binaries\Win64\UnrealEditor-Contention.dll").Hash | Set-Content "$dest\runtime.sha256"
    (Get-FileHash -LiteralPath "$PSCommandPath").Hash | Set-Content "$dest\script.sha256"
} finally {
    $lock.Delete($false)
}
