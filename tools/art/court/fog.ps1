# Run only on the isolated art level. The shared editor reservation is per job.
param([ValidateSet("Import","Layout","Street","Cards","Buffers","Haze","Light","Fill")][string]$Set="Street",
      [string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
. "$root\tools\unreal\ContentionCapture.ps1"
$dir="$root\Saved\Court\Fog"
$level="BenchmarkCourtFog"
$reg="$PSScriptRoot\fog.json"
$view=((Get-Content -Raw -LiteralPath $reg | ConvertFrom-Json).camera -join ' ')
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives"
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) { throw "Editor busy." }
    if ($Set -eq "Import") {
        $log="$dir\Import.log"
        & "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$root\Contention.uproject" -run=pythonscript "-script=$PSScriptRoot\import_fog.py" -unattended -nosplash -nosound -RenderOffscreen "-abslog=$log" $off
        if ($LASTEXITCODE -ne 0 -or -not (Select-String -LiteralPath $log -SimpleMatch "Fog street saved")) {
            throw "Import failed. Check $log"
        }
        return
    }
    $out="$dir\$Set"
    $argsMap=@{Name=$Set;Level=$level;Out=$out;Engine=$Engine;Scalability=2;GameArgs=@($off)
        LogPattern="CameraMatch: frozen|CameraGame: |IdCapture: |LogMaterial: Warning|Error:|LightRig overcast"}
    $schedule=@("1=showhud","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
        "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0")
    $light="Contention.LightRig overcast sun=0 pitch=-36 yaw=-68 angle=4 sky=2240 skylum=1 tintg=1 tintb=1 ev=11.75 fogfalloff=0.15 aerial=7 mie=0.97 mieabs=0.07 mieaniso=0.52"
    $schedule+=@("1.6=r.VolumetricFog 0","1.7=$light fog=0.091 fogr=2170 fogg=2250 fogb=2510")
    if ($Set -in "Street","Layout","Buffers","Cards") {
        $schedule+=@("1.75=r.Streaming.PoolSize 2200","1.8=r.Streaming.FullyLoadUsedTextures 1",
           "1.9=Contention.LightRig overcast sun=8100 pitch=-58 yaw=-83 angle=51 shadow=0.54 sky=2240 skylum=1 tintg=1 tintb=1 ev=11.75 fog=0.061 fogr=2190 fogg=2280 fogb=2470 fogfalloff=0.15 aerial=2 mie=0.1 mieabs=0.01 mieaniso=0.52")
    }
    if ($Set -eq "Cards") {
        $shots="$root\Saved\Screenshots\WindowsEditor"
        $start=Get-Date
        $schedule+=@("3=Contention.CameraMatch 4 -62 38 -89.9 -90 50","4=r.SaveEXR.CompressionQuality 0",
                     "6=Contention.Cards -6 -62 14 -62","14=HighResShot 1 0 0 0 0 0 1 1")
        try { Invoke-ContentionCapture @argsMap -Schedule $schedule -Seconds 20 }
        catch { if ($_.Exception.Message -notmatch "stills|shot|screenshots") { throw } }
        $dumps=@(Get-ChildItem -LiteralPath $shots -Filter 'HighresScreenshot*_PreTonemapHDRColor.exr' | Where-Object { $_.LastWriteTime -ge $start })
        if ($dumps.Count -ne 1) {throw "Expected one card dump"}
        Copy-Item -LiteralPath $dumps[0].FullName -Destination "$out\street_pre.exr" -Force
        Copy-Item -LiteralPath ($dumps[0].FullName -replace 'PreTonemapHDRColor','BaseColor') -Destination "$out\street_base.exr" -Force
        python "$root\tools\unreal\meter_cards.py" $out street | Tee-Object -FilePath "$out\cards.txt"
        if ($LASTEXITCODE -ne 0) {throw "Check card readings"}
        return
    }
    $schedule+=@("2=Contention.CameraMatch $view","9=Shot")
    $names=@("target")
    $t=12
    if ($Set -eq "Fill") {
        $sky="Contention.LightRig overcast pitch=-58 yaw=-83 angle=48 shadow=0.63 sky=2240 skylum=1 tintg=1 tintb=1 ev=11.75 fog=0.064 fogr=2310 fogg=2400 fogb=2660 fogfalloff=0.15 aerial=2 mie=0.1 mieabs=0.01 mieaniso=0.52"
        $schedule+=@("2.2=r.Streaming.PoolSize 2200","2.3=r.Streaming.FullyLoadUsedTextures 1",
            "3=$sky sun=5200","10=r.DistanceFieldAO 0","11=r.Lumen.ScreenProbeGather.ShortRangeAO 0","15=Shot",
            "16=r.Lumen.ScreenProbeGather.ShortRangeAO 1","16.1=r.DistanceFieldAO 1","17=$sky sun=10600","21=Shot",
            "22=r.Lumen.DiffuseIndirect.Allow 0","23=$sky sun=2100","28=Shot")
        $names+=@("ao","bright","indirect")
        $t=30
    } elseif ($Set -eq "Light") {
        $schedule+=@("2.2=r.Streaming.PoolSize 2600","2.3=r.Streaming.FullyLoadUsedTextures 1",
            "10=Contention.LightRig overcast sun=1400 pitch=-58 yaw=-87 angle=23 sky=2290 skylum=1 tintg=1 tintb=1 ev=11.75 fog=0.052 fogr=2140 fogg=2210 fogb=2400 fogfalloff=0.15 aerial=4 mie=0.97 mieabs=0.07 mieaniso=0.52","15=Shot",
            "16=Contention.LightRig overcast sun=0 pitch=-58 yaw=-87 angle=23 sky=3170 skylum=1 tintg=1 tintb=1 ev=11.75 fog=0.044 fogr=1840 fogg=1910 fogb=2180 fogfalloff=0.15 aerial=3 mie=0.97 mieabs=0.07 mieaniso=0.52","21=Shot",
            "22=Contention.LightRig overcast sun=2400 pitch=-63 yaw=-111 angle=38 sky=2770 skylum=1 tintg=1 tintb=1 ev=11.75 fog=0.034 fogr=2400 fogg=2470 fogb=2630 fogfalloff=0.15 aerial=3 mie=0.97 mieabs=0.07 mieaniso=0.52","27=Shot")
        $names+=@("diffuse","cloud","bright")
        $t=29
    } elseif ($Set -eq "Haze") {
        $schedule+=@("10=$light fog=0.082 fogr=2170 fogg=2250 fogb=2550","14=Shot",
                     "15=$light fog=0.16 fogr=2580 fogg=2610 fogb=2920","19=Shot",
                     "20=$light fog=0.05 fogr=3400 fogg=3610 fogb=4030","24=Shot")
        $names+=@("denser","thick","pale")
        $t=26
    } elseif ($Set -eq "Street") {
        $schedule+=@("10=Contention.CameraLook 5 56 -97")
        foreach ($h in 150,90,40) {
            $schedule+="$t=Contention.CameraGame $h"
            $schedule+="$($t+4)=Shot"
            $names+="game$h"
            $t+=5
        }
        foreach ($cam in "2 30 5 -2 -114 65","8.2 31.3 7 -1 -51 68","6 23 1.8 2 -87 71","6.25 40.7 2.14 -3 -82 61") {
            $schedule+="$t=Contention.CameraMatch $cam"
            $schedule+="$($t+4)=Shot"
            $t+=5
        }
        $names+=@("panel","brick","road","people")
    } elseif ($Set -eq "Layout") {
        $argsMap.IdRegister=$reg
    } elseif ($Set -eq "Buffers") {
        $argsMap.BufferViews=@("base","roughness","normal","lighting")
    }
    Invoke-ContentionCapture @argsMap -Schedule $schedule -ShotNames $names -Seconds ($t+3) -WriteCamera |
        Select-Object ExitCode,WallSeconds,PeakMemoryMB
} finally {
    $lock.Delete($false)
}
