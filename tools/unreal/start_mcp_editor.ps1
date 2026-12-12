#Requires -Version 7.0
<#
.SYNOPSIS
    Starts the Unreal editor off-screen with the MCP server on localhost and waits until it answers (#757, #758).
.DESCRIPTION
    One editor at a time on the shared Content folder: this takes the lock directory (atomic create; fails if it exists) and
    records the process id and start time of the editor it started in -PidFile. -Stop ends only that process (same id, same
    start time, still an UnrealEditor) and removes the lock only when this script's own record exists; it never touches an
    editor or a lock that another session owns. The server has no authentication and binds to localhost only.
.EXAMPLE
    pwsh tools/unreal/start_mcp_editor.ps1 -Map /Game/Maps/ImporterProof
    pwsh tools/unreal/start_mcp_editor.ps1 -Stop
#>
param(
    [string]$Map = '/Game/Maps/Benchmark',
    [string]$Project = 'D:\Repos\Contention\Contention.uproject',
    [string]$Engine = 'D:\UE\5.8',
    [string]$Lock = 'D:\Repos\Contention\Saved\Court\Editor.lock',
    [string]$Log = 'D:\Contention\work\758\editor_mcp.log',
    [string]$PidFile = 'D:\Contention\work\758\editor_mcp.pid',
    [int]$Port = 8000,
    [int]$ReadySeconds = 360,
    [switch]$Stop
)
$ErrorActionPreference = 'Stop'
$client = Join-Path $PSScriptRoot 'ue_mcp.py'

# The editor this script started, if it is still that process; $null otherwise.
function Get-OwnEditor {
    if (-not (Test-Path -LiteralPath $PidFile)) { return $null }
    $rec = Get-Content -LiteralPath $PidFile -Raw | ConvertFrom-Json
    $p = Get-Process -Id $rec.pid -ErrorAction SilentlyContinue
    if ($p -and $p.ProcessName -eq 'UnrealEditor' -and $p.StartTime.ToUniversalTime().ToString('o') -eq $rec.started) { return $p }
    return $null
}

function Remove-OwnLock {
    # Only with our own record: the lock of another session is never removed. The directory must be empty (the protocol's rule).
    if ((Test-Path -LiteralPath $PidFile) -and (Test-Path -LiteralPath $Lock)) { Remove-Item -LiteralPath $Lock }
    Remove-Item -LiteralPath $PidFile -ErrorAction SilentlyContinue
}

if ($Stop) {
    if (-not (Test-Path -LiteralPath $PidFile)) { 'no editor of this script is recorded: nothing stopped, lock untouched'; exit 0 }
    $own = Get-OwnEditor
    if ($own) { $own | Stop-Process -Force; $own.WaitForExit(15000) | Out-Null; 'stopped the editor this script started' } else { 'the recorded editor is no longer running' }
    Remove-OwnLock
    'lock released'
    exit 0
}

if (Get-Process UnrealEditor -ErrorAction SilentlyContinue) { throw 'an Unreal editor is already running: wait' }
New-Item -ItemType Directory -Path $Lock -ErrorAction Stop | Out-Null             # atomic: throws if the lock exists
$p = $null
try {
    Remove-Item $Log -ErrorAction SilentlyContinue
    $editorArgs = @("`"$Project`"", $Map, '-ModelContextProtocolStartServer', "-ModelContextProtocolPort=$Port", '-RenderOffscreen',
        '-ResX=1920', '-ResY=1080', '-NoSplash', '-NoSound', '-unattended', '-nopause', "-abslog=$Log")
    $p = Start-Process -FilePath "$Engine\Engine\Binaries\Win64\UnrealEditor.exe" -ArgumentList $editorArgs -WindowStyle Hidden -PassThru
    @{ pid = $p.Id; started = $p.StartTime.ToUniversalTime().ToString('o'); map = $Map } | ConvertTo-Json | Set-Content -LiteralPath $PidFile
    $p.PriorityClass = 'BelowNormal'
    $env:UE_MCP_TIMEOUT = '5'                                                    # each readiness probe gives up after 5 s
    $clock = [Diagnostics.Stopwatch]::StartNew()
    while ($clock.Elapsed.TotalSeconds -lt $ReadySeconds) {
        Start-Sleep 4
        if ($p.HasExited) { throw "the editor exited with code $($p.ExitCode): see $Log" }
        python $client list *> $null                                              # ready = the server answered a tool call; no name is matched
        if ($LASTEXITCODE -eq 0) { "ready pid $($p.Id) map $Map"; exit 0 }
    }
    throw "the MCP server did not answer in $ReadySeconds seconds"
} catch {
    if ($p -and -not $p.HasExited) { $p | Stop-Process -Force }                    # only the process started above
    if (-not (Test-Path -LiteralPath $PidFile)) { Remove-Item -LiteralPath $Lock -ErrorAction SilentlyContinue } else { Remove-OwnLock }
    throw
}
