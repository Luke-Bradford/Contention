param([ValidateSet("Base","Tar")][string]$Mode="Base",[ValidateSet("Cloud","Sun","Tint")][string[]]$Runs=@("Cloud"),[string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$studyRoot="$root\Saved\Court\Field\Crossing"
$work="$root\Saved\Court\Field\Satchel\Mend"
if($Mode -eq "Tar"){$work="$studyRoot\Tar"}
$trial="$work\Trial"
$day=Get-Content "$PSScriptRoot\daylight.json" -Raw|ConvertFrom-Json
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge"
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if(Get-Process UnrealEditor* -ErrorAction SilentlyContinue){throw "Editor in use"}
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    if((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $version){throw "Build mismatch"}
    if($Mode -eq "Tar"){python "$PSScriptRoot\crossing_project.py"}
    else{python "$PSScriptRoot\satchel_project.py"}
    if($LASTEXITCODE){throw "Check the two uniforms"}
    $bad=': Error:|LogMaterial: Warning|Failed to compile Material|LoadErrors: While trying to load package|FPackageName: Skipped package /Game/|usage: Contention\.'
    . "$trial\tools\unreal\ContentionCapture.ps1"
    foreach($Study in $Runs){
    $dest="$studyRoot\Views\$Mode\$Study"
    [void][IO.Directory]::CreateDirectory($dest)
    $sky=if($Study -eq "Sun"){"sun"}else{"cloud"}
    $tint=if($Study -eq "Tint"){1}else{0}
    $schedule=@("1=Contention.SoldierLooks 1","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
        "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0",
        "3=Contention.Battle greybox_01 slice","4=showhud","4.6=Contention.SoldierTint $tint",
        "5=Contention.LightRig $($day.$sky) $($day.Village.$sky)",
        "6=Contention.Select 1","6.5=Contention.Move 542 60","6.7=Contention.Select")
    $names=@()
    $plan=Get-Content "$PSScriptRoot\crossing_views.json" -Raw|ConvertFrom-Json -AsHashtable
    foreach($name in $plan.Keys){
        $t,$height,$pose=$plan[$name]
        $write=("$dest\$name.json").Replace("\","/")
        if($height -eq 0){
            $schedule+="$($t-2)=Contention.CameraMatch $pose"
        }else{
            $schedule+="$($t-2)=Contention.CameraGame $height"
            $schedule+="$($t-1.75)=Contention.CameraLook $pose"
        }
        $schedule+="$($t-.3)=Contention.CameraWrite $write"
        $schedule+="$t=Shot"
        $names+=$name
    }
    $duration=[int]$t+2
    (Get-FileHash "$PSScriptRoot\crossing_views.json").Hash|Set-Content "$dest\plan.sha256"
    $run=Invoke-ContentionCapture -Name $Study -Out $dest -Engine $Engine -Scalability 2 -LightPreset overcast -GameArgs @($off,"-ContentionScenario=slice","-ContentionNoFog","-NoTextureStreaming","-UseFixedTimeStep","-FPS=30") -Schedule $schedule -Seconds $duration -ShotNames $names -LogPattern "Battle view done|Selection: squads|Orders: move|Error:" | Select-Object ExitCode,WallSeconds,PeakMemoryMB
    $run
    if($run.ExitCode -or (Select-String -LiteralPath "$dest\$Study.log" -Pattern $bad)){throw "Check $Study.log"}
    (Get-FileHash "$PSCommandPath").Hash|Set-Content "$dest\script.sha256"
    (Get-FileHash "$work\bindings.json").Hash|Set-Content "$dest\inputs.sha256"
    (Get-FileHash "$PSScriptRoot\daylight.json").Hash|Set-Content "$dest\sky.sha256"
    (Get-FileHash "$trial\Binaries\Win64\UnrealEditor-Contention.dll").Hash|Set-Content "$dest\runtime.sha256"
    }
} finally { $lock.Delete($false) }
