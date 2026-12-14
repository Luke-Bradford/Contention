# Light-only trials in a sealed copy of two levels. Use plain shots for the art and EXRs for metering.
param([ValidateSet("Import","Probe","City","Village","MeterCity","MeterVillage","Tune")][string]$Mode="Import",
      [string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Daylight"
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
    if ($Mode -eq "Import") {
        python "$PSScriptRoot\day_project.py" --reset
        if ($LASTEXITCODE) { throw "Check daylight copy" }
        $log="$work\Import.log"
        $self=Get-Process -Id $PID
        $priority=$self.PriorityClass
        try {
            $self.PriorityClass="BelowNormal"
            & "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$trial\Contention.uproject" -run=pythonscript "-script=$PSScriptRoot\day_import.py" -unattended -nosplash -nosound -RenderOffscreen "-abslog=$log" $off
        } finally { $self.PriorityClass=$priority }
        if ($LASTEXITCODE -or -not (Select-String -LiteralPath $log -SimpleMatch "Checked both daylight maps") -or
            (Select-String -LiteralPath $log -Pattern $bad)) {throw "Check $log"}
        (Get-FileHash "$work\street.json").Hash | Set-Content "$work\street.sha256"
        return
    }
    python "$PSScriptRoot\day_project.py"
    if ($LASTEXITCODE) { throw "Daylight project changed" }
    . "$trial\tools\unreal\ContentionCapture.ps1"
    & "$PSScriptRoot\day_capture.ps1" -Mode $Mode -Trial $trial -Engine $Engine -Dest $dest -Off $off
    if (Select-String -LiteralPath "$dest\$Mode.log" -Pattern $bad) {throw "Check $Mode.log"}
    (Get-FileHash "$PSCommandPath").Hash | Set-Content "$dest\script.sha256"
    (Get-FileHash "$PSScriptRoot\day_capture.ps1").Hash | Set-Content "$dest\capture.sha256"
    (Get-FileHash "$trial\Binaries\Win64\UnrealEditor-Contention.dll").Hash | Set-Content "$dest\runtime.sha256"
    (Get-FileHash "$trial\Content\Maps\BenchmarkCourtWorks.umap").Hash | Set-Content "$dest\map.sha256"
} finally {
    $lock.Delete($false)
}
