# The stock and authored packages live in the same isolated trial, one at a time.
param([ValidateSet("Shop","Saloon")][string]$Study,[string]$Engine,[string]$Mode,
      [System.Collections.IDictionary]$Poses)
$glass=$Study -eq "Shop" -and $Mode -eq "Glass"
if (!$glass -and $Mode -notin ("Control","Import",$Study)) { throw "Unknown trial mode" }
$Importer=if ($Study -eq "Shop") {"import_shop.py"} else {"import_saloons.py"}
$Finished=if ($Study -eq "Shop") {"Imported village shop"} else {"Imported civilian saloons"}
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$dest="$root\Saved\Court\Field\$Study"
$trial="$dest\Trial"
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives"
python "$PSScriptRoot\$($Study.ToLowerInvariant())_project.py"
if ($LASTEXITCODE) { throw "Check the independent project" }
$deadline=(Get-Date).AddMinutes(35)
while (((Test-Path -LiteralPath "$root\Saved\Court\Editor.lock") -or
        (Get-Process UnrealEditor* -ErrorAction SilentlyContinue)) -and (Get-Date) -lt $deadline) {
    Start-Sleep -Seconds 3
}
if (Test-Path -LiteralPath "$root\Saved\Court\Editor.lock") { throw "Editor reserved" }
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
            python "$PSScriptRoot\$($Study.ToLowerInvariant())_project.py" --stage hold
            if ($LASTEXITCODE) { throw "Check private import targets" }
            & "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$trial\Contention.uproject" -run=pythonscript "-script=$PSScriptRoot\$Importer" -unattended -nosplash -nosound -RenderOffscreen "-abslog=$log" $off
            if ($LASTEXITCODE -or -not (Select-String -LiteralPath $log -SimpleMatch $Finished) -or
                (Select-String -LiteralPath $log -Pattern 'degenerate tangent|nearly zero bi-normals|: Error:|LogMaterial: Warning|Failed to compile Material')) {
                throw "Check $log"
            }
        } finally {
            python "$PSScriptRoot\$($Study.ToLowerInvariant())_project.py" --stage recover
            if ($LASTEXITCODE) { throw "Check private stock recovery" }
        }
        return
    }
    if ($Mode -eq "Control") {
        $restore=$true
        python "$PSScriptRoot\$($Study.ToLowerInvariant())_project.py" --stage control
        if ($LASTEXITCODE) { throw "Check stock mesh" }
        $dest="$dest\Control"
        [void][IO.Directory]::CreateDirectory($dest)
    } else {
        $sourceHash=(Get-FileHash -LiteralPath "$dest\sources.json").Hash
        if ($glass) {
            $features=(Get-Content "$trial\data\maps\greybox_01\map.json" -Raw | ConvertFrom-Json).features
            $ids=@($features | Where-Object type -eq "building" | Select-Object -ExpandProperty id)
            $index=$ids.IndexOf("village_shop")
            if ($index -lt 0) { throw "Check shop index" }
            $dest="$dest\Glass"
            [void][IO.Directory]::CreateDirectory($dest)
        }
    }
    . "$trial\tools\unreal\ContentionCapture.ps1"
    $schedule=@("1=showhud","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
        "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0",
        "2=Contention.LightRig overcast pitch=-32 yaw=123 sky=7 angle=8 ev=11.45")
    $t=3
    $names=@()
    $views=$poses
    if ($glass) {
        $views=[ordered]@{}
        $states=[ordered]@{whole=0; broken=1; restored=-1}
        foreach ($state in $states.Keys) {
            foreach ($label in $poses.Keys) {
                $views["${state}_$label"]=$poses[$label]
            }
        }
        $schedule+="$t=Contention.CameraMatch $($poses.pane)"
        $schedule+="$($t+3)=Contention.CameraGame 40"
        $schedule+="$($t+3.35)=Contention.CameraLook $($poses.shop40)"
        $t+=7
    }
    foreach ($key in $views.Keys) {
        $pose=$views[$key]
        if ($glass -and $key -match '^(\w+)_pane$') {
            $schedule+="$t=Contention.BuildingState $index $($states[$Matches[1]])"
            $t+=4
        }
        if ($key -match 'Sun$') {
            $bearing=if ($key -in "streetSun","wreckSun","cornerSun","facadeSun","aisleSun") { 59 } else { 132 }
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
        LogPattern="building village_shop|building village_barn|building village_cottage|Battle view done|LogMaterial: Warning|Error:"}
    Invoke-ContentionCapture @game -Schedule $schedule -ShotNames $names -Seconds ($t+2) |
        Select-Object ExitCode,WallSeconds,PeakMemoryMB
    if (Select-String -LiteralPath "$dest\$Mode.log" -Pattern ': Error:|LogMaterial: Warning|does not fit its polygon') {
        throw "Check $Mode.log"
    }
    if ($Mode -eq $Study -or $glass) { $sourceHash | Set-Content "$dest\capture.sha256" }
    (Get-FileHash -LiteralPath "$trial\Binaries\Win64\UnrealEditor-Contention.dll").Hash | Set-Content "$dest\runtime.sha256"
    (Get-FileHash -LiteralPath "$trial\Config\DefaultGame.ini").Hash | Set-Content "$dest\game.sha256"
} finally {
    try {
        if ($restore) {
            python "$PSScriptRoot\$($Study.ToLowerInvariant())_project.py" --stage recover
            if ($LASTEXITCODE) { throw "Check private control recovery" }
        }
    } finally {
        $lock.Delete($false)
    }
}
