# Each mode starts from the Kit copy. Stage and capture own one editor reservation.
param([ValidateSet("Plain","Roll","Cover")][string]$Mode="Plain",[string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Field\Loads"
$trial="$work\Trial"
$dest="$work\$Mode"
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge"
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) { throw "Editor in use" }
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    if ((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $version) {
        throw "Pin a matching build before capturing"
    }
    python "$PSScriptRoot\loads_project.py" --stage $Mode
    if ($LASTEXITCODE) { throw "Check clothing project" }
    $log="$dest\Import.log"
    $self=[System.Diagnostics.Process]::GetCurrentProcess()
    $priority=$self.PriorityClass
    try {
        $self.PriorityClass=[System.Diagnostics.ProcessPriorityClass]::BelowNormal
        & "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$trial\Contention.uproject" -run=pythonscript "-script=$PSScriptRoot\import_loads.py" -unattended -nosplash -nosound -RenderOffscreen "-abslog=$log" $off
    } finally { $self.PriorityClass=$priority }
    $bad='degenerate tangent|nearly zero bi-normals|: Error:|LogMaterial: Warning|Failed to compile Material|LoadErrors: While trying to load package|FPackageName: Skipped package /Game/'
    if ($LASTEXITCODE -or -not (Select-String -LiteralPath $log -SimpleMatch "Prepared private clothing comparison $Mode") -or
        (Select-String -LiteralPath $log -Pattern $bad)) {
        throw "Check $log"
    }
    $sha=(Get-FileHash "$dest\report.json").Hash
    . "$trial\tools\unreal\ContentionCapture.ps1"
    $schedule=@("1=showhud","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
        "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0",
        "2=Contention.LightRig overcast pitch=-32 yaw=123 sky=7 angle=8 ev=11.45")
    $t=4
    $poses=[ordered]@{
        squad="200.47 52.55 1.31 -6.3 -19 47"
        kneel="207.42 43.15 1.35 -6 24 47"
        detail="203.13 46.89 1.23 -6 -12 44"
        group="515.91 501.1 1.53 -8.8 0 54"
        step="515.91 501.1 1.53 -8.8 0 54"
        roll="518.05 502.67 1.6 -6.9 17.4 43"
        cover="518.48 500.64 1.56 -8 -16.25 43"
        flank="517.1 504 1.52 -8 46 57"
        street="513.5 500.55 1.65 -1.7 -5 53"
        groupSun="515.91 501.1 1.53 -8.8 0 54"
        flankSun="517.1 504 1.52 -8 46 57"
        game40="520 501 36"
        game150="520 501 36"
    }
    foreach ($key in $poses.Keys) {
        if ($key -eq "groupSun") {
            $schedule+="$t=Contention.LightRig lowsun pitch=-27 yaw=59 sky=4 angle=1.8 ev=12.45"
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
        } elseif ($key -ne "step") {
            $schedule+="$t=Contention.CameraMatch $($poses[$key])"
        }
        $write=("$dest\$key.json").Replace("\","/")
        $schedule+="$($t+1.95)=Contention.CameraWrite $write"
        $schedule+="$($t+2.3)=Shot"
        if ($key -eq "group") { $t+=0.42 } else { $t+=3 }
    }
    Invoke-ContentionCapture -Name $Mode -Out $dest -Engine $Engine -Scalability 2 -LightPreset overcast -GameArgs @($off,"-ContentionScenario=slice","-ContentionNoFog","-NoTextureStreaming") -Schedule $schedule -ShotNames @($poses.Keys) -Seconds ([int]$t+3) -LogPattern "Battle view done|Error:" | Select-Object ExitCode,WallSeconds,PeakMemoryMB
    if (Select-String -LiteralPath "$dest\$Mode.log" -Pattern $bad) { throw "Check $Mode.log" }
    $sha | Set-Content "$dest\report.sha256"
    (Get-FileHash -LiteralPath "$trial\Binaries\Win64\UnrealEditor-Contention.dll").Hash | Set-Content "$dest\runtime.sha256"
    (Get-FileHash -LiteralPath "$PSCommandPath").Hash | Set-Content "$dest\script.sha256"
} finally {
    $lock.Delete($false)
}
