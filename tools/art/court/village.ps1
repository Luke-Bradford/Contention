# One private test per editor reservation, using the same world coordinates on every map.
param([ValidateSet("Import","Source","Intact","Chipped","Glass","Open","Both","Merged","Matched","Srgb","Sage","Ochre")]
      [string]$Set="Intact",[string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
. "$root\tools\unreal\ContentionCapture.ps1"
$dir="$root\Saved\Court\Brodek"
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives"
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) { throw "Editor busy." }
    if ($Set -eq "Import") {
        $log="$dir\Import.log"
        & "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$root\Contention.uproject" -run=pythonscript "-script=$PSScriptRoot\import_village.py" -unattended -nosplash -nosound -RenderOffscreen "-abslog=$log" $off
        if ($LASTEXITCODE -ne 0 -or -not (Select-String -LiteralPath $log -SimpleMatch "Brodek art import complete")) {
            throw "Import failed. Check $log"
        }
        return
    }
    $schedule=@("1=showhud","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
        "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0",
        "1.6=Contention.LightRig lowsun sun=76000 sky=2.35 pitch=-33 yaw=57 angle=3.5 ev=12.1 mie=0.58 mieabs=0.06 mieaniso=0.55 fog=0.013 fogr=0 fogg=0 fogb=0",
        "2=Contention.CameraMatch 493 478.3 2.35 -3 90 55","7=Shot",
        "8=Contention.CameraMatch 499 486 10.1 -19 115 64","11=Shot")
    $names=@("wall","house")
    $t=12
    if ($Set -in "Source","Intact","Both","Sage","Ochre") {
        foreach ($h in 40,90,150) {
            $schedule+="$t=Contention.CameraGame $h"
            $schedule+="$($t+0.3)=Contention.CameraLook 488.667 465.667 106"
            $schedule+="$($t+3)=Shot"
            $names+="game$h"
            $t+=4
        }
    }
    if ($Set -in "Open","Intact","Glass","Both") {
        $schedule+="$t=Contention.CameraMatch 492.5 473 1.89 -5 117 58"
        $schedule+="$($t+3)=Shot"
        $names+="reveal"
        $t+=4
        # The final camera meters for the shaded room. Keep all other views at EV 12.1.
        $schedule+="$($t-0.3)=Contention.LightRig lowsun sun=76000 sky=2.35 pitch=-33 yaw=57 angle=3.5 ev=10.1 mie=0.58 mieabs=0.06 mieaniso=0.55 fog=0.013 fogr=0 fogg=0 fogb=0"
        $schedule+="$t=Contention.CameraMatch 490.45 472.58 2.21 -12 78.6 44"
        $schedule+="$($t+3)=Shot"
        $names+="inside"
        $t+=4
    }
    # A fixed material comparison needs the same texture mips at capture time.
    # This switch is for the art test only. Profile with gameplay defaults.
    $game=@{Name=$Set;Level="BenchmarkCourtBrodek$Set";Out="$dir\$Set";Engine=$Engine;Scalability=3;GameArgs=@($off,"-NoTextureStreaming")
       LogPattern="CameraMatch: frozen|CameraGame: |LogMaterial: Warning|Error:|LightRig lowsun"}
    Invoke-ContentionCapture @game -Schedule $schedule -ShotNames $names -Seconds ($t+2) -WriteCamera |
        Select-Object ExitCode,WallSeconds,PeakMemoryMB
} finally {
    $lock.Delete($false)
}
