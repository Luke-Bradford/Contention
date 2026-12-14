param([string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$studyRoot="$root\Saved\Court\Field\Bracken"

$day=Get-Content "$PSScriptRoot\daylight.json" -Raw|ConvertFrom-Json
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge"
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if(Get-Process UnrealEditor* -ErrorAction SilentlyContinue){throw "Editor in use"}
    foreach($Mode in "Tar","Edge"){
        $task=if($Mode -eq "Tar"){"crossing_project"}else{"bracken_blade"}
        python "$PSScriptRoot\$task.py"
        if($LASTEXITCODE){throw "Check woods"}
    }
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    foreach($Study in "TarOut","EdgeOut","EdgeBack","TarBack"){
    $Mode=if($Study.StartsWith("Edge")){"Edge"}else{"Tar"}
    $work=if($Mode -eq "Tar"){"$root\Saved\Court\Field\Crossing\Tar"}else{"$studyRoot\Edge"}
    $trial="$work\Trial"
    if((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $version){throw "Build mismatch"}
    $bad=': Error:|LogMaterial: Warning|Failed to compile Material|LoadErrors: While trying to load package|FPackageName: Skipped package /Game/|usage: Contention\.'
    . "$trial\tools\unreal\ContentionCapture.ps1"
    $dest="$studyRoot\Timing\$Study"
    [void][IO.Directory]::CreateDirectory($dest)
    $sky="sun"
    $tint=0
    $schedule=@("1=Contention.SoldierLooks 1","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
        "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0",
        "3=Contention.Battle greybox_01 slice","4=showhud","4.6=Contention.SoldierTint $tint",
        "5=Contention.LightRig $($day.$sky) $($day.Village.$sky)",
        "6=Contention.Select 1","6.5=Contention.Move 542 60","6.7=Contention.Select")
    $names=@()
    $plan=Get-Content "$PSScriptRoot\bracken_views.json" -Raw|ConvertFrom-Json -AsHashtable
    $t=8
    foreach($name in "fronds","edp40","edp90","adc40","adc90","heel","path"){
        $height=$plan[$name][1]
        $pose=$plan[$name][2]
        if($height -eq 0){
            $schedule+="$t=Contention.CameraMatch $pose"
        }else{
            $schedule+="$t=Contention.CameraGame $height"
            $schedule+="$($t+.25)=Contention.CameraLook $pose"
        }
        foreach($j in 0..3){
            $write=("$dest\$($name)_$j.json").Replace("\","/")
            $schedule+="$($t+2+2*$j)=Contention.CameraWrite $write"
        }
        $t+=9
    }
    $duration=73
    (Get-FileHash "$PSScriptRoot\bracken_views.json").Hash|Set-Content "$dest\plan.sha256"
    $run=Invoke-ContentionCapture -Name $Study -Out $dest -Engine $Engine -Scalability 2 -LightPreset overcast -GameArgs @($off,"-ContentionScenario=slice","-ContentionNoFog","-NoTextureStreaming","-UseFixedTimeStep","-FPS=30") -Schedule $schedule -Seconds $duration -MaxFps 0 -ShotNames $names -LogPattern "Battle view done|Selection: squads|Orders: move|Error:" | Select-Object ExitCode,WallSeconds,PeakMemoryMB
    $run|ConvertTo-Json|Set-Content "$dest\result.json"
    $run
    if($run.ExitCode -or (Select-String -LiteralPath "$dest\$Study.log" -Pattern $bad)){throw "Check $Study.log"}
    (Get-FileHash "$PSCommandPath").Hash|Set-Content "$dest\script.sha256"
    (Get-FileHash "$work\bindings.json").Hash|Set-Content "$dest\inputs.sha256"
    (Get-FileHash "$PSScriptRoot\daylight.json").Hash|Set-Content "$dest\sky.sha256"
    (Get-FileHash "$trial\Binaries\Win64\UnrealEditor-Contention.dll").Hash|Set-Content "$dest\runtime.sha256"
    }
} finally { $lock.Delete($false) }
