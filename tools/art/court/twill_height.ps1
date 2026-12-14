# Match the existing tinted poses at 15.33 and 21.33 s with both overlays disabled.
param([Parameter(Mandatory=$true)][ValidateSet("Reference","Dyed")][string]$Mode,[ValidateSet("Cloud","Sun")][string]$Set="Cloud",[string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Field\Twill\$Mode"
$trial="$work\Trial"
$dest="$root\Saved\Court\Field\Twill\Stills\Plain$Set\$Mode"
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
    if ($Mode -eq "Dyed") { python "$PSScriptRoot\twill_dye.py" }
    else { python "$PSScriptRoot\twill_project.py" $Mode }
    if ($LASTEXITCODE) {throw "Check infantry trial"}
    $bad=': Error:|LogMaterial: Warning|Failed to compile Material|LoadErrors: While trying to load package|FPackageName: Skipped package /Game/'
    $sha=(Get-FileHash "$work\bindings.json").Hash
    . "$trial\tools\unreal\ContentionCapture.ps1"
    $sky=if ($Set.EndsWith("Sun")){"sun"}else{"cloud"}
    $schedule=@("1=Contention.SoldierLooks 1","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
        "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0",
        "3=Contention.Battle greybox_01 slice","4=showhud","4.6=Contention.SoldierTint 0","5=Contention.LightRig $($day.$sky) $($day.Village.$sky)")
    # A busy GPU can take several seconds to populate the sky capture.
    $poses=Get-Content "$PSScriptRoot\wardrobe_views.json" -Raw|ConvertFrom-Json -AsHashtable
    $keys=@("edp40","edp40Plain","edp90","edp90Plain")
    $t=10
    foreach($key in $keys){
        $pose=$poses[$key.Replace("Plain","Tint")]
        if (!$pose -or $key -notmatch '^edp(40|90)') {throw "Missing game view"}
        $schedule+="$t=Contention.CameraGame $($Matches[1])"
        $schedule+="$($t+.25)=Contention.CameraLook $pose"
        $schedule+="$($t+.45)=Contention.SoldierTint 0"
        $write=("$dest\$key.json").Replace("\","/")
        $schedule+="$($t+1.93)=Contention.CameraWrite $write"
        $schedule+="$($t+2.33)=Shot"
        $t+=3
    }
    $run=Invoke-ContentionCapture -Name $Mode -Out $dest -Engine $Engine -Scalability 2 -LightPreset overcast -GameArgs @($off,"-ContentionScenario=slice","-ContentionNoFog","-NoTextureStreaming","-UseFixedTimeStep","-FPS=30") -Schedule $schedule -ShotNames $keys -Seconds ([int]$t+3) -LogPattern "Battle view done|Error:" | Select-Object ExitCode,WallSeconds,PeakMemoryMB
    $run
    if ($run.ExitCode -or (Select-String -LiteralPath "$dest\$Mode.log" -Pattern $bad)) { throw "Check $Mode.log" }
    (Get-FileHash "$PSScriptRoot\wardrobe_views.json").Hash | Set-Content "$dest\views.sha256"
    (Get-FileHash "$PSScriptRoot\daylight.json").Hash | Set-Content "$dest\sky.sha256"
    $sha | Set-Content "$dest\report.sha256"
    (Get-FileHash -LiteralPath "$trial\Binaries\Win64\UnrealEditor-Contention.dll").Hash | Set-Content "$dest\runtime.sha256"
    (Get-FileHash -LiteralPath "$PSCommandPath").Hash | Set-Content "$dest\script.sha256"
} finally {
    $lock.Delete($false)
}
