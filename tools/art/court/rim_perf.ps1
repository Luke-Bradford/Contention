# Quiet uncapped measurements of the front quarter and game views outside the shop.
param([ValidateSet("Control","Tyre")][string]$Mode="Control",[string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Field\Rim"
$trial="$work\$Mode\Trial"
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge"
$dest="$work\Bench\$Mode"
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
    $t=9
    foreach ($i in 1..3) {
        foreach ($key in "quarter","game40","game90","game150") {
            if ($key -eq "quarter") {
                $schedule+="$t=Contention.CameraMatch $($poses[$key])"
            } else {
                $height=$key -replace '\D',''
                $schedule+="$t=Contention.CameraGame $height"
                $schedule+="$($t+0.35)=Contention.CameraLook $($poses[$key])"
            }
            foreach ($j in 0..3) {
                $file=("$dest\$($key)_$($i)_$j.json").Replace("\","/")
                $schedule+="$($t+3+2*$j)=Contention.CameraWrite $file"
            }
            $t+=10
        }
    }
    $run=Invoke-ContentionCapture -Name $Mode -Out $dest -Engine $Engine -Scalability 2 -LightPreset overcast -GameArgs @($off,"-ContentionScenario=slice","-ContentionNoFog","-NoTextureStreaming") -Schedule $schedule -Seconds ($t+2) -MaxFps 0 -LogPattern "Battle view done|Error:"
    if ($run.ExitCode -or (Select-String -LiteralPath "$dest\$Mode.log" -Pattern ': Error:|LogMaterial: Warning|Failed to compile Material')) {throw "Check $Mode.log"}
    $run | Select-Object ExitCode,WallSeconds,PeakMemoryMB | ConvertTo-Json | Set-Content "$dest\result.json"
    (Get-FileHash "$PSCommandPath").Hash | Set-Content "$dest\script.sha256"
    python "$PSScriptRoot\rim_project.py" $Mode
    if ($LASTEXITCODE) { throw "Check timing inputs after run" }
    (Get-FileHash "$work\$Mode\model.json").Hash | Set-Content "$dest\inputs.sha256"
} finally {
    $lock.Delete($false)
}
