# Four fixed cameras on the same player-controlled transport in private Battle.
param([ValidateSet("Current")][string]$Mode="Current",
      [ValidateSet("Side","Front","Game","Rear")][string]$View="Rear",[string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Field\Carrier"
$trial="$work\$Mode\Trial"
$dest="$work\Motion\$View\$Mode"
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge"
[void][IO.Directory]::CreateDirectory($dest)
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) { throw "Editor in use" }
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    if ((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $version) {
        throw "Check the build before capturing"
    }
    python "$PSScriptRoot\carrier_project.py" $Mode
    if ($LASTEXITCODE) { throw "Check vehicle project" }
    $sha=(Get-FileHash -LiteralPath "$work\$Mode\model.json").Hash
    . "$trial\tools\unreal\ContentionCapture.ps1"

    $schedule=@("1=showhud","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
        "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0","1.6=Contention.SoldierTint 0")
    $names=@()
    $opts=@($off,"-ContentionScenario=slice","-ContentionNoFog","-NoTextureStreaming")

    $schedule+="2=Contention.LightRig overcast pitch=-32 yaw=123 sky=7 angle=8 ev=11.45"
    $opts+=@("-UseFixedTimeStep","-FPS=30")
    $recipe="carrier_motion"
    $plan="$PSScriptRoot\$recipe.json"
    $cfg=Get-Content $plan -Raw | ConvertFrom-Json -AsHashtable
    (Get-FileHash -LiteralPath $plan).Hash | Set-Content "$dest\views.sha256"
    $frames=$cfg.frames
    $extra=@{MaxFrames=$frames;MaxFps=30}
    $name="Drive_"+$View+"_"+[guid]::NewGuid().ToString("N")
    $marker=("$dest\camera.json").Replace("\","/")
    $repeat=("$dest\repeat.json").Replace("\","/")
    $pose=$cfg.poses[$View]
    if ($View -eq "Game"){
        $schedule+=@("7=Contention.CameraGame 40","7.35=Contention.CameraLook $pose")
    }else{
        $schedule+="7=Contention.CameraMatch $pose"
    }
    $schedule+=@("13=Contention.CameraWrite $marker","14=Contention.Select 9",
        "14.5=Contention.CaptureBurst $frames $name","15=Contention.Move 264 108","15.15=Contention.Select",
        "21=Contention.CameraWrite $repeat")
    # One fixed take. Save every 30 Hz frame including the lead-in and stop so the two axles can be tracked.
    $duration=22
    $run=Invoke-ContentionCapture -Name $Mode -Out $dest -Engine $Engine -Scalability 2 -LightPreset overcast -GameArgs $opts -Schedule $schedule -ShotNames $names -Seconds $duration -LogPattern "Battle view done|Selection: squads|Orders:|Error:" @extra | Select-Object ExitCode,WallSeconds,PeakMemoryMB
    $run
    if ($run.ExitCode -or (Select-String -LiteralPath "$dest\$Mode.log" -Pattern ': Error:|LogMaterial: Warning|Failed to compile Material|usage: Contention\.')) {throw "Check $Mode.log"}
    $take="$trial\Saved\Capture\$name"
    $list=@(Get-ChildItem -LiteralPath $take -Filter "frame_*.png")
    if($list.Count -ne $frames){throw "Incomplete take $name"}
    $name | Set-Content "$dest\take.txt"
    $sha | Set-Content "$dest\report.sha256"
    (Get-FileHash -LiteralPath "$trial\Binaries\Win64\UnrealEditor-Contention.dll").Hash | Set-Content "$dest\runtime.sha256"
    (Get-FileHash -LiteralPath "$PSCommandPath").Hash | Set-Content "$dest\script.sha256"
} finally {
    $lock.Delete($false)
}
