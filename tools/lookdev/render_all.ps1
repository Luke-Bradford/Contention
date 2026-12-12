# Render the look-dev mock-up set (#36): every mood x shot, on CPU (see build_scene.py --device).
#   pwsh tools/lookdev/render_all.ps1 [-Samples 96] [-Res 1920x1080] [-Moods overcast,night] [-Shots close]
param(
    [int]$Samples = 96,
    [string]$Res = "1920x1080",
    [string[]]$Moods = @("overcast", "golden", "dusk_fire", "rain", "night"),
    [string[]]$Shots = @("rts", "close"),
    [string]$Blender = "D:\Contention\tools\blender-5.3.0-windows-x64\blender.exe",
    [string]$Assets = "D:/Contention/tools/lookdev",
    [string]$Out = "build/lookdev"
)
$ErrorActionPreference = "Stop"
$failed = @()
$root = Resolve-Path "$PSScriptRoot/../.."
Push-Location $root
try {
    New-Item -ItemType Directory -Force $Out | Out-Null
    foreach ($mood in $Moods) {
        foreach ($shot in $Shots) {
            $png = "$Out/${mood}_${shot}.png"
            $log = "$Out/${mood}_${shot}.log"
            $t = Get-Date
            Remove-Item $png -ErrorAction Ignore
            # --python-exit-code: without it Blender exits 0 even when the script raises.
            & $Blender -b --python-exit-code 1 -P tools/lookdev/build_scene.py -- `
                --extract build/terrain/sochaczew.json --centre 800,700 --half 150 `
                --assets $Assets --staging tools/lookdev/staging_sochaczew.json `
                --mood $mood --shot $shot --out $png --samples $Samples --res $Res *> $log
            $secs = [int]((Get-Date) - $t).TotalSeconds
            if ($LASTEXITCODE -ne 0 -or -not (Test-Path $png)) {
                $failed += "${mood}_${shot}"
                Write-Output "FAIL $mood $shot (exit $LASTEXITCODE, ${secs}s): see $log"
            }
            else { Write-Output "ok   $mood $shot (${secs}s)" }
        }
    }
} finally { Pop-Location }
if ($failed.Count -gt 0) {
    Write-Error "$($failed.Count) render(s) failed: $($failed -join ', ')" -ErrorAction Continue
    exit 1
}
