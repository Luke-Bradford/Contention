# Run from the main project checkout. Reserve the editor only while it is in use.
param([switch]$Import, [switch]$Capture, [switch]$DamageOnly, [string]$Engine = 'D:\UE\5.8')
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path "$PSScriptRoot\..\..\..").Path
$out = "$repo\Saved\Court\Proof"
. "$repo\tools\unreal\ContentionCapture.ps1"

function Invoke-CourtReview([string]$level) {
    $schedule = @('1=showhud','1.1=r.ScreenPercentage 100','1.3=Contention.CameraLook 0 4 -116')
    $labels = @()
    $t = 2
    foreach ($height in @(40,90,150)) {
        $schedule += "$t=Contention.CameraGame $height"
        $schedule += "$($t+4)=Shot"
        $labels += "game$height"
        $t += 5
    }
    $views = [ordered]@{
        street = '6.88 -22.36 3.84 4.2 -106.3 95'
        inside = '9.1 -18.75 11.9 -9.9 -109 54'
        crew = '7.58 -6.45 1.94 -10 141 61'
        block = '23 -39 46.3 -42 -120.53 51'
        wagon = '6.8 -17.62 2.02 -6 -146 51'
        row = '25 -35 34 -32.8 -125 60'
    }
    foreach ($label in $views.Keys) {
        if ($label -eq 'crew') { $schedule += "$($t-0.25)=Contention.ExposureLock 11.1" }
        if ($label -eq 'block') { $schedule += "$($t-0.25)=Contention.ExposureLock 12.1" }
        $schedule += "$t=Contention.CameraMatch $($views[$label])"
        $schedule += "$($t+3)=Shot"
        $labels += $label
        $t += 4
    }
    $options = @{
        Out = $out
        Name = $level
        Level = $level
        Engine = $Engine
        Schedule = $schedule
        ShotNames = $labels
        Seconds = $t+1
        Scalability = 3
        GameArgs = @('-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives')
        LogPattern = 'CameraMatch: frozen|CameraGame:|LogMaterial: Warning|Error:'
    }
    Invoke-ContentionCapture @options | Select-Object ExitCode, WallSeconds, PeakMemoryMB
}
if (-not ($Import -or $Capture)) { throw 'Specify -Import, -Capture, or both.' }
$lockPath = "$repo\Saved\Court\Editor.lock"
$lease = New-Item -ItemType Directory -Path $lockPath -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) { throw 'Editor busy.' }
    if ($Import) {
        $log = "$out\Import.log"
        & "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$repo\Contention.uproject" -run=pythonscript "-script=$PSScriptRoot\import_proof.py" -unattended -nosplash -nosound -RenderOffscreen "-abslog=$log" "-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives"
        if ($LASTEXITCODE -ne 0 -or -not (Select-String -LiteralPath $log -SimpleMatch 'Court proof saved both maps')) {
            throw "Proof import failed. Check $log"
        }
    }
    if ($Capture) {
        if (-not $DamageOnly) { Invoke-CourtReview 'BenchmarkCourtProof' }
        Invoke-CourtReview 'BenchmarkCourtProofDamage'
        if (-not $DamageOnly) {
            & python "$PSScriptRoot\gallery.py" --proof
            if ($LASTEXITCODE -ne 0) { throw 'Capture validation failed. Check the gallery log above.' }
        }
    }
} finally {
    $lease.Delete($false)
}
