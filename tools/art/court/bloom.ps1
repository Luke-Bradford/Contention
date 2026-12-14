# Compare identical Battle houses with only the attached plant geometry and its material changed.
param([ValidateSet("Control","Import","Bloom")][string]$Mode="Bloom",[string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Field\Bloom"
$trial=if ($Mode -eq "Control") {"$work\Original\Trial"} else {"$work\Trial"}
$dest="$work\$Mode"
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge"
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
$bad=': Error:|LogMaterial: Warning|Failed to compile Material|LoadErrors: While trying to load package|FPackageName: Skipped package /Game/|LightRig: (ignoring|unknown key|the level lacks)'
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) { throw "Editor in use" }
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    if ((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $version) {
        throw "Select matching runtime"
    }
    if ($Mode -eq "Import") {
        python "$PSScriptRoot\bloom_project.py" --importing
        if ($LASTEXITCODE) {throw "Check trial"}
        $log="$work\Import.log"
        $self=Get-Process -Id $PID
        $priority=$self.PriorityClass
        try {
            $self.PriorityClass="BelowNormal"
            & "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$trial\Contention.uproject" -run=pythonscript "-script=$PSScriptRoot\bloom_import.py" -unattended -nosplash -nosound -RenderOffscreen "-abslog=$log" $off
        } finally { $self.PriorityClass=$priority }
        if ($LASTEXITCODE -or -not (Select-String -LiteralPath $log -SimpleMatch "Verified both Bloom houses") -or
            (Select-String -LiteralPath $log -Pattern $bad)) {throw "Check $log"}
        (Get-FileHash "$work\packages.json").Hash | Set-Content "$work\packages.sha256"
        return
    }
    if ($Mode -eq "Control") {
        python "$PSScriptRoot\bloom_project.py" --importing
    } else {
        python "$PSScriptRoot\bloom_project.py"
    }
    if ($LASTEXITCODE) {throw "Check isolated project"}
    [void][IO.Directory]::CreateDirectory($dest)
    $hashes=[ordered]@{}
    foreach ($file in @("Binaries/Win64/UnrealEditor-Contention.dll","Content/Maps/Battle.umap","Config/DefaultGame.ini",
           "data/maps/greybox_01/scenario_slice.json","data/maps/greybox_01/map.json","data/maps/greybox_01/dressing.json",
           "tools/unreal/ContentionCapture.ps1","Content/Environment/Buildings/Meshes/SM_village_house_5.uasset",
           "Content/Environment/Buildings/Meshes/SM_village_house_4.uasset")) {
        $hashes[$file]=(Get-FileHash -LiteralPath "$trial\$file").Hash.ToLowerInvariant()
    }
    . "$trial\tools\unreal\ContentionCapture.ps1"
    $day=Get-Content "$PSScriptRoot\daylight.json" -Raw | ConvertFrom-Json
    $schedule=@("1=showhud","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
        "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0",
        "2=Contention.LightRig $($day.cloud) $($day.Village.cloud)")
    $poses=[ordered]@{
        game150="538 530 36"; game90="538 530 36"; game40="538 530 36"
        game150Car="535 472 36"; game90Car="535 472 36"; game40Car="535 472 36"
        front="511.6 487.4 2.03 4.8 34 54"
        porch="518.37 472.66 1.78 -1.4 12 52"
        tin="522.37 476.98 1.45 -3.0 31.5 38"
        sills="526.54 484.33 3.37 -1.25 65.3 57"
        ivy="529.2 479.67 4.33 -5.4 70 43"
        grass="527.92 479.36 4.31 -5.4 94.55 37"
        west="512.4 540.8 1.88 5.8 20.5 56"
        entry="522.68 531.1 1.6 2.05 -5 57"
        face="524.73 536.425 1.73 -0.9 23.35 39"
        side="535.24 522.72 1.52 -3.9 -57.68 43"
        north="525.715 538.725 1.73 -0.9 48.3 39"
        grocer="519.25 501.7 1.38 -5 8 71"
        repeat="524.73 536.425 1.73 -0.9 23.35 39"
        frontSun="511.6 487.4 2.03 4.8 34 54"
        faceSun="524.73 536.425 1.73 -0.9 23.35 39"
        sillsSun="526.54 484.33 3.37 -1.25 65.3 57"
        game40Sun="538 530 36"
        game40CarSun="535 472 36"
    }
    $t=5
    foreach ($key in $poses.Keys) {
        if ($key -eq "frontSun") {
            $schedule+="$t=Contention.LightRig $($day.sun) $($day.Village.sun)"
            $t+=2
        }
        if ($key -match '^game(\d+)') {
            $schedule+="$t=Contention.CameraGame $($Matches[1])"
            $schedule+="$($t+0.35)=Contention.CameraLook $($poses[$key])"
            $t+=1.5
        } else {
            $schedule+="$t=Contention.CameraMatch $($poses[$key])"
        }
        $write=("$dest\$key.json").Replace("\","/")
        $schedule+="$($t+2.0)=Contention.CameraWrite $write"
        $schedule+="$($t+2.35)=Shot"
        $t+=3
    }
    $run=Invoke-ContentionCapture -Name $Mode -Out $dest -Engine $Engine -Scalability 2 -LightPreset overcast -GameArgs @($off,"-ContentionScenario=slice","-ContentionNoFog","-NoTextureStreaming") -Schedule $schedule -ShotNames @($poses.Keys) -Seconds ([int]$t+2) -LogPattern "Battle view done|Map view: props|Error:"
    if ($run.ExitCode -or (Select-String -LiteralPath "$dest\$Mode.log" -Pattern $bad)) {throw "Check $Mode.log"}
    $hashes | ConvertTo-Json | Set-Content -Encoding ascii "$dest\files.json"
    (Get-FileHash -LiteralPath "$PSCommandPath").Hash | Set-Content "$dest\script.sha256"
    $run | Select-Object ExitCode,WallSeconds,PeakMemoryMB
} finally {
    $lock.Delete($false)
}
