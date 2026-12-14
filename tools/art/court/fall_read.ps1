# Read back the five saved meshes after the two Battle runs.
param([string]$Engine="D:\UE\5.8",[ValidateSet("Registry","Pair","Reopen")][string]$Mode="Registry")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Field\Fall\Mortar"
$file="fall_registry.py"
if ($Mode -ne "Registry") {
    $work="$root\Saved\Court\Field\Fall\Timber"
    $file="fall_pair.py"
    $env:TIMBER_MODE=$Mode
}
$trial="$work\Trial"
$log="$work\$Mode.log"
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge"
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) {throw "Editor in use"}
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    if ((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $version) {
        throw "Select matching runtime"
    }
    $required="Verified Fall package graph"
    if ($Mode -eq "Registry") {
        python "$PSScriptRoot\fall_project.py"
    } else {
        $required="Verified Timber $Mode"
        python "$PSScriptRoot\fall_timber.py" $Mode
    }
    if ($LASTEXITCODE) {throw "Check trial"}
    $self=Get-Process -Id $PID
    $priority=$self.PriorityClass
    try {
        $self.PriorityClass="BelowNormal"
        # The static mesh and asset editor subsystems require the full editor.
        $launch=if ($Mode -eq "Registry") {
            @("-run=pythonscript","-script=$PSScriptRoot\$file","-nullrhi")
        } else {
            @("-ExecutePythonScript=$PSScriptRoot\$file","-RenderOffscreen","-NoAutoSave","-NoRestoreOpenAssetTabs")
        }
        & "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$trial\Contention.uproject" @launch -unattended -nop4 -nosplash -nosound "-abslog=$log" $off
    } finally { $self.PriorityClass=$priority }
    if ($LASTEXITCODE -or -not (Select-String -LiteralPath $log -SimpleMatch $required) -or
        (Select-String -LiteralPath $log -Pattern ': Error:|LoadErrors: While trying to load package|FPackageName: Skipped package /Game/')) {
        throw "Inspect $log"
    }
} finally { $lock.Delete($false) }
