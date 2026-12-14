# Skyline comparison in the private tram works project.
param([ValidateSet("Control","Blocks")][string]$Mode="Control",
      [string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Skyline"
$trial="$work\Trial"
$dest="$work\$Mode"
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge"
$bad=': Error:|LogMaterial: Warning|Failed to compile Material|LoadErrors: While trying to load package|FPackageName: Skipped package /Game/|LightRig: (ignoring|unknown key|the level lacks)'
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) { throw "Editor in use" }
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    if ((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $version) {
        throw "Select a compatible build before capturing"
    }
    python "$PSScriptRoot\sky_project.py" --stage $Mode
    if ($LASTEXITCODE) { throw "Inspect sky project" }
    if ($Mode -eq "Blocks") {
        $log="$dest\Import.log"
        $self=Get-Process -Id $PID
        $priority=$self.PriorityClass
        try {
            $self.PriorityClass="BelowNormal"
            & "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$trial\Contention.uproject" -run=pythonscript "-script=$PSScriptRoot\sky_import.py" -unattended -nosplash -nosound -RenderOffscreen "-abslog=$log" $off
        } finally { $self.PriorityClass=$priority }
        if ($LASTEXITCODE -or -not (Select-String -LiteralPath $log -SimpleMatch "Checked five skyline plots") -or
            (Select-String -LiteralPath $log -Pattern $bad)) {throw "Check $log"}
        (Get-FileHash "$dest\report.json").Hash | Set-Content "$dest\report.sha256"
    }
    . "$trial\tools\unreal\ContentionCapture.ps1"
    $settings=Get-Content "$PSScriptRoot\daylight.json" -Raw | ConvertFrom-Json
    $poses=[ordered]@{}
    foreach ($p in $settings.City.poses.PSObject.Properties) {$poses[$p.Name]=$p.Value}
    $poses+= [ordered]@{
        district150="-7 36 -57"
        gardens90="-13 43 -116"
        yards="-32 1 33 -21 -70 80"
        west="-41 12 21 -7 -137 67"
        stair="1 23 17 -5 -141 66"
        mill="-7 19 9.4 1 -34 68"
        estate="21 18 24 -10 -49 54"
        crown="22 48 22 -6 -134 60"
        balcony="-10.6 63.4 21.7 4 -78 70"
        roof="-18 57 47 -28 -63 80"
        gable="18 27 9 4 -110 72"
    }
    (Get-FileHash "$PSScriptRoot\daylight.json").Hash | Set-Content "$dest\settings.sha256"
    $schedule=@("1=showhud","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
        "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0")
    $names=@()
    $t=3
    foreach ($light in "cloud","sun") {
        $schedule+="$t=Contention.LightRig $($settings.$light) $($settings.City.$light)"
        $t+=2
        foreach ($key in $poses.Keys) {
            $tag=$light+"_"+$key
            $names+=$tag
            if ($key -match '^(?:game|district|gardens)(\d+)$') {
                $schedule+="$t=Contention.CameraGame $($Matches[1])"
                $schedule+="$($t+0.35)=Contention.CameraLook $($poses[$key])"
                $t+=1.5
            } else {$schedule+="$t=Contention.CameraMatch $($poses[$key])"}
            $write=("$dest\$tag.json").Replace("\","/")
            $schedule+="$($t+2.1)=Contention.CameraWrite $write"
            $schedule+="$($t+2.45)=Shot"
            $t+=3
        }
    }
    Invoke-ContentionCapture -Name $Mode -Level BenchmarkCourtWorks -Out $dest -Engine $Engine -Scalability 3 -LightPreset overcast -GameArgs @($off,"-NoTextureStreaming") -Schedule $schedule -ShotNames $names -Seconds ([int]$t+3) -LogPattern "Battle view done|Error:" | Select-Object ExitCode,WallSeconds,PeakMemoryMB
    if (Select-String -LiteralPath "$dest\$Mode.log" -Pattern $bad) {throw "Check $Mode.log"}
    (Get-FileHash "$PSCommandPath").Hash | Set-Content "$dest\script.sha256"
    (Get-FileHash "$trial\Binaries\Win64\UnrealEditor-Contention.dll").Hash | Set-Content "$dest\runtime.sha256"
    (Get-FileHash "$trial\Content\Maps\BenchmarkCourtWorks.umap").Hash | Set-Content "$dest\map.sha256"
} finally {
    $lock.Delete($false)
}
