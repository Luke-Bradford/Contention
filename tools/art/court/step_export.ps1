# Read-only animation inspection. One independent project, no renderer.
param([ValidateSet("Check")][string]$Mode="Check",[string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Field\Bracken\Steps"
$trial="$work\Trial"
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge"
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) { throw "Editor in use" }
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw | ConvertFrom-Json).BuildId
    if ((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw | ConvertFrom-Json).BuildId -ne $version) {
        throw "Check the private build"
    }
    python "$PSScriptRoot\step_project.py"
    if ($LASTEXITCODE) { throw "Check the private motion project" }
    $log="$work\Pose.log"
    $self=Get-Process -Id $PID
    $priority=$self.PriorityClass
    try {
        $self.PriorityClass="BelowNormal"
        & "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$trial\Contention.uproject" -run=pythonscript "-script=$PSScriptRoot\step_export.py" -unattended -nosplash -nosound -nullrhi -RenderOffscreen "-abslog=$log" $off
    } finally { $self.PriorityClass=$priority }
    if ($LASTEXITCODE -or -not (Select-String -LiteralPath $log -SimpleMatch "Read the installed movement on all eight private models") -or
        (Select-String -LiteralPath $log -SimpleMatch ": Error:")) {throw "Check $log"}
    foreach($team in 'adc_0','adc_1','adc_2','adc_3','edp_0','edp_1','edp_2','edp_3') {
        (Get-FileHash "$work\${team}_poses.json").Hash | Set-Content "$work\${team}_poses.sha256"
    }
} finally {
    $lock.Delete($false)
}
