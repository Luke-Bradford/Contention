# The second comparison keeps the first house in both frames.
param([ValidateSet("Control","Import","Rose","Linden")][string]$Mode="Rose",
      [string]$Engine="D:\UE\5.8",[ValidateSet("Rose","Linden")][string]$House="Rose")
$ErrorActionPreference="Stop"
if ($Mode -eq "Linden") {$House="Linden"}
if ($Mode -eq "Rose" -and $House -ne "Rose") {throw "Use -Mode Linden for the revised corner house"}
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Field\$House"
$trial=if ($Mode -ne "Control") {"$work\Trial"} elseif ($House -eq "Linden") {
    "$root\Saved\Court\Field\Rose\Trial"
} else {"$work\Original\Trial"}
$tool=$House.ToLowerInvariant()
$mesh=if ($House -eq "Rose") {"SM_village_house_4"} else {"SM_village_house_5"}
$windows=if ($House -eq "Rose") {29} else {31}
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
        if ($House -eq "Rose") {python "$PSScriptRoot\rose_fit.py"}
        else {python "$PSScriptRoot\linden_check.py"}
        if ($LASTEXITCODE) {throw "Check asymmetric footprint"}
        python "$PSScriptRoot\$($tool)_project.py" --importing
        if ($LASTEXITCODE) {throw "Check trial"}
        $log="$work\Import.log"
        $self=Get-Process -Id $PID
        $priority=$self.PriorityClass
        try {
            $self.PriorityClass="BelowNormal"
            & "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$trial\Contention.uproject" -run=pythonscript "-script=$PSScriptRoot\$($tool)_import.py" -unattended -nosplash -nosound -RenderOffscreen "-abslog=$log" $off
        } finally { $self.PriorityClass=$priority }
        if ($LASTEXITCODE -or -not (Select-String -LiteralPath $log -SimpleMatch "Verified $House materials and $windows window IDs") -or
            (Select-String -LiteralPath $log -Pattern $bad)) {throw "Check $log"}
        (Get-FileHash "$work\packages.json").Hash | Set-Content "$work\packages.sha256"
        return
    }
    if ($Mode -eq "Control") {
        python "$PSScriptRoot\$($tool)_project.py" --importing
    } else {
        python "$PSScriptRoot\$($tool)_project.py"
    }
    if ($LASTEXITCODE) {throw "Check isolated project"}
    [void][IO.Directory]::CreateDirectory($dest)
    $hashes=[ordered]@{}
    foreach ($file in @("Binaries/Win64/UnrealEditor-Contention.dll","Content/Maps/Battle.umap","Config/DefaultGame.ini",
           "data/maps/greybox_01/scenario_slice.json","data/maps/greybox_01/map.json","data/maps/greybox_01/dressing.json",
           "tools/unreal/ContentionCapture.ps1","Content/Environment/Buildings/Meshes/$mesh.uasset")) {
        $hashes[$file]=(Get-FileHash -LiteralPath "$trial\$file").Hash.ToLowerInvariant()
    }
    . "$trial\tools\unreal\ContentionCapture.ps1"
    $day=Get-Content "$PSScriptRoot\daylight.json" -Raw | ConvertFrom-Json
    $schedule=@("1=showhud","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
        "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0",
        "2=Contention.LightRig $($day.cloud) $($day.Village.cloud)")
    $poses=[ordered]@{
        game40="535 472 36"; game90="535 472 36"; game150="535 472 36"
        lane="503.45 490.2 1.66 -5.2 30 68"
        front="511.6 487.4 2.03 4.8 34 54"
        porch="518.37 472.66 1.78 -1.4 12 52"
        sills="526.54 484.33 3.37 -1.25 65.3 57"
        wing="555.3 455.687 2.31 3.8 -130.1 58"
        roof="510.35 489.72 16.72 -18.65 35.3 57"
        grocer="519.25 501.7 1.38 -5 8 71"
        frontSun="511.6 487.4 2.03 4.8 34 54"
        sillsSun="526.54 484.33 3.37 -1.25 65.3 57"
        game40Sun="535 472 36"
    }
    if ($House -eq "Linden") {
        $poses=[ordered]@{
            game40="538 530 36"; game90="538 530 36"; game150="538 530 36"
            west="512.4 540.8 1.88 5.8 20.5 56"
            entry="522.68 531.1 1.6 2.05 -5 57"
            rail="540.8 543.44 3.49 2.9 112.4 51"
            barn="554.8 520.66 2.04 4.1 -151.3 63"
            hip="517.62 543.7 16.92 -22.9 32 58"
            porch="518.37 472.66 1.78 -1.4 12 52"
            frontSun="512.4 540.8 1.88 5.8 20.5 56"
            railSun="540.8 543.44 3.49 2.9 112.4 51"
            game40Sun="538 530 36"
        }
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
