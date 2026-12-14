# Early gameplay views, overlay on and off in the same light.
param([ValidateSet("Control","Individual","Reference")][string]$Mode="Individual",[string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Field\Carry\$Mode"
$trial="$work\Trial"
$dest="$root\Saved\Court\Field\Carry\Field\$Mode"
$day=Get-Content "$PSScriptRoot\daylight.json" -Raw | ConvertFrom-Json
[void][IO.Directory]::CreateDirectory($dest)
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge"
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) { throw "Editor in use" }
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    if ((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $version) {
        throw "Pin a matching build before capturing"
    }
    python "$PSScriptRoot\carry_project.py" $Mode
    if ($LASTEXITCODE) {throw "Check infantry trial"}
    $bad=': Error:|LogMaterial: Warning|Failed to compile Material|LoadErrors: While trying to load package|FPackageName: Skipped package /Game/'
    $sha=(Get-FileHash "$work\fit.json").Hash
    . "$trial\tools\unreal\ContentionCapture.ps1"
    $schedule=@("1=showhud","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
        "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0",
        "1.6=Contention.SoldierTint 0","2=Contention.LightRig $($day.cloud) $($day.Village.cloud)")
    # A busy GPU can take several seconds to populate the sky capture.
    $poses=Get-Content "$PSScriptRoot\carry_field.json" -Raw|ConvertFrom-Json -AsHashtable
    (Get-FileHash "$PSScriptRoot\carry_field.json").Hash|Set-Content "$dest\views.sha256"
    $t=9
    foreach($key in $poses.Keys){
        $pose=$poses[$key]
        if($key -match '^(?:adc|edp)(40|90)'){
            $schedule+="$t=Contention.CameraGame $($Matches[1])"
            $schedule+="$($t+.25)=Contention.CameraLook $pose"
        } else {
            $schedule+="$t=Contention.CameraMatch $pose"
        }
        if ($key.EndsWith('Tint')) {
            $schedule+="$($t+.45)=Contention.SoldierTint 1"
        } else {
            $schedule+="$($t+.45)=Contention.SoldierTint 0"
        }
        $write=("$dest\$key.json").Replace("\","/")
        $schedule+="$($t+1.93)=Contention.CameraWrite $write"
        $schedule+="$($t+2.33)=Shot"
        $t+=3
    }
    $run=Invoke-ContentionCapture -Name $Mode -Out $dest -Engine $Engine -Scalability 2 -LightPreset overcast -GameArgs @($off,"-ContentionScenario=slice","-ContentionNoFog","-NoTextureStreaming") -Schedule $schedule -ShotNames @($poses.Keys) -Seconds ([int]$t+3) -LogPattern "Battle view done|Error:" | Select-Object ExitCode,WallSeconds,PeakMemoryMB
    $run
    if ($run.ExitCode -or (Select-String -LiteralPath "$dest\$Mode.log" -Pattern $bad)) { throw "Check $Mode.log" }
    $sha | Set-Content "$dest\report.sha256"
    (Get-FileHash -LiteralPath "$trial\Binaries\Win64\UnrealEditor-Contention.dll").Hash | Set-Content "$dest\runtime.sha256"
    (Get-FileHash -LiteralPath "$PSCommandPath").Hash | Set-Content "$dest\script.sha256"
} finally {
    $lock.Delete($false)
}
