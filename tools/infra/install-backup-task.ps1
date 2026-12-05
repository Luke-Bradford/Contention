#Requires -Version 7.0
#Requires -RunAsAdministrator
<#
.SYNOPSIS
    Installs backup.ps1 as a nightly Task Scheduler job on the home server.

.DESCRIPTION
    Copies backup.ps1 to C:\ProgramData\Contention\ and schedules THAT copy to
    run daily as SYSTEM. The task never runs the script from the git working
    tree, so checking out a branch cannot change what runs as SYSTEM. Re-run
    this installer after backup.ps1 changes on main.

    The installed folder is locked to SYSTEM + Administrators: a script that
    runs as SYSTEM must not be writable by standard users.

.EXAMPLE
    pwsh -File tools\infra\install-backup-task.ps1 -Destination V:\backups\contention
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Destination,
    [string]$At = '03:00',
    [ValidateRange(1, 365)][int]$Keep = 14,
    [string]$TaskName = 'Contention nightly backup'
)

$ErrorActionPreference = 'Stop'
$installDir = Join-Path $env:ProgramData 'Contention'
$script = Join-Path $installDir 'backup.ps1'

New-Item -ItemType Directory -Force $installDir | Out-Null
icacls $installDir /inheritance:r /grant:r 'SYSTEM:(OI)(CI)F' 'BUILTIN\Administrators:(OI)(CI)F' | Out-Null
Copy-Item -Path (Join-Path $PSScriptRoot 'backup.ps1') -Destination $script -Force

New-Item -ItemType Directory -Force $Destination | Out-Null
icacls $Destination /inheritance:r /grant:r 'SYSTEM:(OI)(CI)F' 'BUILTIN\Administrators:(OI)(CI)F' | Out-Null

$pwsh = (Get-Command pwsh).Source
$action = New-ScheduledTaskAction -Execute $pwsh `
    -Argument "-NoProfile -NonInteractive -ExecutionPolicy Bypass -File `"$script`" -Destination `"$Destination`" -Keep $Keep"
$trigger = New-ScheduledTaskTrigger -Daily -At $At
$principal = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 6) `
    -MultipleInstances IgnoreNew -AllowStartIfOnBatteries
Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Principal $principal `
    -Settings $settings -Description 'Perforce checkpoint + archives and git bundle to the backup disk (tools/infra/backup.ps1).' `
    -Force | Out-Null

Write-Output "Installed '$TaskName': daily at $At as SYSTEM -> $Destination (keep $Keep)"
Write-Output "Run now:  Start-ScheduledTask -TaskName '$TaskName'"
