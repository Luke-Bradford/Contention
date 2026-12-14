# Matched street captures from a private copy of the tram works.
param([ValidateSet("Even","Fronts","Loss")][string]$Mode="Even",[string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Fronts"
$trial="$work\Trial"
$dest="$work\$Mode"
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge"
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) { throw "Editor in use" }
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    if ((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $version) {
        throw "Select a compatible build before capturing"
    }
    python "$PSScriptRoot\front_project.py" --stage $Mode
    if ($LASTEXITCODE) { throw "Check street copy" }
    $bad='degenerate tangent|nearly zero bi-normals|: Error:|LogMaterial: Warning|Failed to compile Material|LoadErrors: While trying to load package|FPackageName: Skipped package /Game/'
    if ($Mode -ne "Even") {
        $log="$dest\Import.log"
        $self=Get-Process -Id $PID
        $priority=$self.PriorityClass
        try {
            $self.PriorityClass="BelowNormal"
            & "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$trial\Contention.uproject" -run=pythonscript "-script=$PSScriptRoot\import_fronts.py" -unattended -nosplash -nosound -RenderOffscreen "-abslog=$log" $off
        } finally { $self.PriorityClass=$priority }
        if ($LASTEXITCODE -or -not (Select-String -LiteralPath $log -SimpleMatch "Checked private street $Mode") -or
            (Select-String -LiteralPath $log -Pattern $bad)) {throw "Check $log"}
        (Get-FileHash "$dest\report.json").Hash | Set-Content "$dest\report.sha256"
    }
    . "$trial\tools\unreal\ContentionCapture.ps1"
    $schedule=@("1=showhud","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
        "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0",
        "2=Contention.LightRig overcast pitch=-36 yaw=-63 sky=7 angle=9 tintg=.94 tintb=.92 ev=11.96")
    $t=4
    $poses=[ordered]@{
        game40="-15 3 -104"
        game90="0 4 -110"
        game150="0 4 -110"
        row="0 -71 13 -4 -90 61"
        corner="-46.3 -11.86 4.93 12 -51.3 77"
        shop="-7.11 -13.52 2.359 6.9 -108 65"
        flats="20.56 -20.23 6.36 3.1 -66 67"
        avenue="-44.5 -7.56 2.33 7.5 -22 75"
        roof="-44 -35 34 -30 -55 70"
        yard="-14 23 13 -16 92 88"
        west="3.23 -6.26 5.2 2 -74 55"
        east="12.65 -4.17 9.03 -3 -77 59"
        facade="10 -17.74 6.95 -1 -91 62"
        rowSun="0 -71 13 -4 -90 61"
        cornerSun="-46.3 -11.86 4.93 12 -51.3 77"
        shopSun="-7.11 -13.52 2.359 6.9 -108 65"
        flatsSun="20.56 -20.23 6.36 3.1 -66 67"
        avenueSun="-44.5 -7.56 2.33 7.5 -22 75"
        door="-41.2 -4.61 1.68 5 -44 55"
        balcony="29.7 -7.69 8.42 1.32 -74 60"
    }
    foreach ($key in $poses.Keys) {
        if ($key -eq "rowSun") {
            $schedule+="$t=Contention.LightRig lowsun pitch=-22 yaw=-51 sky=3.25 angle=1.8 ev=12.1 fog=.019 mie=.57 mieabs=.06"
            $t+=2
        }
        if ($key -match '^game(\d+)$') {
            $schedule+="$t=Contention.CameraGame $($Matches[1])"
            $schedule+="$($t+0.35)=Contention.CameraLook $($poses[$key])"
            $t+=2
        } else {$schedule+="$t=Contention.CameraMatch $($poses[$key])"}
        $write=("$dest\$key.json").Replace("\","/")
        $schedule+="$($t+2.06)=Contention.CameraWrite $write"
        $schedule+="$($t+2.4)=Shot"
        $t+=3
    }
    Invoke-ContentionCapture -Name $Mode -Level BenchmarkCourtWorks -Out $dest -Engine $Engine -Scalability 3 -LightPreset overcast -GameArgs @($off,"-NoTextureStreaming") -Schedule $schedule -ShotNames @($poses.Keys) -Seconds ([int]$t+3) -LogPattern "CameraGame: |Error:" | Select-Object ExitCode,WallSeconds,PeakMemoryMB
    if (Select-String -LiteralPath "$dest\$Mode.log" -Pattern $bad) { throw "Check $Mode.log" }
    (Get-FileHash -LiteralPath "$trial\Binaries\Win64\UnrealEditor-Contention.dll").Hash | Set-Content "$dest\runtime.sha256"
    (Get-FileHash -LiteralPath "$trial\Content\Maps\BenchmarkCourtWorks.umap").Hash | Set-Content "$dest\map.sha256"
    (Get-FileHash -LiteralPath "$PSCommandPath").Hash | Set-Content "$dest\script.sha256"
} finally {
    $lock.Delete($false)
}
