param([string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$study="$root\Saved\Court\Field\BrodekVale"
$trial="$study\Battle\Trial"
$out="$study\Engine"
$day=Get-Content "$PSScriptRoot\daylight.json" -Raw | ConvertFrom-Json
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if(Get-Process UnrealEditor* -ErrorAction SilentlyContinue){throw "Editor in use"}
    $id=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    if((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $id){throw "Build mismatch"}
    foreach($item in 'map','dressing','scenario_valley'){
        $key="maps\brodek_vale\$item.json"
        if((Get-FileHash "$trial\data\$key").Hash -ne (Get-FileHash "$study\$key").Hash){throw "Stage $item"}
    }
    $street=Get-Content "$study\Street\placed.json" -Raw | ConvertFrom-Json
    $church=(Get-Content "$study\Battle\models.json" -Raw | ConvertFrom-Json).church
    if($church.variant -ne "parish" -or
       $church.package -ne (Get-FileHash "$trial\Content\Environment\Buildings\Meshes\SM_church.uasset").Hash -or
       $street.parish.file -ne (Get-FileHash "$study\Street\SM_church.fbx").Hash){throw "Check the parish church"}
    if($street.plan -ne (Get-FileHash "$trial\data\maps\brodek_vale\map.json").Hash -or
       $street.battle -ne (Get-FileHash "$trial\Content\Maps\Battle.umap").Hash -or
       $street.package -ne (Get-FileHash "$trial\Content\Bench\BrodekVale\SM_ValeStreet.uasset").Hash){throw "Refresh the street and tower"}
    . "$trial\tools\unreal\ContentionCapture.ps1"
    $options=@("-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge",
        "-ContentionMap=brodek_vale","-ContentionScenario=valley","-ContentionNoFog","-NoTextureStreaming",
        "-UseFixedTimeStep","-FPS=30")
    $plan=@("1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0","1.3=r.MotionBlurQuality 0",
        "1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0","4=showhud",
        "5=Contention.LightRig $($day.cloud) $($day.Village.cloud)")
    $views = python "$PSScriptRoot\vale_views.py" | ConvertFrom-Json
    if($LASTEXITCODE -or $views.Count -ne 14){throw 'Check camera file'}
    $at=7
    foreach($view in $views){
        $plan+="$at=Contention.CameraMatch $($view.pose)"
        $plan+="$($at+2)=Shot"
        $at+=3
    }
    $run=Invoke-ContentionCapture -Name Vale -Out $out -Engine $Engine -Scalability 2 -LightPreset overcast -GameArgs $options -Schedule $plan -Seconds ($at+2) -ShotNames $views.name -LogPattern 'Battle view done|brodek_vale|: Error:'
    $run | Select-Object ExitCode,WallSeconds,PeakMemoryMB
    if($run.ExitCode -or (Select-String -LiteralPath "$out\Vale.log" -Pattern ': Error:|Failed to compile Material|LoadErrors: While trying to load package|usage: Contention\.')){throw 'Check Vale.log'}
} finally { $lock.Delete($false) }
