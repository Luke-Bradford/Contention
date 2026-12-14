# Import two isolated candidates. Reject MikkTSpace diagnostics even at Display severity.
param([ValidateSet("Import","Probe")][string]$Mode="Import",[string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$work="$root\Saved\Court\Field\Bevel"
$trial="$work\Trial"
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge"
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) { throw "Editor in use" }
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    if ((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $version) {
        throw "Select matching runtime"
    }
    $log="$work\$Mode.log"
    $scriptFile="$PSScriptRoot\bevel_$($Mode.ToLowerInvariant()).py"
    $self=Get-Process -Id $PID
    $priority=$self.PriorityClass
    try {
        $self.PriorityClass="BelowNormal"
        & "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$trial\Contention.uproject" -run=pythonscript "-script=$scriptFile" -unattended -nosplash -nosound -RenderOffscreen "-abslog=$log" $off
    } finally { $self.PriorityClass=$priority }
    $bad=': Error:|LogMaterial: Warning|Failed to compile Material|degenerate tangent|nearly zero|LoadErrors: While trying to load package|FPackageName: Skipped package /Game/'
    if ($Mode -eq "Probe") {
        if ($LASTEXITCODE -or -not (Select-String -LiteralPath $log -SimpleMatch "Fallback sweep finished")) { throw "Check $log" }
        Select-String -LiteralPath $log -Pattern 'Testing proportion|nearly zero|degenerate tangent|LogPython: Triangles' | ForEach-Object { $_.Line }
        return
    }
    if ($LASTEXITCODE -or -not (Select-String -LiteralPath $log -SimpleMatch "Verified both bevel imports") -or
        (Select-String -LiteralPath $log -Pattern $bad)) { throw "Check $log" }
    (Get-FileHash "$work\result.json").Hash | Set-Content "$work\result.sha256"
} finally {
    $lock.Delete($false)
}
