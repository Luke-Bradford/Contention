# Three private mesh imports, then a separate read-only commandlet.
param([ValidateSet("Import","Readback")][string]$Mode="Readback",[string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Field\Rose\Sills\Check"
$trial="$work\Trial"
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) {throw "Editor in use"}
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    if ((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $version) {throw "Check runtime"}
    $log="$work\$Mode.log"
    $off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge"
    $self=Get-Process -Id $PID
    $priority=$self.PriorityClass
    try {
        $self.PriorityClass="BelowNormal"
        & "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$trial\Contention.uproject" -run=pythonscript "-script=$PSScriptRoot\sill_import.py" -unattended -nosplash -nosound -RenderOffscreen "-abslog=$log" $off "-Sill$Mode"
    } finally { $self.PriorityClass=$priority }
    if ($LASTEXITCODE -or -not (Select-String -LiteralPath $log -SimpleMatch "Verified three sill models $Mode") -or
        (Select-String -LiteralPath $log -Pattern ': Error:|LogMaterial: Warning|Failed to compile Material')) {throw "Check $log"}
} finally {
    $lock.Delete($false)
}
