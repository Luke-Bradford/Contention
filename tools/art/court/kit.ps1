# The isolated project uses the same look-dev lineup and animation graph as the installed model.
param([ValidateSet("Control","Import","Kit")][string]$Mode="Control",[string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Field\Kit"
$trial="$work\Trial"
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives"
python "$PSScriptRoot\kit_project.py" --mode $Mode
if ($LASTEXITCODE) { throw "Check private clothing trial" }
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) { throw "Editor in use" }
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    if ((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $version) {
        throw "Pin a matching build before capturing"
    }
    if ($Mode -eq "Import") {
        $log="$work\Import.log"
        & "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$trial\Contention.uproject" -run=pythonscript "-script=$PSScriptRoot\import_kit.py" -unattended -nosplash -nosound -RenderOffscreen "-abslog=$log" $off
        if ($LASTEXITCODE -or -not (Select-String -LiteralPath $log -SimpleMatch "Imported ADC field kit") -or
            (Select-String -LiteralPath $log -Pattern 'degenerate tangent|nearly zero bi-normals|: Error:|LogMaterial: Warning|Failed to compile Material')) {
            throw "Check $log"
        }
        return
    }
    $dest="$work\$Mode"
    [void][IO.Directory]::CreateDirectory($dest)
    $asset="$trial\Content\Units\Soldiers\SK_Soldier_adc_0.uasset"
    $hash=(Get-FileHash -LiteralPath $asset).Hash
    . "$trial\tools\unreal\ContentionCapture.ps1"
    $schedule=@("1=showhud","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
        "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0",
        "2=Contention.LightRig overcast pitch=-32 yaw=123 sky=7 angle=8 ev=11.45",
        "3=Contention.LookDev 0 0","3.5=Contention.CameraPreset off","4=Contention.SoldierTint 0")
    $t=6
    $names=@()
    $poses=[ordered]@{
        back="0 2.65 1.51 -5 90 42"
        quarter="-1.65 2.3 1.56 -6 54.35 47"
        profile="-3.45 0.52 1.48 -8 8.57 61"
        front="-1.63 -2.91 1.42 -7.4 -60.75 63"
        close="-0.72 1.45 1.54 -10.5 58.35 38"
        row="3.9 6.2 2.1 -10 90 85"
        kneel="-1.65 2.3 1.2 -7 54.35 51"
        prone="-1.81 1.99 1.64 -26 45 61"
        walk="-2.17 2.63 1.46 -8 50.47 61"
        walkB="-2.17 2.63 1.46 -8 50.47 61"
        run="-3.45 0.52 1.48 -8 8.57 61"
        backSun="0 2.65 1.51 -5 90 42"
        quarterSun="-1.65 2.3 1.56 -6 54.35 47"
        game40="0 0 54"
        game150="0 0 54"
    }
    foreach ($key in $poses.Keys) {
        if ($key -in @("back","kneel","prone","walk","run","backSun")) {
            $clip=if ($key -like "back*") { "Idle" } else { (Get-Culture).TextInfo.ToTitleCase($key) }
            $schedule+="$t=Contention.LookDevPose $clip"
        }
        if ($key -eq "backSun") {
            $schedule+="$t=Contention.LightRig lowsun pitch=-27 yaw=53 sky=4 angle=1.8 ev=12.45"
            $t+=2
        }
        if ($key -eq "game40") {
            $schedule+="$t=Contention.LightRig overcast pitch=-32 yaw=123 sky=7 angle=8 ev=11.45"
            $t+=2
        }
        if ($key -match '^game(\d+)$') {
            $schedule+="$t=Contention.CameraGame $($Matches[1])"
            $schedule+="$($t+0.35)=Contention.CameraLook $($poses[$key])"
            $t+=2
        } elseif ($key -ne "walkB") {
            $schedule+="$t=Contention.CameraMatch $($poses[$key])"
        }
        $write=("$dest\$key.json").Replace("\","/")
        $schedule+="$($t+2.0)=Contention.CameraWrite $write"
        $schedule+="$($t+2.35)=Shot"
        $names+=$key
        if ($key -eq "walk") { $t+=0.46 } else { $t+=3 }
    }
    Invoke-ContentionCapture -LookDev -Name $Mode -Out $dest -Engine $Engine -Scalability 2 -LightPreset overcast -GameArgs @($off,"-NoTextureStreaming") -Schedule $schedule -ShotNames $names -Seconds ([int]$t+3) -LogPattern "Battle view done|look-dev lineup|LogMaterial: Warning|Error:" | Select-Object ExitCode,WallSeconds,PeakMemoryMB
    if (Select-String -LiteralPath "$dest\$Mode.log" -Pattern ': Error:|LogMaterial: Warning|Failed to compile Material') { throw "Check $Mode.log" }
    $hash | Set-Content "$dest\mesh.sha256"
    (Get-FileHash -LiteralPath "$trial\Binaries\Win64\UnrealEditor-Contention.dll").Hash | Set-Content "$dest\runtime.sha256"
    (Get-FileHash -LiteralPath "$PSCommandPath").Hash | Set-Content "$dest\script.sha256"
} finally {
    $lock.Delete($false)
}
