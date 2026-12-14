# Compare the same planted houses with and without site-specific approaches in a private level.
param([ValidateSet("Control","Import","Frontage")][string]$Mode="Frontage",[string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Field\Frontage"
$trial=if ($Mode -eq "Control") {"$root\Saved\Court\Field\Bloom\Trial"} else {"$work\Trial"}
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
        python "$PSScriptRoot\frontage_project.py" --importing
        if ($LASTEXITCODE) {throw "Check trial"}
        $log="$work\Import.log"
        $self=Get-Process -Id $PID
        $priority=$self.PriorityClass
        try {
            $self.PriorityClass="BelowNormal"
            & "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$trial\Contention.uproject" -run=pythonscript "-script=$PSScriptRoot\frontage_import.py" -unattended -nosplash -nosound -RenderOffscreen "-abslog=$log" $off
        } finally { $self.PriorityClass=$priority }
        if ($LASTEXITCODE -or -not (Select-String -LiteralPath $log -SimpleMatch "Verified both Frontage gardens") -or
            (Select-String -LiteralPath $log -Pattern $bad)) {throw "Check $log"}
        (Get-FileHash "$work\packages.json").Hash | Set-Content "$work\packages.sha256"
        return
    }
    if ($Mode -eq "Control") {
        python "$PSScriptRoot\frontage_project.py" --importing
    } else {
        python "$PSScriptRoot\frontage_project.py"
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
        front="513.5 477.7 1.64 2 25.8 64"
        walk="519.24 470.24 1.56 -9 -7 65"
        returnWall="528.4 481.25 2.1 -7 94 64"
        pinkGarden="518.5 482.5 8.4 -29.5 39 62"
        yard="538 482 3.7 -11 155 60"
        corner="515.22 524.84 1.62 0 -28 67"
        steps="522.04 531.97 1.55 -9 4 64"
        along="523.8 543.05 1.84 -5 68 62"
        side="529.7 521.43 1.81 -6 -96 57"
        cornerGarden="516.6 540.9 9.1 -29 42 59"
        grocer="519.25 501.7 1.38 -5 8 71"
        repeat="522.04 531.97 1.55 -9 4 64"
        frontSun="513.5 477.7 1.64 2 25.8 64"
        pinkGardenSun="518.5 482.5 8.4 -29.5 39 62"
        cornerGardenSun="516.6 540.9 9.1 -29 42 59"
        stepsSun="522.04 531.97 1.55 -9 4 64"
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
