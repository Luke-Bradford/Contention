# Import the cab step and door paint in the private Battle copy.
param([ValidateSet("Current","Other","Tyre")][string]$Mode="Current",[string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Field\Footboard\$Mode"
$trial="$work\Trial"
$dest=$work
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge"
$bad=': Error:|LogMaterial: Warning|Failed to compile Material|LoadErrors: While trying to load package|FPackageName: Skipped package /Game/|LightRig: (ignoring|unknown key|the level lacks)'
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) { throw "Editor in use" }
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    if ((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $version) {
        throw "Select a compatible build before capturing"
    }
    python "$PSScriptRoot\footboard_project.py" $Mode --initial
    if ($LASTEXITCODE) { throw "Check vehicle project" }
    $log="$dest\Import.log"
    $self=Get-Process -Id $PID
    $priority=$self.PriorityClass
    try {
        $self.PriorityClass="BelowNormal"
        & "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$trial\Contention.uproject" -run=pythonscript "-script=$PSScriptRoot\footboard_import.py" -unattended -nosplash -nosound -RenderOffscreen "-abslog=$log" $off
    } finally { $self.PriorityClass=$priority }
    if ($LASTEXITCODE -or -not (Select-String -LiteralPath $log -SimpleMatch "Verified cab step and door paint") -or
        (Select-String -LiteralPath $log -Pattern $bad)) {throw "Check $log"}
    python "$PSScriptRoot\footboard_project.py" $Mode
    if ($LASTEXITCODE) { throw "Check staged vehicle" }
} finally {
    $lock.Delete($false)
}
