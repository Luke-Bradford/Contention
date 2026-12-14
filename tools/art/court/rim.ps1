# Same parked transports and lighting. Change the rolling wheels only.
param([ValidateSet("Control","Tyre","Identical","Stock")][string]$Mode="Control",[string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Field\Rim\$Mode"
$trial="$work\Trial"
$dest="$root\Saved\Court\Field\Rim\Shots\$Mode"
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
    $bad='degenerate tangent|nearly zero bi-normals|: Error:|LogMaterial: Warning|Failed to compile Material|LoadErrors: While trying to load package|FPackageName: Skipped package /Game/'
    if ($Mode -eq 'Identical') {
        python "$PSScriptRoot\rim_project.py" $Mode --stage
        if ($LASTEXITCODE) {throw 'Check the identical cabs'}
    } else {
        python "$PSScriptRoot\rim_project.py" $Mode --editing
        if ($LASTEXITCODE) { throw "Check cab project" }
        $log="$dest\Import.log"
        $self=[System.Diagnostics.Process]::GetCurrentProcess()
        $priority=$self.PriorityClass
        try {
            $self.PriorityClass=[System.Diagnostics.ProcessPriorityClass]::BelowNormal
            & "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$trial\Contention.uproject" -run=pythonscript "-script=$PSScriptRoot\rim_fit.py" -unattended -nosplash -nosound -RenderOffscreen "-abslog=$log" $off
        } finally { $self.PriorityClass=$priority }
        if ($LASTEXITCODE -or -not (Select-String -LiteralPath $log -SimpleMatch "Verified private Rim $Mode") -or
            (Select-String -LiteralPath $log -Pattern $bad)) {
            throw "Check $log"
        }
    }
    python "$PSScriptRoot\rim_project.py" $Mode
    if ($LASTEXITCODE) {throw "Check import"}
    $sha=(Get-FileHash "$work\model.json").Hash
    . "$trial\tools\unreal\ContentionCapture.ps1"
    $schedule=@("1=showhud","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
        "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0",
        "1.6=Contention.SoldierTint 0","2=Contention.LightRig $($day.cloud) $($day.Village.cloud)")
    # A busy GPU can take several seconds to populate the sky capture.
    $t=12
    $poses=Get-Content "$PSScriptRoot\rim_views.json" -Raw | ConvertFrom-Json -AsHashtable
    (Get-FileHash "$PSScriptRoot\rim_views.json").Hash|Set-Content "$dest\views.sha256"
    foreach ($key in $poses.Keys) {
        if ($key -match '^close(\d)$') {
            $schedule+="$t=r.ForceLOD $($Matches[1])"
            $t+=1
        } elseif ($key -eq "repeat") {
            $schedule+="$t=r.ForceLOD 0"
            $t+=1
        }
        if ($key -eq "groupSun") {
            $schedule+="$t=r.ForceLOD -1"
            $t+=1
            $schedule+="$t=Contention.LightRig $($day.sun) $($day.Village.sun)"
            $t+=2
        }
        if ($key -match '^game(\d+)') {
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
