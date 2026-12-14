# Capture one clean starting field using the built presentation and player controls.
param([Parameter(Mandatory)][ValidateSet("Original","Current")][string]$Mode,[string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Field\Drive"
$trial="$work\$Mode\Trial"
$dest="$work\Probe\$Mode"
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
    $schedule+=@("6=Contention.CameraMatch 271.2 104.25 2.14 -2.5 149.43 53","9=Shot",
        "10=Contention.CameraMatch 278 104 3.4 -8 180 63","13=Shot",
        "14=Contention.Select 9","15=Contention.Move 264 108","15.15=Contention.Select")
    $names+=@("cab","start")
    for($i=1;$i -le 13;$i++){
        $schedule+="$([math]::Round(15+$i*.33,2))=Shot"
        $names+="step$i"
    }
    $schedule+=@("21=Shot","23=Contention.CameraMatch 271.2 112.25 2.14 -2.5 149.43 53","26=Shot")
    $names+=@("end","arrival")
    $duration=28
    $run=Invoke-ContentionCapture -Name $Mode -Out $dest -Engine $Engine -Scalability 2 -LightPreset overcast -GameArgs @($off,"-ContentionScenario=slice","-ContentionNoFog","-NoTextureStreaming","-UseFixedTimeStep","-FPS=30") -Schedule $schedule -ShotNames $names -Seconds $duration -LogPattern "Battle view done|Selection: squads|Orders:|Error:" | Select-Object ExitCode,WallSeconds,PeakMemoryMB
    $run
    if ($run.ExitCode -or (Select-String -LiteralPath "$dest\$Mode.log" -Pattern ': Error:|LogMaterial: Warning|Failed to compile Material|usage: Contention\.')) { throw "Check $Mode.log" }
    $sha | Set-Content "$dest\report.sha256"
    (Get-FileHash -LiteralPath "$trial\Binaries\Win64\UnrealEditor-Contention.dll").Hash | Set-Content "$dest\runtime.sha256"
    (Get-FileHash -LiteralPath "$PSCommandPath").Hash | Set-Content "$dest\script.sha256"
} finally {
    $lock.Delete($false)
}
