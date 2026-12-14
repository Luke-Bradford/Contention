# ADC light transport. Capture the same unit on the starting field.
param([ValidateSet("Control","Motor")][string]$Mode="Motor",[string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Field\Motor"
$trial="$work\Trial"
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge"
$dest="$work\Deployment\$Mode"
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) { throw "Editor in use" }
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    if ((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $version) {
        throw "Pin a matching build before capturing"
    }
    if ($Mode -eq "Control") {
        python "$PSScriptRoot\motor_project.py" --restore --mode Control
    } else {python "$PSScriptRoot\motor_project.py" --mode Motor}
    if ($LASTEXITCODE) { throw "Check isolated project" }
    [void][IO.Directory]::CreateDirectory($dest)
    $hashes=[ordered]@{}
    foreach ($file in @("Content/Units/Vehicles/SM_adc_ltv_Hull.uasset","Binaries/Win64/UnrealEditor-Contention.dll",
            "Content/Maps/Battle.umap","Config/DefaultGame.ini","data/maps/greybox_01/scenario_slice.json",
            "data/maps/greybox_01/map.json","data/maps/greybox_01/dressing.json","tools/unreal/ContentionCapture.ps1")) {
        $hashes[$file]=(Get-FileHash -LiteralPath "$trial\$file").Hash.ToLowerInvariant()
    }
    . "$trial\tools\unreal\ContentionCapture.ps1"
    $schedule=@("1=showhud","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
        "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0",
        "2=Contention.LightRig overcast pitch=-32 yaw=123 sky=7 angle=8 ev=11.45")
    $t=4
    $poses=[ordered]@{
        field="257 92 3 -9 -48 61"
        quarter="271.2 104.25 2.14 -2.5 149.43 53"
        doors="271.4 96.6 1.56 -1.0 -155.3 50"
        cabin="267.5 98.46 2.19 -0.3 -157 51"
        windscreen="265.7 104.4 2.48 -4.3 111 43"
        lane="258.6 106.5 1.67 -0.7 50.3 54"
        overhead="268.6 103 5.55 -32.5 146.89 59"
        game40="264 100 -121"
        game90="264 100 -121"
        game150="264 100 -121"
        sun="271.2 104.25 2.14 -2.5 149.43 53"
    }
    foreach ($key in $poses.Keys) {
        if ($key -eq "sun") {
            $schedule+="$t=Contention.LightRig lowsun pitch=-26 yaw=52 sky=2.6 angle=1.5 ev=12.21"
            $t+=2
        }
        if ($key -match '^game(\d+)$') {
            $schedule+="$t=Contention.CameraGame $($Matches[1])"
            $schedule+="$($t+0.35)=Contention.CameraLook $($poses[$key])"
            $t+=1.5
        } else {
            $schedule+="$t=Contention.CameraMatch $($poses[$key])"
        }
        $write=("$dest\$key.json").Replace("\","/")
        $schedule+="$($t+2.0)=Contention.CameraWrite $write"
        $schedule+="$($t+2.35)=Shot"
        $t+=3
    }
    Invoke-ContentionCapture -Name $Mode -Out $dest -Engine $Engine -Scalability 3 -LightPreset overcast -GameArgs @($off,"-ContentionScenario=slice","-ContentionNoFog","-NoTextureStreaming") -Schedule $schedule -ShotNames @($poses.Keys) -Seconds ([int]$t+2) -LogPattern "Battle view done|drawn with|Error:" | Select-Object ExitCode,WallSeconds,PeakMemoryMB
    if (Select-String -LiteralPath "$dest\$Mode.log" -Pattern ': Error:|LogMaterial: Warning|Failed to compile Material') { throw "Check $Mode.log" }
    $hashes | ConvertTo-Json | Set-Content -Encoding ascii "$dest\files.json"
    (Get-FileHash -LiteralPath "$PSCommandPath").Hash | Set-Content "$dest\script.sha256"
} finally {
    $lock.Delete($false)
}
