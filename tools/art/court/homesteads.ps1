# Two remaining Brodek footprints. Never writes an installed package.
param([ValidateSet("Control","Import","Homes","VergeControl","VergeImport","Verge","GroveControl","GroveSurvey","GroveImport","Grove","GroveLine")][string]$Mode="Homes",[string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$dir="$root\Saved\Court\Field"
$trial="$dir\Trial"
$trees=$Mode.StartsWith("Grove")
$plants=$Mode.StartsWith("Verge") -or $trees
if ($trees) {
    python "$PSScriptRoot\grove_project.py"
    if ($LASTEXITCODE) { throw "Check the independent pine trial" }
    $trial="$dir\Grove\Trial"
} elseif ($plants) {
    python "$PSScriptRoot\verge_project.py"
    if ($LASTEXITCODE) { throw "Check the independent plant trial" }
    $trial="$dir\Verge\Trial"
}
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives"
if (-not $plants) {
    python "$PSScriptRoot\field_snapshot.py" --verify
    if ($LASTEXITCODE) { throw "Check the isolated project" }
}
$deadline=(Get-Date).AddMinutes(5)
while (((Test-Path -LiteralPath "$root\Saved\Court\Editor.lock") -or
        (Get-Process UnrealEditor* -ErrorAction SilentlyContinue)) -and (Get-Date) -lt $deadline) {
    Start-Sleep -Seconds 3
}
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) { throw "Editor busy" }
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    if ((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $version) {
        throw "Pin a matching build before capturing"
    }
    $dest="$dir\Homes"
    [void][IO.Directory]::CreateDirectory($dest)
    $paths=@("cottage","barn" | ForEach-Object { "Content\Environment\Buildings\Meshes\SM_village_$_.uasset" })
    $models=@($paths | ForEach-Object { "$trial\$_" })
    $known=if (Test-Path "$dest\packages.sha256") { Get-Content "$dest\packages.sha256" }
    foreach ($i in 0,1) {
        if (Test-Path -LiteralPath "$root\$($paths[$i])") { throw "New shared content at $($paths[$i])" }
        if (Test-Path -LiteralPath $models[$i]) {
            if ((Get-FileHash -LiteralPath $models[$i]).Hash -notin $known) { throw "Unknown trial package" }
            if ($Mode -eq "Control") {
                Move-Item -LiteralPath $models[$i] -Destination "$dest\held-$i-$([guid]::NewGuid()).uasset"
            }
        }
    }
    if ($Mode -eq "Import") {
        $log="$dest\Import.log"
        & "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$trial\Contention.uproject" -run=pythonscript "-script=$PSScriptRoot\import_homes.py" -unattended -nosplash -nosound -RenderOffscreen "-abslog=$log" $off
        if ($LASTEXITCODE -or -not (Select-String -LiteralPath $log -SimpleMatch "Imported Brodek homes")) {
            throw "Check $log"
        }
        (Get-FileHash -LiteralPath $models).Hash | Set-Content "$dest\packages.sha256"
        return
    }
    if ($Mode -eq "Control") {
        $dest="$dest\Control"
        [void][IO.Directory]::CreateDirectory($dest)
    } else {
        $sha=(Get-FileHash -LiteralPath $models).Hash
        if (($sha -join ",") -ne ($known -join ",")) { throw "Check model import" }
    }
    if ($plants) {
        $dest=if ($trees) { "$dir\Grove" } else { "$dir\Verge" }
        if ($Mode -in "VergeControl","GroveControl") {
            $stock=if ($trees) { '^SM_tree_pine_\d+$' } else { '^SM_(hedge|grass|tussock)_\d+$' }
            $dest="$dest\Control"
            foreach ($file in Get-ChildItem "$dir\Trial\Content\Environment\Dressing\Meshes\SM_*.uasset" |
                    Where-Object BaseName -Match $stock) {
                $candidate="$trial\Content\Environment\Dressing\Meshes\$($file.Name)"
                if ((Get-FileHash $file.FullName).Hash -ne (Get-FileHash $candidate).Hash) { throw "Stock cover required" }
            }
        }
        [void][IO.Directory]::CreateDirectory($dest)
        if ($Mode -in "VergeImport","GroveImport","GroveSurvey") {
            $script="import_verge.py"
            $ready="Imported winter plants"
            $log="$dest\Import.log"
            if ($Mode -eq "GroveSurvey") {
                $script="grove_survey.py"
                $log="$dest\Survey.log"
                $ready="Measured pine models"
            } elseif ($trees) {
                $script="import_grove.py"
                $ready="Imported pine models"
            }
            try {
                if ($Mode -eq "GroveImport") {
                    python "$PSScriptRoot\grove_project.py" --stage hold
                    if ($LASTEXITCODE) { throw "Check stock pine packages" }
                }
                & "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$trial\Contention.uproject" -run=pythonscript "-script=$PSScriptRoot\$script" -unattended -nosplash -nosound -RenderOffscreen "-abslog=$log" $off
                $result=$LASTEXITCODE
            } finally {
                if ($Mode -eq "GroveImport") {
                    python "$PSScriptRoot\grove_project.py" --stage recover
                    if ($LASTEXITCODE) { throw "Check pine recovery" }
                }
            }
            if ($result -or -not (Select-String -LiteralPath $log -SimpleMatch $ready)) {
                throw "Check $log"
            }
            return
        }
    }
    . "$trial\tools\unreal\ContentionCapture.ps1"
    $schedule=@("1=showhud","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
        "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0",
        "2=Contention.LightRig overcast pitch=-32 yaw=123 sky=7 angle=8 ev=11.45")
    $poses=[ordered]@{
        cottage40="448.5 569.5 143"; cottage90="448.5 569.5 143"; cottage150="448.5 569.5 143"
        cottage="460.1 582.8 4.8 -4 132 56"; porch="458.3 571.5 1.76 7 161 71"
        garden="440.1 580.6 3.34 0 56 66"; orchard="462.9 559 4.2 -3 -144 56"
        barn40="562 540 36"; barn90="562 540 36"; barn150="562 540 36"
        barn="545.2 552.6 4.1 -3 36 58"; gate="549.2 536.8 2.15 7 -19 69"
        hay="571.4 553.5 3.5 0 125 67"; paddock="558.2 526.8 3.2 2 -74 69"
        plots="505.25 541 138 -84 -90 63"
        cottageSun="460.1 582.8 4.8 -4 132 56"; barnSun="545.2 552.6 4.1 -3 36 58"
    }
    if ($plants) {
        $poses=[ordered]@{seat="452.4 576.51 1.69 -9 136 62"; hedge="445.3 580.3 1.63 -4 148 66"
            margin="438 565.5 1.74 -5 -42 65"; strip="450.3 585.3 2.42 -6 129 60"} + $poses
    }
    if ($trees) {
        $poses=[ordered]@{
            crown="457.6 582.5 11.6 0 168 50"; bole="451.55 582.95 1.64 11 141 62"
            byCottage="470 591 4.1 5 147 66"; lane="459 596 1.69 17 123 76"
            yardSouth="467.6 451.2 4.7 4 -149 65"; yardEast="539.7 506.85 4.51 4 -10 65"
            yardNorth="539 574 6.1 4 -26 62"; fringe="240 619 3.1 12 -143 70"
            overWood="232 664 50 -27 -163 69"; westWood="200 567 7 3 -94 63"
            wood40="208 646 153"; wood90="208 646 153"; wood150="208 646 153"
        } + $poses + [ordered]@{
            crownSun="457.6 582.5 11.6 0 168 50"; byCottageSun="470 591 4.1 5 147 66"
            overWoodSun="232 664 50 -27 -163 69"
        }
    }
    if ($Mode -eq "GroveLine") {
        $sourceHash=(Get-FileHash -LiteralPath "$dest\sources.json").Hash
        if ($sourceHash -ne (Get-Content -LiteralPath "$dest\capture.sha256")) { throw "Capture the matching grove first" }
        $dest="$dest\Pair"
        [void][IO.Directory]::CreateDirectory($dest)
        $poses=[ordered]@{}
        $plan=Get-Content "$trial\data\maps\greybox_01\map.json" -Raw | ConvertFrom-Json
        foreach ($side in "north","east") {
            foreach ($id in "w3","e4","w1","e2") {
                $p=$plan.trees | Where-Object id -EQ "tree_pine_$id"
                if (-not $p -or $p.asset -ne "tree_pine_yard") { throw "Missing pine $id" }
                $h=$p.height_m
                $axis=if ($side -eq "north") { .4,1.65,103.627 } else { 1.55,.72,155.084 }
                $coords=@(($p.at[0]+$axis[0]*$h),($p.at[1]+$axis[1]*$h),(.1+.32*$h),5,$axis[2],63)
                $poses["$side$id"]=($coords | ForEach-Object { $_.ToString("0.000",[Globalization.CultureInfo]::InvariantCulture) }) -join " "
            }
        }
        foreach ($id in "w3","e4") { $poses["north${id}Sun"]=$poses["north$id"] }
    }
    $t=3
    $names=@()
    foreach ($key in $poses.Keys) {
        $pose=$poses[$key]
        if ($key -match 'Sun$') {
            $bearing=if ($key -eq "barnSun") { 59 } else { 132 }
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
    if ($Mode -eq "GroveLine") { $sourceHash | Set-Content "$dest\capture.sha256" }
    if ($Mode -in "Verge","Grove") { (Get-FileHash -LiteralPath "$dest\sources.json").Hash | Set-Content "$dest\capture.sha256" }
    if ($Mode -eq "Homes") { (Get-FileHash -LiteralPath $models).Hash | Set-Content "$dest\capture.sha256" }
    (Get-FileHash -LiteralPath "$trial\Binaries\Win64\UnrealEditor-Contention.dll").Hash | Set-Content "$dest\runtime.sha256"
    (Get-FileHash -LiteralPath "$trial\Config\DefaultGame.ini").Hash | Set-Content "$dest\game.sha256"
} finally {
    $lock.Delete($false)
}
