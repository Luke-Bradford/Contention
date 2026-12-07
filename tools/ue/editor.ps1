# Build and/or open the Contention Unreal project with an explicit engine path, so nothing depends on the
# machine-specific engine association (Contention.uproject keeps EngineAssociation empty on purpose).
#   pwsh tools/ue/editor.ps1            # build ContentionEditor, then open the editor
#   pwsh tools/ue/editor.ps1 -BuildOnly
#   pwsh tools/ue/editor.ps1 -SelfTest  # headless: load the map, run Contention.SimSelfTest, quit
param(
    [string]$Engine = "D:\UE\5.8",
    [switch]$BuildOnly,
    [switch]$SelfTest
)
$ErrorActionPreference = "Stop"
$project = (Resolve-Path "$PSScriptRoot/../../Contention.uproject").Path

& "$Engine\Engine\Build\BatchFiles\Build.bat" ContentionEditor Win64 Development "-Project=$project" -WaitMutex
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
if ($BuildOnly) { exit 0 }

if ($SelfTest) {
    $log = Join-Path (Split-Path $project) "Saved\Logs\selftest.log"
    Remove-Item $log -ErrorAction Ignore   # never read a previous run's result
    & "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" $project /Engine/Maps/Templates/OpenWorld -game -nullrhi `
        -unattended -nosplash -nosound "-ExecCmds=Contention.SimSelfTest,quit" -log "-abslog=$log" | Out-Null
    $code = $LASTEXITCODE
    $line = if (Test-Path $log) { Select-String -Path $log -Pattern "SimSelfTest seed" | Select-Object -Last 1 }
    if ($code -ne 0 -or -not $line) {
        Write-Error "SimSelfTest failed (editor exit $code); see $log" -ErrorAction Continue
        exit 1
    }
    Write-Output $line.Line
    exit 0
}

Start-Process "$Engine\Engine\Binaries\Win64\UnrealEditor.exe" -ArgumentList "`"$project`""
