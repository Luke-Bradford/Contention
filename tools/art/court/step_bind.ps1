# Set the existing role-zero kit materials in the disposable fitted copy only.
param([ValidateSet("Check")][string]$Mode="Check",[string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Field\Bracken\Steps\Fitted"
$trial="$work\Trial"
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge"
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) { throw "Editor in use" }
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw | ConvertFrom-Json).BuildId
    if ((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw | ConvertFrom-Json).BuildId -ne $version) {
        throw "Check the private build"
    }
    python "$PSScriptRoot\step_fitted.py" --stage
    if ($LASTEXITCODE) { throw "Check the private motion project" }
    $log="$work\Bind.log"
    $self=Get-Process -Id $PID
    $priority=$self.PriorityClass
    try {
        $self.PriorityClass="BelowNormal"
        & "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$trial\Contention.uproject" -run=pythonscript "-script=$PSScriptRoot\step_bind.py" -unattended -nosplash -nosound -RenderOffscreen "-abslog=$log" $off
    } finally { $self.PriorityClass=$priority }
    if ($LASTEXITCODE -or -not (Select-String -LiteralPath $log -SimpleMatch "Checked the two existing fitted bodies and kit materials") -or
        (Select-String -LiteralPath $log -SimpleMatch ": Error:")) {throw "Check $log"}
    python "$PSScriptRoot\step_fitted.py"
    if ($LASTEXITCODE) {throw 'Check the trial clothing'}
} finally {
    $lock.Delete($false)
}
