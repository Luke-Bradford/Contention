param([ValidateSet("Sun","SunTint","CloudTint")][string[]]$Cases=@("Sun","SunTint","CloudTint"),
      [ValidateSet("Boots","Field","Wide")][string[]]$Runs=@("Boots","Field","Wide"),[string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$studyRoot="$root\Saved\Court\Field\Bracken"
$work="$root\Saved\Court\Field\Bracken\Edge"
$trial="$work\Trial"
$day=Get-Content "$PSScriptRoot\daylight.json" -Raw|ConvertFrom-Json
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge"
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if(Get-Process UnrealEditor* -ErrorAction SilentlyContinue){throw "Editor in use"}
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    if((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $version){throw "Build mismatch"}
    python "$PSScriptRoot\bracken_blade.py"
    if($LASTEXITCODE){throw "Check the two bracken meshes"}
    $bad=': Error:|LogMaterial: Warning|Failed to compile Material|LoadErrors: While trying to load package|FPackageName: Skipped package /Game/|usage: Contention\.'
    . "$trial\tools\unreal\ContentionCapture.ps1"
    $guide=Get-Content "$PSScriptRoot\bracken_views.json" -Raw |ConvertFrom-Json -AsHashtable
    $pairs=@{Boots=@("heel","path");Field=@("adc40","edp40");Wide=@("adc90","edp90")}
    foreach($case in $Cases){
    $sky=if($case -eq "CloudTint"){"cloud"}else{"sun"}
    $tint=if($case -eq "Sun"){0}else{1}
    foreach($Study in $Runs){
    $dest="$studyRoot\Light\$case\$Study"
    if(Test-Path -LiteralPath "$dest\takes.json"){throw "Already captured $case $Study"}
    [void][IO.Directory]::CreateDirectory($dest)
    $schedule=@("1=Contention.SoldierLooks 1","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
        "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0",
        "3=Contention.Battle greybox_01 slice","4=showhud","4.6=Contention.SoldierTint $tint",
        "5=Contention.LightRig $($day.$sky) $($day.Village.$sky)",
        "6=Contention.Select 1","6.5=Contention.Move 542 60","6.7=Contention.Select")
    $tags=[ordered]@{}
    foreach($key in $pairs[$Study]){
        $t,$height,$pose=$guide[$key]
        $start=$t-2
        if($height -eq 0){
            $schedule+="$($start-2)=Contention.CameraMatch $pose"
        }else{
            $schedule+="$($start-2)=Contention.CameraGame $height"
            $schedule+="$($start-1.75)=Contention.CameraLook $pose"
        }
        $tags[$key]="Crossing_"+$key+"_"+[guid]::NewGuid().ToString("N")
        $marker=("$dest\$key.json").Replace("\","/")
        $end=("$dest\$($key)_end.json").Replace("\","/")
        $schedule+="$($start-.3)=Contention.CameraWrite $marker"
        $schedule+="$start=Contention.CaptureBurst 120 $($tags[$key])"
        $schedule+="$($start+4.12)=Contention.CameraWrite $end"
    }
    $duration=[int]$start+6
    $names=@()
    $run=Invoke-ContentionCapture -Name $Study -Out $dest -Engine $Engine -Scalability 2 -LightPreset overcast -GameArgs @($off,"-ContentionScenario=slice","-ContentionNoFog","-NoTextureStreaming","-UseFixedTimeStep","-FPS=30") -Schedule $schedule -Seconds $duration -ShotNames $names -MaxFrames 240 -LogPattern "Battle view done|Selection: squads|Orders: move|Error:" | Select-Object ExitCode,WallSeconds,PeakMemoryMB
    $run
    if($run.ExitCode -or (Select-String -LiteralPath "$dest\$Study.log" -Pattern $bad)){throw "Check $Study.log"}
    (Get-FileHash "$PSCommandPath").Hash|Set-Content "$dest\script.sha256"
    (Get-FileHash "$work\bindings.json").Hash|Set-Content "$dest\inputs.sha256"
    (Get-FileHash "$PSScriptRoot\daylight.json").Hash|Set-Content "$dest\sky.sha256"
    (Get-FileHash "$trial\Binaries\Win64\UnrealEditor-Contention.dll").Hash|Set-Content "$dest\runtime.sha256"
    foreach($key in $tags.Keys){
        $dir="$trial\Saved\Capture\$($tags[$key])"
        if(@(Get-ChildItem -LiteralPath $dir -Filter "frame_*.png").Count -ne 120){throw "Incomplete animation $key"}
    }
    (Get-FileHash "$PSScriptRoot\bracken_views.json").Hash|Set-Content "$dest\plan.sha256"
    $tags|ConvertTo-Json|Set-Content "$dest\takes.json"
    Write-Output "Completed $case $Study"
    }
    }
} finally { $lock.Delete($false) }
