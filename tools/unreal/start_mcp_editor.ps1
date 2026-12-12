#Requires -Version 7.0
<#
.SYNOPSIS
    Starts the Unreal editor off-screen with the MCP server on localhost and waits until it answers (#757, #758).
.DESCRIPTION
    One editor at a time on the shared Content folder: this takes the lock directory (atomic create; fails if it exists) and
    Stop-McpEditor in the same file releases it. The server has no authentication and binds to localhost only.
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
    [int]$Port = 8000,
    [switch]$Stop
)
$ErrorActionPreference = 'Stop'
$client = Join-Path $PSScriptRoot 'ue_mcp.py'
if ($Stop) {
    Get-Process UnrealEditor -ErrorAction SilentlyContinue | Stop-Process -Force
    Start-Sleep 3
    if (Test-Path -LiteralPath $Lock) { Remove-Item -LiteralPath $Lock }      # an empty directory; fails if someone put files in it
    'stopped, lock released'
    exit 0
}
if (Get-Process UnrealEditor -ErrorAction SilentlyContinue) { throw 'an Unreal editor is already running: wait' }
New-Item -ItemType Directory -Path $Lock -ErrorAction Stop | Out-Null             # atomic: throws if the lock exists
try {
    Remove-Item $Log -ErrorAction SilentlyContinue
    $editorArgs = @("`"$Project`"", $Map, '-ModelContextProtocolStartServer', "-ModelContextProtocolPort=$Port", '-RenderOffscreen',
        '-ResX=1920', '-ResY=1080', '-NoSplash', '-NoSound', '-unattended', '-nopause', "-abslog=$Log")
    $p = Start-Process -FilePath "$Engine\Engine\Binaries\Win64\UnrealEditor.exe" -ArgumentList $editorArgs -WindowStyle Hidden -PassThru
    $p.PriorityClass = 'BelowNormal'
    for ($i = 0; $i -lt 90; $i++) {
        Start-Sleep 4
        if ($p.HasExited) { throw "the editor exited with code $($p.ExitCode): see $Log" }
        $r = python $client list 2>$null
        if ("$r" -match 'SceneTools') { "ready pid $($p.Id) map $Map"; exit 0 }
    }
    throw 'the MCP server did not answer in six minutes'
} catch {
    Get-Process UnrealEditor -ErrorAction SilentlyContinue | Stop-Process -Force
    Remove-Item -LiteralPath $Lock -ErrorAction SilentlyContinue
    throw
}
