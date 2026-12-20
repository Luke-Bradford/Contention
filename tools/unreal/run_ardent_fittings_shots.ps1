# Codex's Ardent916 close-camera fittings on the ADC tank (#1175, ContentionFittings; tools/art/court/BREW.md "Ardent at close
# range"). Through the #461 launcher (off screen, low priority), on the look-dev level. Usage (PowerShell tool, repo root), after
# tools/unreal/setup_ardent_fittings.py:
#   & tools/unreal/run_ardent_fittings_shots.ps1 -Out D:\Contention\work\1175\stills -Set stills|frametime
#
# Contention.LookDevColumn adc_mbt 2 <Traverse> 1 then Contention.LookDev 0 0 stands two living tanks facing south at (0, 10) and
# (0, 22), the second's turret turned -Traverse degrees, and beside them at (16, 10), (16, 22) and (16, 34) the tank knocked out
# (Wreck13 burnt, turret seated), knocked out after immobilisation (disabled) and brewed up (turret_off, its turret thrown),
# every wreck's turret at the same traverse. The camera looks from the south-east (yaw -135: the tanks' front and left side).
# -Set stills (game camera at 18, 40 and 150 m, the heights BREW.md names and the strategic one):
#     live_<h>          the two living tanks: whole, and the turret traversed (the fittings turn with it)
#     wrecks_<h>        the three wrecks: knocked out, knocked out after immobilisation, brewed up
#     gun_18            the living tanks with the gun depressed 8 degrees (Contention.LookDevDrive 0 -8)
#     immob_18, immob_40  both living tanks immobilised (Contention.LookDevImmobilised 1: the lowered, rolled damaged models)
#     before_live_18, before_wrecks_18, before_live_40   the same with Contention.Fittings 0 (the tank as it was)
# -Set frametime (uncapped): Contention.LookDevColumn adc_mbt 8 <Traverse> 0, the column from 40 m and from 18 m looking at its
#   middle (0, 52), Contention.FrameWindow 8 s per height, with the fittings (f1) and without (f0, Contention.Fittings 0 and the
#   column built again), the order swapped on every other run; -Repeats runs; prints the median window mean, p95 and GPU mean.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("stills", "frametime")][string]$Set = "stills",
    [ValidateRange(-180, 180)][double]$Traverse = 120,
    [ValidateRange(1, 10)][int]$Repeats = 3,
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

$f = { param($t) $t.ToString("0.0#", [cultureinfo]::InvariantCulture) }
$column = "Contention.LookDevColumn adc_mbt 2 $(& $f $Traverse) 1"

if ($Set -eq "stills") {
    $at = @("9=showhud", "9.2=$column", "10=Contention.LookDev 0 0")
    $views = @()
    $t = 12.0
    # One view: camera on (x, y) at height h, the still 2.7 s later.
    $view = {
        param($x, $y, $h, $name)
        $script:at += "$(& $f $script:t)=Contention.CameraLook $x $y -135"
        $script:at += "$(& $f ($script:t + 0.3))=Contention.CameraGame $h"
        $script:at += "$(& $f ($script:t + 3.0))=Shot"
        $script:views += $name
        $script:t += 4.0
    }
    foreach ($h in @(18, 40, 150)) {
        & $view 0 16 $h "live_$h"
        & $view 16 22 $h "wrecks_$h"
    }
    $at += "$(& $f $t)=Contention.LookDevDrive 0 -8"
    & $view 0 16 18 "gun_18"
    $at += "$(& $f $t)=Contention.LookDevImmobilised 1"
    $at += "$(& $f ($t + 0.5))=Contention.LookDev 0 0"
    $t += 2.0
    & $view 0 16 18 "immob_18"
    & $view 0 16 40 "immob_40"
    $at += "$(& $f $t)=Contention.LookDevImmobilised 0"
    $at += "$(& $f ($t + 0.2))=Contention.Fittings 0"
    $at += "$(& $f ($t + 0.5))=Contention.LookDev 0 0"
    $t += 2.0
    & $view 0 16 18 "before_live_18"
    & $view 16 22 18 "before_wrecks_18"
    & $view 0 16 40 "before_live_40"
    $run = Invoke-ContentionCapture -Out $Out -Name "fittings" -Schedule $at -ShotNames $views -Seconds ([int]$t + 2) -LookDev `
        -LogPattern "Battle view: vehicle|look-dev column|LookDevColumn|LogMaterial|Error:" -Engine $Engine
    Write-Output "stills: $($run.Stills.Count) ($($views -join ', '))"
}
else {
    $results = @{}
    foreach ($r in 1..$Repeats) {
        $order = if ($r % 2) { @(1, 0) } else { @(0, 1) }
        $at = @("9=showhud", "9.2=Contention.LookDevColumn adc_mbt 8 $(& $f $Traverse) 0")
        $t = 10.0
        foreach ($on in $order) {
            $at += "$(& $f $t)=Contention.Fittings $on"
            $at += "$(& $f ($t + 0.2))=Contention.LookDev 0 0"
            $at += "$(& $f ($t + 1.0))=Contention.CameraLook 0 52 -135"
            $t += 3.0
            foreach ($h in @(40, 18)) {
                $at += "$(& $f $t)=Contention.CameraGame $h"
                $at += "$(& $f ($t + 2.0))=Contention.FrameWindow 8 f$($on)h$h"
                $t += 11.0
            }
        }
        $run = Invoke-ContentionCapture -Out (Join-Path $Out "run$r") -Name "fittingst" -Schedule $at -Seconds ([int]$t + 2) -LookDev -MaxFps 0 `
            -LogPattern "Frame window|look-dev column|Battle view: vehicle|Error:" -Engine $Engine
        foreach ($line in (Get-Content $run.Log | Select-String "Frame window (f[01]h[0-9]+): .* mean ([0-9.]+) ms .* p95 ([0-9.]+) ms.*GPU mean ([0-9.]+) ms")) {
            $m = $line.Matches[0]
            $results[$m.Groups[1].Value] += @([pscustomobject]@{ Mean = [double]$m.Groups[2].Value; P95 = [double]$m.Groups[3].Value; Gpu = [double]$m.Groups[4].Value })
        }
    }
    $pick = { param($xs) $s = @($xs | Sort-Object); $s[[math]::Floor($s.Count / 2)] }
    foreach ($k in @("f1h40", "f0h40", "f1h18", "f0h18")) {
        if (-not $results[$k]) { throw "no frame window '$k' in the logs" }
        Write-Output ("{0}: median mean {1:N2} ms, p95 {2:N2} ms, GPU {3:N2} ms over {4} windows (means: {5})" -f $k,
            (& $pick ($results[$k] | ForEach-Object { $_.Mean })), (& $pick ($results[$k] | ForEach-Object { $_.P95 })),
            (& $pick ($results[$k] | ForEach-Object { $_.Gpu })), $results[$k].Count,
            (($results[$k] | ForEach-Object { $_.Mean.ToString("0.00", [cultureinfo]::InvariantCulture) }) -join " "))
    }
}
