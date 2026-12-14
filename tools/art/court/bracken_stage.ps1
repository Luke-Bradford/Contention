# Stage the two bracken sections in a private Battle copy.
param([string]$Engine="D:\UE\5.8")
$Mode="Wood"
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Field\Bracken\Wood"
$trial="$work\Trial"
$day=Get-Content "$PSScriptRoot\daylight.json" -Raw | ConvertFrom-Json
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge"
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) { throw "Editor in use" }
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    if ((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $version) {
        throw "Pin a matching build before capturing"
    }
    $bad=': Error:|LogMaterial: Warning|Failed to compile Material|LoadErrors: While trying to load package|FPackageName: Skipped package /Game/'
    python "$PSScriptRoot\bracken_project.py" --initial
    if($LASTEXITCODE){throw "Check terrain inputs"}
    $scriptName="bracken_import"
    $success="Verified the two bracken meshes and southern verge"
    $log="$work\Import.log"
    $self=Get-Process -Id $PID
    $priority=$self.PriorityClass
    try {
        $self.PriorityClass="BelowNormal"
        & "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$trial\Contention.uproject" -run=pythonscript "-script=$PSScriptRoot\$scriptName.py" -unattended -nosplash -nosound -RenderOffscreen "-abslog=$log" $off
    } finally { $self.PriorityClass=$priority }
    if ($LASTEXITCODE -or -not (Select-String -LiteralPath $log -SimpleMatch $success) -or
        (Select-String -LiteralPath $log -Pattern $bad)) {throw "Check $log"}
    python "$PSScriptRoot\bracken_project.py"
    if($LASTEXITCODE){throw "Check parent"}
} finally { $lock.Delete($false) }
