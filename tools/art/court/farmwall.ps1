# Keep camera timing identical for the farm wall before and after the stone changes.
param([ValidateSet("Control","Import","Wall")][string]$Mode="Wall",[string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Field\Farmwall"
$trial=if ($Mode -eq "Control") {"$root\Saved\Court\Field\Tilebed\Trial"} else {"$work\Trial"}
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
        python "$PSScriptRoot\farmwall_project.py" --importing
        if ($LASTEXITCODE) {throw "Check trial"}
        $log="$work\Import.log"
        $self=Get-Process -Id $PID
        $priority=$self.PriorityClass
        try {
            $self.PriorityClass="BelowNormal"
            & "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$trial\Contention.uproject" -run=pythonscript "-script=$PSScriptRoot\farmwall_import.py" -unattended -nosplash -nosound -RenderOffscreen "-abslog=$log" $off
        } finally { $self.PriorityClass=$priority }
        if ($LASTEXITCODE -or -not (Select-String -LiteralPath $log -SimpleMatch "Verified addressable farm stone") -or
            (Select-String -LiteralPath $log -Pattern $bad)) {throw "Check $log"}
        (Get-FileHash "$work\packages.json").Hash | Set-Content "$work\packages.sha256"
        return
    }
    if ($Mode -eq "Control") {
        python "$PSScriptRoot\farmwall_project.py" --importing
    } else {
        python "$PSScriptRoot\farmwall_project.py"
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
    (Get-FileHash "$trial\Content\Environment\Buildings\Meshes\SM_farm_barn.uasset").Hash | Set-Content "$dest\barn.sha256"
    foreach ($name in 'Concrete','Fieldstone') {
        (Get-FileHash "$trial\Content\Environment\Dressing\MI_$name.uasset").Hash | Set-Content "$dest\$name.sha256"
    }
    . "$trial\tools\unreal\ContentionCapture.ps1"
    $day=Get-Content "$PSScriptRoot\daylight.json" -Raw | ConvertFrom-Json
    $schedule=@("1=showhud","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
        "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0",
        "2=Contention.LightRig $($day.cloud) $($day.Village.cloud)")
    # Repeat all camera moves at their original times, including the repeat views.
    $poses=Get-Content "$PSScriptRoot\farmwall_views.json" -Raw | ConvertFrom-Json -AsHashtable
    $t=18
    foreach ($key in $poses.Keys) {
        if ($key -eq "courtSun") {
            $schedule+="$t=Contention.LightRig $($day.sun) $($day.Village.sun)"
            $t+=2
        }
        $pose=$poses[$key] -join ' '
        if ($key -match '^(?:game)(\d+)') {
            $schedule+="$t=Contention.CameraGame $($Matches[1])"
            $schedule+="$($t+0.35)=Contention.CameraLook $pose"
            $t+=1.5
        } else {
            $schedule+="$t=Contention.CameraMatch $pose"
        }
        $write=("$dest\$key.json").Replace("\","/")
        $schedule+="$($t+2.0)=Contention.CameraWrite $write"
        $schedule+="$($t+2.35)=Shot"
        $t+=3
    }
    (Get-FileHash -LiteralPath "$PSScriptRoot\farmwall_views.json").Hash | Set-Content "$dest\views.sha256"
    $run=Invoke-ContentionCapture -Name $Mode -Out $dest -Engine $Engine -Scalability 2 -LightPreset overcast -GameArgs @($off,"-ContentionScenario=slice","-ContentionNoFog","-NoTextureStreaming") -Schedule $schedule -ShotNames @($poses.Keys) -Seconds ([int]$t+2) -LogPattern "Battle view done|Map view: props|Error:"
    if ($run.ExitCode -or (Select-String -LiteralPath "$dest\$Mode.log" -Pattern $bad)) {throw "Check $Mode.log"}
    $hashes | ConvertTo-Json | Set-Content -Encoding ascii "$dest\files.json"
    (Get-FileHash -LiteralPath "$PSCommandPath").Hash | Set-Content "$dest\script.sha256"
    $run | Select-Object ExitCode,WallSeconds,PeakMemoryMB
} finally {
    $lock.Delete($false)
}
