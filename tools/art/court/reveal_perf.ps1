# Warm, uncapped samples on the exact copies used in the material comparison.
param([Parameter(Mandatory=$true)][ValidateSet("Control","Reveal")][string]$Mode,[string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Field\Reveal"
$trial=if ($Mode -eq "Control") {"$root\Saved\Court\Field\Linden\Trial"} else {"$work\Trial"}
$dest="$work\Timing\$Mode"
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge"
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) {throw "Editor in use"}
    python "$PSScriptRoot\reveal_project.py" --full
    if ($LASTEXITCODE) {throw "Check the two matched projects"}
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    if ((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $version) {
        throw "Check runtime"
    }
    $hashes=Get-Content "$work\$Mode\files.json" -Raw | ConvertFrom-Json -AsHashtable
    foreach ($file in $hashes.Keys) {
        if ((Get-FileHash -LiteralPath "$trial\$file").Hash -ne $hashes[$file]) {throw "Recheck $file"}
    }
    . "$trial\tools\unreal\ContentionCapture.ps1"
    [void][IO.Directory]::CreateDirectory($dest)
    $day=Get-Content "$PSScriptRoot\daylight.json" -Raw | ConvertFrom-Json
    $schedule=@("1=showhud","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
        "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0",
        "3=Contention.LightRig $($day.cloud) $($day.Village.cloud)")
    $t=6
    foreach ($i in 1..3) {
        foreach ($key in @("game40","game90","game150","face")) {
            if ($key -eq "face") {
                $schedule+="$t=Contention.CameraMatch 524.73 536.425 1.73 -0.9 23.35 39"
            } else {
                $height=$key -replace '\D',''
                $schedule+="$t=Contention.CameraGame $height"
                $schedule+="$($t+0.35)=Contention.CameraLook 538 530 36"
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
    (Get-FileHash "$work\$Mode\files.json").Hash | Set-Content "$dest\inputs.sha256"
    (Get-FileHash "$work\packages.json").Hash | Set-Content "$dest\packages.sha256"
} finally {
    $lock.Delete($false)
}
