# Compare automatic and forced detail from the same three Battle cameras.
param([string]$Engine="D:\UE\5.8")
$Mode="Tyre"
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Field\Rim"
$trial="$work\$Mode\Trial"
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge"
$dest="$work\Distance\$Mode"
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) { throw "Editor in use" }
    python "$PSScriptRoot\rim_project.py" $Mode
    $day=Get-Content "$PSScriptRoot\daylight.json" -Raw | ConvertFrom-Json
    if ($LASTEXITCODE) { throw "Check the timing inputs" }
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    if ((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $version) {
        throw "Pin a matching build before capturing"
    }
    . "$trial\tools\unreal\ContentionCapture.ps1"
    $schedule=@("1=showhud","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
        "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0",
        "1.6=Contention.SoldierTint 0","2=Contention.LightRig $($day.cloud) $($day.Village.cloud)")
    $poses=Get-Content "$PSScriptRoot\rim_views.json" -Raw | ConvertFrom-Json -AsHashtable
    $t=12
    $shots=@()
    foreach ($key in "game40","game90","game150") {
        $height=$key -replace '\D',''
        $schedule+="$t=Contention.CameraGame $height"
        $schedule+="$($t+0.35)=Contention.CameraLook $($poses[$key])"
        $t+=2
        foreach ($band in "auto","near","middle","far","repeat") {
            $index=@{auto=-1;near=0;middle=1;far=2;repeat=-1}[$band]
            $tag="${key}_$band"
            $shots+=$tag
            $file=("$dest\$tag.json").Replace("\","/")
            $schedule+="$t=r.ForceLOD $index"
            $schedule+="$($t+2.15)=Contention.CameraWrite $file"
            $schedule+="$($t+2.45)=Shot"
            $t+=3
        }
    }
    $sig=(Get-FileHash "$work\$Mode\model.json").Hash
    $run=Invoke-ContentionCapture -Name $Mode -Out $dest -Engine $Engine -Scalability 2 -LightPreset overcast -GameArgs @($off,"-ContentionScenario=slice","-ContentionNoFog","-NoTextureStreaming") -Schedule $schedule -Seconds ($t+2) -ShotNames $shots -MaxFps 60 -LogPattern "Battle view done|Error:"
    if ($run.ExitCode -or (Select-String -LiteralPath "$dest\$Mode.log" -Pattern ': Error:|LogMaterial: Warning|Failed to compile Material')) {throw "Check $Mode.log"}
    $run | Select-Object ExitCode,WallSeconds,PeakMemoryMB | ConvertTo-Json | Set-Content "$dest\result.json"
    (Get-FileHash "$PSCommandPath").Hash | Set-Content "$dest\script.sha256"
    python "$PSScriptRoot\rim_project.py" $Mode
    if ($LASTEXITCODE) { throw "Verify the project after capture" }
    $sig | Set-Content "$dest\inputs.sha256"
    (Get-FileHash "$PSScriptRoot\rim_views.json").Hash | Set-Content "$dest\views.sha256"
} finally {
    $lock.Delete($false)
}
