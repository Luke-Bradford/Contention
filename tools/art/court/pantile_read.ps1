# Read the pantile asset in a clean commandlet.
param([string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Field\Pantile"
$file="pantile_registry.py"
$trial="$work\Trial"
$log="$work\Registry.log"
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge"
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) {throw "Editor in use"}
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    if ((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $version) {
        throw "Select matching runtime"
    }
    $required="Verified pantile package graph"
    python "$PSScriptRoot\pantile_project.py" --select Laid
    if ($LASTEXITCODE) {throw "Check pantile study"}
    $self=Get-Process -Id $PID
    $priority=$self.PriorityClass
    try {
        $self.PriorityClass="BelowNormal"
        $launch=@("-run=pythonscript","-script=$PSScriptRoot\$file","-nullrhi")
        & "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$trial\Contention.uproject" @launch -unattended -nop4 -nosplash -nosound "-abslog=$log" $off
    } finally { $self.PriorityClass=$priority }
    if ($LASTEXITCODE -or -not (Select-String -LiteralPath $log -SimpleMatch $required) -or
        (Select-String -LiteralPath $log -Pattern ': Error:|LoadErrors: While trying to load package|FPackageName: Skipped package /Game/')) {
        throw "Inspect $log"
    }
} finally { $lock.Delete($false) }
