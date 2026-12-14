# Private shed comparison in the intact Brodek gardens.
param([ValidateSet("Control","Import","Sheds","Repeat")][string]$Mode="Sheds",[string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$dest="$root\Saved\Court\Field\Sheds"
$trial="$dest\Trial"
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives"
python "$PSScriptRoot\shed_project.py"
if ($LASTEXITCODE) { throw "Check the independent shed trial" }
$deadline=(Get-Date).AddMinutes(5)
while (((Test-Path -LiteralPath "$root\Saved\Court\Editor.lock") -or
        (Get-Process UnrealEditor* -ErrorAction SilentlyContinue)) -and (Get-Date) -lt $deadline) {
    Start-Sleep -Seconds 3
}
$restore=$false
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) { throw "Editor busy" }
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    if ((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $version) {
        throw "Pin a matching build before capturing"
    }
    if ($Mode -eq "Import") {
        $log="$dest\Import.log"
        try {
            python "$PSScriptRoot\shed_project.py" --stage hold
            if ($LASTEXITCODE) { throw "Check shed import targets" }
            & "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$trial\Contention.uproject" -run=pythonscript "-script=$PSScriptRoot\import_sheds.py" -unattended -nosplash -nosound -RenderOffscreen "-abslog=$log" $off
            if ($LASTEXITCODE -or -not (Select-String -LiteralPath $log -SimpleMatch "Imported garden sheds")) { throw "Check $log" }
        } finally {
            python "$PSScriptRoot\shed_project.py" --stage recover
            if ($LASTEXITCODE) { throw "Check shed stock recovery" }
        }
        return
    }
    if ($Mode -eq "Control") {
        $restore=$true
        python "$PSScriptRoot\shed_project.py" --stage control
        if ($LASTEXITCODE) { throw "Check stock mesh" }
        $dest="$dest\Control"
        [void][IO.Directory]::CreateDirectory($dest)
    } else {
        $sourceHash=(Get-FileHash -LiteralPath "$dest\sources.json").Hash
    }
    . "$trial\tools\unreal\ContentionCapture.ps1"
    $schedule=@("1=showhud","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
        "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0",
        "2=Contention.LightRig overcast pitch=-32 yaw=123 sky=7 angle=8 ev=11.45")
    $poses=[ordered]@{
        south="442.55 582.51 1.91 -6 -29.23 72"; north="567.45 535.49 1.91 -6 150.77 72"
        mill="454.88 474.16 1.74 -6 -143.79 69"; allotment="470.88 490.16 1.74 -6 -143.79 69"
        potting="551.12 475.84 1.74 -6 36.21 69"
        southBack="450.4 588.51 2.3 -10 134.09 68"; northBack="559.6 529.49 2.3 -10 -45.91 68"
        millBack="447.5 480.4 2.3 -10 44.17 68"; allotmentBack="463.5 496.4 2.3 -10 44.17 68"
        pottingBack="558.5 469.6 2.3 -10 -135.83 68"
        southNear="447.92 582.25 1.68 -6 -110 63"; northNear="562.08 535.75 1.68 -6 70 63"
        side="558.77 535.6 1.72 -4 31.57 72"; other="444.16 581.12 1.91 -6 -53.79 73"
        eastw3="470.975 590.94 4.74 5 155.084 63"; byCottage="470 591 4.1 5 147 66"
        strip="450.3 585.3 2.42 -6 129 60"
        cottage40="448.5 569.5 143"; cottage90="448.5 569.5 143"; cottage150="448.5 569.5 143"
        cottage="460.1 582.8 4.8 -4 132 56"; porch="458.3 571.5 1.76 7 161 71"
        garden="440.1 580.6 3.34 0 56 66"; orchard="462.9 559 4.2 -3 -144 56"
        barn40="562 540 36"; barn90="562 540 36"; barn150="562 540 36"
        barn="545.2 552.6 4.1 -3 36 58"; gate="549.2 536.8 2.15 7 -19 69"
        hay="571.4 553.5 3.5 0 125 67"; paddock="558.2 526.8 3.2 2 -74 69"
        plots="505.25 541 138 -84 -90 63"
        southSun="442.55 582.51 1.91 -6 -29.23 72"; northSun="567.45 535.49 1.91 -6 150.77 72"
        pottingSun="551.12 475.84 1.74 -6 36.21 69"
        byCottageSun="470 591 4.1 5 147 66"
        cottageSun="460.1 582.8 4.8 -4 132 56"; barnSun="545.2 552.6 4.1 -3 36 58"
    }
    if ($Mode -eq "Repeat") {
        if ($sourceHash -ne (Get-Content -LiteralPath "$dest\capture.sha256")) { throw "Capture the gardens first" }
        $dest="$dest\Repeat"
        [void][IO.Directory]::CreateDirectory($dest)
        $backwards=[ordered]@{}
        foreach ($name in "potting","allotment","mill","north","south") {
            $backwards[$name]=$poses[$name]
        }
        $poses=$backwards
    }
    $t=3
    $names=@()
    foreach ($key in $poses.Keys) {
        $pose=$poses[$key]
        if ($key -match 'Sun$') {
            $bearing=if ($key -in "barnSun","northSun") { 59 } else { 132 }
            $schedule+="$t=Contention.LightRig lowsun pitch=-27 yaw=$bearing sky=4 angle=1.8 ev=12.45"
            $t+=2
        }
        if ($key -match '(40|90|150)$') {
            $schedule+="$t=Contention.CameraGame $($Matches[1])"
            $schedule+="$($t+0.35)=Contention.CameraLook $pose"
            if ($key -like "*40") { $t+=3 }
        } else {
            $schedule+="$t=Contention.CameraMatch $pose"
        }
        $write=("$dest\$key.json").Replace("\","/")
        $schedule+="$($t+1.9)=Contention.CameraWrite $write"
        $schedule+="$($t+2.4)=Shot"
        $names+=$key
        $t+=3
    }
    $game=@{Name=$Mode;Out=$dest;Engine=$Engine;Scalability=2;LightPreset="overcast"
        GameArgs=@($off,"-ContentionScenario=slice","-ContentionNoFog","-NoTextureStreaming")
        LogPattern="building village_barn|building village_cottage|Battle view done|LogMaterial: Warning|Error:"}
    Invoke-ContentionCapture @game -Schedule $schedule -ShotNames $names -Seconds ($t+2) |
        Select-Object ExitCode,WallSeconds,PeakMemoryMB
    if (Select-String -LiteralPath "$dest\$Mode.log" -Pattern ': Error:|LogMaterial: Warning|does not fit its polygon') {
        throw "Check $Mode.log"
    }
    if ($Mode -in "Sheds","Repeat") { $sourceHash | Set-Content "$dest\capture.sha256" }
    (Get-FileHash -LiteralPath "$trial\Binaries\Win64\UnrealEditor-Contention.dll").Hash | Set-Content "$dest\runtime.sha256"
    (Get-FileHash -LiteralPath "$trial\Config\DefaultGame.ini").Hash | Set-Content "$dest\game.sha256"
} finally {
    try {
        if ($restore) {
            python "$PSScriptRoot\shed_project.py" --stage recover
            if ($LASTEXITCODE) { throw "Check shed control recovery" }
        }
    } finally {
        $lock.Delete($false)
    }
}
