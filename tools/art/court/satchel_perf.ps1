# Matched warm Battle intervals. Every rebuild starts the same roster at the same tick.
param([ValidateSet("Out","Back")][string]$Pass="Out",[string]$Engine="D:\UE\5.8")
$Mode="Mend"
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$study="$root\Saved\Court\Field\Satchel"
$work="$study\Mend"
$trial="$work\Trial"
$day=Get-Content "$PSScriptRoot\daylight.json" -Raw | ConvertFrom-Json
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge"
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) { throw "Editor in use" }
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    if ((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $version) {
        throw "Pin a matching build before capturing"
    }
    $bad=': Error:|LogMaterial: Warning|Failed to compile Material|LoadErrors: While trying to load package|FPackageName: Skipped package /Game/'
    python "$PSScriptRoot\satchel_project.py"
    if($LASTEXITCODE){throw "Check the shared cloth"}
    . "$trial\tools\unreal\ContentionCapture.ps1"
    $dest="$study\Timing\$Pass"
    [void][IO.Directory]::CreateDirectory($dest)
    $poses=Get-Content "$PSScriptRoot\wardrobe_views.json" -Raw|ConvertFrom-Json -AsHashtable
    $schedule=@("1=r.ScreenPercentage 100","1.1=r.DynamicRes.OperationMode 0","1.2=r.MotionBlurQuality 0",
        "1.3=r.DepthOfFieldQuality 0","1.4=r.LensFlareQuality 0","1.5=showhud")
    $order=if($Pass -eq "Out"){@(0,1,1,0)}else{@(1,0,0,1)}
    foreach($i in 0..3){
        $start=3+24*$i
        $switch=$order[$i]
        $schedule+="$($start-1)=Contention.SoldierLooks $switch"
        $schedule+="$start=Contention.Battle greybox_01 slice"
        $schedule+="$($start+1)=Contention.SoldierTint 0"
        $schedule+="$($start+2)=Contention.LightRig $($day.cloud) $($day.Village.cloud)"
        $t=$start+5
        foreach($height in 40,90){
            $key="edp$height"
            $schedule+="$t=Contention.CameraGame $height"
            $schedule+="$($t+.25)=Contention.CameraLook $($poses[$key])"
            foreach($j in 0..3){
                $file=("$dest\$($key)_$($i)_$j.json").Replace("\","/")
                $schedule+="$($t+2+2*$j)=Contention.CameraWrite $file"
            }
            $t+=9
        }
    }
    $run=Invoke-ContentionCapture -Name $Pass -Out $dest -Engine $Engine -Scalability 2 -LightPreset overcast -GameArgs @($off,"-ContentionScenario=slice","-ContentionNoFog","-NoTextureStreaming","-UseFixedTimeStep","-FPS=30") -Schedule $schedule -Seconds 100 -MaxFps 0 -LogPattern "Battle view done|Error:" | Select-Object ExitCode,WallSeconds,PeakMemoryMB
    $run
    if ($run.ExitCode -or (Select-String -LiteralPath "$dest\$Pass.log" -Pattern $bad)) {throw "Check timing log"}
    $run|ConvertTo-Json|Set-Content "$dest\result.json"
    (Get-FileHash "$PSCommandPath").Hash|Set-Content "$dest\script.sha256"
    (Get-FileHash "$work\bindings.json").Hash|Set-Content "$dest\inputs.sha256"
    (Get-FileHash "$PSScriptRoot\wardrobe_views.json").Hash|Set-Content "$dest\views.sha256"
    (Get-FileHash "$PSScriptRoot\daylight.json").Hash|Set-Content "$dest\sky.sha256"
    (Get-FileHash "$trial\Binaries\Win64\UnrealEditor-Contention.dll").Hash|Set-Content "$dest\runtime.sha256"
} finally { $lock.Delete($false) }
