# Warm, uncapped samples on the exact copies used in the material comparison.
param([Parameter(Mandatory=$true)][ValidateSet("Full","Half","Quarter","Live")][string]$Mode,[string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$group=if($Mode -eq "Live"){"Pigment"}else{"Wash"}
$project=if($Mode -eq "Live"){"pigment_project"}else{"wash_project"}
$work="$root\Saved\Court\Field\$group"
$trial="$work\$Mode\Trial"
$dest="$work\Timing\$Mode"
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge"
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) {throw "Editor in use"}
    python "$PSScriptRoot\$project.py" $Mode
    if ($LASTEXITCODE) {throw "Check the two matched projects"}
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    if ((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $version) {
        throw "Check runtime"
    }
    . "$trial\tools\unreal\ContentionCapture.ps1"
    [void][IO.Directory]::CreateDirectory($dest)
    $day=Get-Content "$PSScriptRoot\daylight.json" -Raw | ConvertFrom-Json
    $schedule=@("1=showhud","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
        "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0",
        "3=Contention.LightRig $($day.cloud) $($day.Village.cloud)")
    $poses=(Get-Content "$PSScriptRoot\patina_views.json" -Raw|ConvertFrom-Json).poses
    $t=6
    foreach ($i in 1..3) {
        foreach ($key in @("game40","game90","game150","corner")) {
            if ($key -eq "corner") {
                $schedule+="$t=Contention.CameraMatch $($poses.corner)"
            } else {
                $height=$key -replace '\D',''
                $schedule+="$t=Contention.CameraGame $height"
                $schedule+="$($t+0.35)=Contention.CameraLook $($poses.$key)"
            }
            foreach ($j in 0..3) {
                $file=("$dest\$($key)_$($i)_$j.json").Replace("\","/")
                $schedule+="$($t+3+2*$j)=Contention.CameraWrite $file"
            }
            $t+=10
        }
    }
    $schedule+="$t=ListTextures"
    $run=Invoke-ContentionCapture -Name $Mode -Out $dest -Engine $Engine -Scalability 2 -LightPreset overcast -GameArgs @($off,"-ContentionScenario=slice","-ContentionNoFog","-NoTextureStreaming") -Schedule $schedule -Seconds ($t+2) -MaxFps 0 -LogPattern "Battle view done|Error:"
    if ($run.ExitCode -or (Select-String -LiteralPath "$dest\$Mode.log" -Pattern ': Error:|LogMaterial: Warning|Failed to compile Material')) {throw "Check $Mode.log"}
    $run | Select-Object ExitCode,WallSeconds,PeakMemoryMB | ConvertTo-Json | Set-Content "$dest\result.json"
    (Get-FileHash "$PSCommandPath").Hash | Set-Content "$dest\script.sha256"
    (Get-FileHash "$work\$Mode\bindings.json").Hash | Set-Content "$dest\inputs.sha256"
    (Get-FileHash "$PSScriptRoot\patina_views.json").Hash | Set-Content "$dest\views.sha256"
} finally {
    $lock.Delete($false)
}
