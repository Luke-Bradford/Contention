# Isolated art maps. One editor process per lease.
param([ValidateSet("Import","Street","Damage")][string]$Set="Street",[string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
. "$root\tools\unreal\ContentionCapture.ps1"
$out="$root\Saved\Court\Works"
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) { throw "Editor busy." }
    $off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives"
    if ($Set -eq "Import") {
        $log="$out\Import.log"
        & "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$root\Contention.uproject" -run=pythonscript "-script=$PSScriptRoot\import_works.py" -unattended -nosplash -nosound -RenderOffscreen "-abslog=$log" $off
        if ($LASTEXITCODE -ne 0 -or -not (Select-String -LiteralPath $log -SimpleMatch "Tram works import complete")) {
            throw "Works import failed. Check $log"
        }
        return
    }
    $level=if ($Set -eq "Street") { "BenchmarkCourtWorks" } else { "BenchmarkCourtWorksLoss" }
    $schedule=@("1=showhud","1.1=r.ScreenPercentage 100","1.3=Contention.CameraLook 0 4 -110")
    $names=@()
    $t=4
    foreach ($height in 40,90,150) {
        $schedule+="$t=Contention.CameraGame $height"
        $schedule+="$($t+4)=Shot"
        $names+="game$height"
        $t+=5
    }
    $views=[ordered]@{
        row="0 -71 13 -4 -90 61"
        street="-27.68 -17.43 4.55 3 -53 77"
        door="-5.45 -7.76 1.92 5 -112 52"
        facade="10 -17.74 6.95 -1 -91 62"
        west="3.23 -6.26 5.2 2 -74 55"
        east="12.65 -4.17 9.03 -3 -77 59"
        roof="32 -41 37 -33 -125 68"
        foundry="31 -18 6 2 -52 63"
        court="0 23 16 -24 81 74"
        avenue="-41.2 -7.4 2.12 6 -13 72"
    }
    foreach ($k in $views.Keys) {
        $schedule+="$t=Contention.CameraMatch $($views[$k])"
        $schedule+="$($t+3)=Shot"
        $names+=$k
        $t+=4
    }
    $run=@{Level=$level;Name=$level;Out=$out;Engine=$Engine;Scalability=3;GameArgs=@($off)
           LogPattern="CameraMatch: frozen|CameraGame: |LogMaterial: Warning|Error:"}
    Invoke-ContentionCapture @run -Schedule $schedule -ShotNames $names -Seconds ($t+2) | Select-Object ExitCode,WallSeconds,PeakMemoryMB
} finally {
    $lock.Delete($false)
}
