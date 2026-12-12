#Requires -Version 7.0
<#
.SYNOPSIS
    Nightly backup of Contention's two stores (ADR-0006): the Perforce server
    (binary assets) and the git repository (code, data, docs).

.DESCRIPTION
    1. Perforce: takes a checkpoint with `p4d -jc -Z` (consistent snapshot of
       the metadata, gzip-compressed, and rotates the journal), then copies
       checkpoints, rotated journals and the versioned-file archives to the
       destination. Live db.* files are never copied: they are not consistent
       on disk; the checkpoint is what restores them.
    2. Git: `git bundle create --all` of the local repository (all branches and
       tags, including work not pushed yet).
    3. Content: copies the Unreal `Content/` folder of the main checkout
       (git-ignored, and not in Perforce until the depot is populated) into
       one of two folders, `content-a` and `content-b`. Each run overwrites
       the one without a `<name>.complete` marker, else the one whose marker
       is older, and writes the marker only after the copy succeeds. The
       newest complete copy is never the one being written; history is one
       run deep.
    4. Rotation: keeps the newest -Keep checkpoints (in P4ROOT and in the
       backup) and the newest -Keep git bundles.

    Archives are copied with robocopy /E, never /MIR: deleting a file on the
    server must not delete it from the backup.

    Restore (Perforce): stop the service, empty a new P4ROOT, copy the depot
    archive folders back, then `p4d -r <root> -jr -z checkpoint.N.gz` followed
    by every later journal (`p4d -r <root> -jr journal.N`). Restore (git):
    `git clone <bundle> Contention`. Restore (Content): copy the generation with the
    newer `.complete` marker back to `<checkout>\Content`.

    Exit code 0 = everything succeeded; 1 = at least one step failed (details
    in the log). Designed to run as SYSTEM from Task Scheduler; see
    install-backup-task.ps1.

.EXAMPLE
    pwsh -File backup.ps1 -Destination V:\backups\contention
#>
# The path parameters are used inside the scriptblocks passed to Invoke-Step,
# which the analyzer's unused-parameter rule cannot see into.
[Diagnostics.CodeAnalysis.SuppressMessageAttribute('PSReviewUnusedParameter', '', Justification = 'Used in Invoke-Step scriptblocks')]
[CmdletBinding()]
param(
    [string]$P4Root = 'D:\Contention\perforce',
    [string]$P4d = 'C:\Program Files\Perforce\Server\p4d.exe',
    [string]$RepoPath = 'D:\Repos\Contention',
    [string]$Git = 'C:\Program Files\Git\cmd\git.exe',
    [string]$ContentPath = '',
    [Parameter(Mandatory)][string]$Destination,
    [ValidateRange(1, 365)][int]$Keep = 14
)

$ErrorActionPreference = 'Stop'
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$logDir = Join-Path $Destination 'logs'
New-Item -ItemType Directory -Force $logDir | Out-Null
$log = Join-Path $logDir "backup-$stamp.log"
$failures = [System.Collections.Generic.List[string]]::new()

function Add-BackupLog([string]$Message) {
    $line = '{0:yyyy-MM-dd HH:mm:ss} {1}' -f (Get-Date), $Message
    Add-Content -Path $log -Value $line
    Write-Information $line -InformationAction Continue
}

function Invoke-Step([string]$Name, [scriptblock]$Body) {
    Add-BackupLog "== $Name"
    try {
        & $Body
        Add-BackupLog "   ok"
    } catch {
        Add-BackupLog "   FAILED: $_"
        $failures.Add($Name)
    }
}

# Throw unless only SYSTEM, Administrators and the item's owner can write
# $Path. Deny entries are ignored (they only narrow access).
function Assert-TrustedWriterOnly([string]$Path) {
    $acl = Get-Acl -LiteralPath $Path
    $trusted = @('S-1-5-18', 'S-1-5-32-544') # SYSTEM, BUILTIN\Administrators
    $ownerSid = ([Security.Principal.NTAccount]$acl.Owner).Translate([Security.Principal.SecurityIdentifier]).Value
    $writeRights = [Security.AccessControl.FileSystemRights]'Write, Modify, FullControl, ChangePermissions, TakeOwnership'
    foreach ($rule in $acl.GetAccessRules($true, $true, [Security.Principal.SecurityIdentifier])) {
        if ($rule.AccessControlType -ne 'Allow') { continue }
        if (($rule.FileSystemRights -band $writeRights) -eq 0) { continue }
        $sid = $rule.IdentityReference.Value
        if ($sid -in $trusted -or $sid -eq $ownerSid) { continue }
        $name = try { $rule.IdentityReference.Translate([Security.Principal.NTAccount]).Value } catch { $sid }
        throw "$Path is writable by $name; running git as SYSTEM on it would let that account run code as SYSTEM. Restrict the repo ACL to SYSTEM, Administrators and its owner."
    }
}

# Keep the newest $Count files matching $Filter in $Dir (by modification
# time), delete the rest. Honours -WhatIf.
function Remove-Oldest {
    [CmdletBinding(SupportsShouldProcess)]
    param([string]$Dir, [string]$Filter, [int]$Count)
    if (-not (Test-Path $Dir)) { return }
    $files = Get-ChildItem -Path $Dir -Filter $Filter -File | Sort-Object LastWriteTimeUtc -Descending
    foreach ($f in ($files | Select-Object -Skip $Count)) {
        if ($PSCmdlet.ShouldProcess($f.FullName, 'Remove old backup file')) {
            Remove-Item -LiteralPath $f.FullName -Force
            Add-BackupLog "   pruned $($f.Name)"
        }
    }
}

Add-BackupLog "Contention backup -> $Destination (keep $Keep)"

Invoke-Step 'Perforce checkpoint' {
    if (-not (Test-Path $P4d)) { throw "p4d not found at $P4d" }
    if (-not (Test-Path $P4Root)) { throw "P4ROOT not found at $P4Root" }
    # -J must match the service's P4JOURNAL so the right journal is rotated.
    $out = & $P4d -r $P4Root -J (Join-Path $P4Root 'journal') -jc -Z 2>&1
    $out | ForEach-Object { Add-BackupLog "   $_" }
    if ($LASTEXITCODE -ne 0) { throw "p4d -jc exited $LASTEXITCODE" }
}

Invoke-Step 'Perforce copy (checkpoints, journals, archives)' {
    $target = Join-Path $Destination 'p4root'
    New-Item -ItemType Directory -Force $target | Out-Null
    # /E copy subfolders, keep extras in the target. /XF db.* skips live tables;
    # the active journal, monfile.mem (live shared memory) and server.locks
    # are skipped as they change under us and are not needed to restore.
    $rcArgs = @($P4Root, $target, '/E', '/COPY:DAT', '/DCOPY:DAT', '/R:2', '/W:5', '/NP', '/NFL', '/NDL',
        '/XF', 'db.*', 'journal', 'monfile.mem', '/XD', 'logs', 'server.locks')
    $out = & robocopy @rcArgs 2>&1
    $out | Where-Object { $_.Trim() } | Select-Object -Last 12 | ForEach-Object { Add-BackupLog "   $_" }
    # robocopy: 0-7 = success (bit flags for copied/extra/mismatched), >= 8 = failure.
    if ($LASTEXITCODE -ge 8) { throw "robocopy exited $LASTEXITCODE" }
}

Invoke-Step 'Git bundle' {
    if (-not (Test-Path (Join-Path $RepoPath '.git'))) { throw "no git repository at $RepoPath" }
    $target = Join-Path $Destination 'git'
    New-Item -ItemType Directory -Force $target | Out-Null
    $bundle = Join-Path $target "contention-$stamp.bundle"

    # This runs as SYSTEM against a repo owned by another user, so git's
    # ownership check (CVE-2022-24765) has to be overridden with
    # safe.directory. That is only safe if nobody but SYSTEM, Administrators
    # and the repo's owner can change the repo's config: otherwise a key such
    # as core.fsmonitor would run attacker code as SYSTEM. Refuse if so.
    Assert-TrustedWriterOnly -Path (Join-Path $RepoPath '.git')
    Assert-TrustedWriterOnly -Path (Join-Path $RepoPath '.git\config')

    # Defense in depth: no system/global config, and every key that can make
    # git run a program is pinned on the command line (which beats repo config).
    $env:GIT_CONFIG_NOSYSTEM = '1'
    $env:GIT_CONFIG_GLOBAL = 'NUL'
    $safe = $RepoPath -replace '\\', '/'
    $gitArgs = @('-c', "safe.directory=$safe", '-c', 'core.fsmonitor=false', '-c', 'core.hooksPath=NUL',
        '-c', 'core.sshCommand=', '-c', 'core.alternateRefsCommand=', '-c', 'core.pager=cat',
        '-c', 'protocol.ext.allow=never', '-c', 'gpg.program=', '-c', 'credential.helper=',
        '-C', $RepoPath)
    $out = & $Git @gitArgs bundle create $bundle --all 2>&1
    $out | ForEach-Object { Add-BackupLog "   $_" }
    if ($LASTEXITCODE -ne 0) { throw "git bundle exited $LASTEXITCODE" }
    $verify = & $Git @gitArgs bundle verify $bundle 2>&1
    if ($LASTEXITCODE -ne 0) { throw "git bundle verify failed: $verify" }
    Add-BackupLog ("   {0} ({1:N1} MB, verified)" -f (Split-Path $bundle -Leaf), ((Get-Item $bundle).Length / 1MB))
}

Invoke-Step 'Content copy' {
    $source = if ($ContentPath) { $ContentPath } else { Join-Path $RepoPath 'Content' }
    if (-not (Test-Path -LiteralPath $source -PathType Container)) { throw "Content folder not found at $source" }
    # An empty or wrong folder must not be mirrored over a good copy. Stops at the first asset found.
    # Skips what it cannot read, and junctions and links (robocopy /XJ skips them too).
    $walk = [System.IO.EnumerationOptions]@{ RecurseSubdirectories = $true; IgnoreInaccessible = $true
        AttributesToSkip = [System.IO.FileAttributes]::ReparsePoint }
    $probe = [System.IO.Directory]::EnumerateFiles($source, '*', $walk) |
        Where-Object { $_ -match '\.(uasset|umap)$' } | Select-Object -First 1
    if (-not $probe) { throw "no .uasset or .umap under $source; refusing to mirror it" }

    # Two generations. A generation is good only while its marker file
    # (beside it, not in it) exists; the marker holds the UTC time the copy
    # finished. Tonight's target is a generation with no marker (never
    # written, or a run that failed part way), else the one with the older
    # marker. The newest complete copy is therefore never the one written.
    $generations = foreach ($name in 'content-a', 'content-b') {
        $marker = Join-Path $Destination "$name.complete"
        # The time is read from the marker's text, not its file time; a marker that does not parse counts as none.
        $done = [datetime]::MinValue
        if (Test-Path -LiteralPath $marker) {
            $text = [string](Get-Content -LiteralPath $marker -TotalCount 1)
            $parsed = [datetime]::MinValue
            $style = [Globalization.DateTimeStyles]::RoundtripKind
            if ([datetime]::TryParseExact($text.Trim(), 'o', [Globalization.CultureInfo]::InvariantCulture, $style, [ref]$parsed)) { $done = $parsed }
        }
        [pscustomobject]@{ Name = $name; Marker = $marker; Done = $done }
    }
    $pick = $generations | Sort-Object Done, Name | Select-Object -First 1
    $target = Join-Path $Destination $pick.Name
    New-Item -ItemType Directory -Force $target | Out-Null
    if (Test-Path -LiteralPath $pick.Marker) { Remove-Item -LiteralPath $pick.Marker -Force }
    # /MIR here (unlike the Perforce archives): each generation is a snapshot
    # of the folder as it is. /XJ never follows a junction out of the folder.
    # Data only: nothing in the copied tree is executed.
    $rcArgs = @($source, $target, '/MIR', '/XJ', '/COPY:DAT', '/DCOPY:DAT', '/R:2', '/W:5', '/NP', '/NFL', '/NDL')
    $out = & robocopy @rcArgs 2>&1
    $out | Where-Object { $_.Trim() } | Select-Object -Last 12 | ForEach-Object { Add-BackupLog "   $_" }
    if ($LASTEXITCODE -ge 8) { throw "robocopy exited $LASTEXITCODE; $($pick.Name) is incomplete and has no marker" }
    Set-Content -LiteralPath $pick.Marker -Value (Get-Date).ToUniversalTime().ToString('o')
    Add-BackupLog "   $source -> $($pick.Name), complete (marker $($pick.Name).complete)"
}

Invoke-Step 'Rotation' {
    Remove-Oldest -Dir $P4Root -Filter 'checkpoint.*' -Count ($Keep * 2) # .gz + .md5 pairs
    Remove-Oldest -Dir (Join-Path $Destination 'p4root') -Filter 'checkpoint.*' -Count ($Keep * 2)
    Remove-Oldest -Dir (Join-Path $Destination 'git') -Filter 'contention-*.bundle' -Count $Keep
    Remove-Oldest -Dir $logDir -Filter 'backup-*.log' -Count ($Keep * 4)
}

if ($failures.Count -gt 0) {
    Add-BackupLog "FAILED steps: $($failures -join ', ')"
    exit 1
}
Add-BackupLog 'All steps succeeded.'
exit 0
