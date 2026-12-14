# Fixed walk phases at the shop plus a live squad, on the same private Battle build.
param([ValidateSet("Control","Dyed","Repeat")][string]$Mode="Control",[string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Field\Fabric\$Mode"
$trial="$work\Trial"
$dest="$root\Saved\Court\Field\Fabric\Shots\$Mode"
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
    python "$PSScriptRoot\fabric_project.py" $Mode --editing
    if ($LASTEXITCODE) { throw "Check clothing project" }
    $log="$dest\Import.log"
    $self=[System.Diagnostics.Process]::GetCurrentProcess()
    $priority=$self.PriorityClass
    try {
        $self.PriorityClass=[System.Diagnostics.ProcessPriorityClass]::BelowNormal
        & "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$trial\Contention.uproject" -run=pythonscript "-script=$PSScriptRoot\fabric_fit.py" -unattended -nosplash -nosound -RenderOffscreen "-abslog=$log" $off
    } finally { $self.PriorityClass=$priority }
    $bad='degenerate tangent|nearly zero bi-normals|: Error:|LogMaterial: Warning|Failed to compile Material|LoadErrors: While trying to load package|FPackageName: Skipped package /Game/'
    if ($LASTEXITCODE -or -not (Select-String -LiteralPath $log -SimpleMatch "Verified private Fabric $Mode") -or
        (Select-String -LiteralPath $log -Pattern $bad)) {
        throw "Check $log"
    }
    python "$PSScriptRoot\fabric_project.py" $Mode
    if ($LASTEXITCODE) {throw "Check import"}
    $sha=(Get-FileHash "$work\record.json").Hash
    . "$trial\tools\unreal\ContentionCapture.ps1"
    $schedule=@("1=showhud","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
        "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0",
        "1.6=Contention.SoldierTint 0","2=Contention.LightRig $($day.cloud) $($day.Village.cloud)")
    # A busy GPU can take several seconds to populate the sky capture.
    $t=28
    $poses=[ordered]@{
        group="515.91 501.1 1.53 -8.8 0 54"
        weave="518.05 502.67 1.6 -6.9 17.4 43"
        sleeve="518.48 500.64 1.56 -8 -16.25 43"
        flank="517.1 504 1.52 -8 46 57"
        boots="517.25 501.31 .71 -4.8 4.2 52"
        returnView="515.91 501.1 1.53 -8.8 0 54"
        street="513.5 500.55 1.65 -1.7 -5 53"
        near="511.89 501.1 3.37 -16.8 0 50"
        middle="506.76 501.1 7 -24.8 0 50"
        away="499.63 501.1 11.7 -28 0 50"
        game40="520 501 36"
        game90="520 501 36"
        game150="520 501 36"
        squad="200.47 52.55 1.31 -6.3 -19 47"
        detail="203.13 46.89 1.23 -6 -12 44"
        kneel="207.42 43.15 1.35 -6 24 47"
        field40="206 49 36"
        field150="206 49 36"
        groupSun="515.91 501.1 1.53 -8.8 0 54"
        flankSun="517.1 504 1.52 -8 46 57"
        sleeveSun="518.48 500.64 1.56 -8 -16.25 43"
        fieldSun="200.47 52.55 1.31 -6.3 -19 47"
        game40Sun="520 501 36"
        tint40Sun="206 49 36"
    }
    foreach ($key in $poses.Keys) {
        if ($key -eq "groupSun") {
            $schedule+="$t=Contention.LightRig $($day.sun) $($day.Village.sun)"
            $t+=2
        }
        if ($key -eq "tint40Sun") {
            $schedule+="$t=Contention.SoldierTint 1"
            $t+=1
        }
        if ($key -match '^(?:game|field|tint)(\d+)') {
            $schedule+="$t=Contention.CameraGame $($Matches[1])"
            $schedule+="$($t+0.35)=Contention.CameraLook $($poses[$key])"
            $t+=2
        } else {
            $schedule+="$t=Contention.CameraMatch $($poses[$key])"
        }
        $write=("$dest\$key.json").Replace("\","/")
        $schedule+="$($t+1.95)=Contention.CameraWrite $write"
        $schedule+="$($t+2.3)=Shot"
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
