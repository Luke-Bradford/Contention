# One art-only replacement in an independent copy of the real Battle project.
param([ValidateSet("Stock","Yards","Loft","Granary","Damage")][string]$Set="Stock",
      [switch]$Import,[switch]$Front,[switch]$Porch,[string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$dir="$root\Saved\Court\Field"
$trial="$dir\Trial"
$mesh="Content\Environment\Buildings\Meshes\SM_village_house_1.uasset"
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives"
python "$PSScriptRoot\field_snapshot.py" --verify
if ($LASTEXITCODE) { throw "Check the isolated project" }
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) { throw "Editor busy." }
    $installed=(Get-FileHash -LiteralPath "$root\$mesh").Hash
    $runtime=Get-Content "$dir\runtime.json" -Raw -ErrorAction SilentlyContinue | ConvertFrom-Json
    if ($runtime -and -not $runtime.signatures.'Config/DefaultGame.ini') { throw "Pin the game settings with the build." }
    $engineVersion=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw | ConvertFrom-Json).BuildId
    if ((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw | ConvertFrom-Json).BuildId -ne $engineVersion) {
        throw "Engine rebuilt. Pin a matching runtime and recapture from Stock."
    }
    $dest="$dir\$Set"
    [void][IO.Directory]::CreateDirectory($dest)
    if ($Set -eq "Damage") {
        if ((Get-FileHash -LiteralPath "$trial\$mesh").Hash -ne (Get-Content "$dir\Granary\capture.sha256")) {
            throw "Import and capture the workshop before testing state changes."
        }
        $statePaths=@(1,2 | ForEach-Object { "$trial\$($mesh.Replace('.uasset',"_s$_.uasset"))" })
    }
    if ($Front -or $Porch) {
        if ($Import -or ($Front -and $Porch) -or $Set -notin "Loft","Granary") { throw "Use Front or Porch after the house capture" }
        $expected=Get-Content "$dest\import.sha256"
        $active=(Get-FileHash -LiteralPath "$trial\$mesh").Hash
        $dest=if ($Porch) { "$dest\Porch" } else { "$dest\Front" }
        [void][IO.Directory]::CreateDirectory($dest)
        if ($active -ne $expected) {
            # Reuse the exact prior private import. Restore the active one after the run.
            $saved=Get-ChildItem -LiteralPath "$dir\Loft","$dir\Granary" -Filter "prior-*.uasset" |
                Where-Object { (Get-FileHash -LiteralPath $_.FullName).Hash -eq $expected } |
                Select-Object -First 1
            if (-not $saved) { throw "No matching test package for $Set" }
            $hold="$dest\saved-$([guid]::NewGuid()).uasset"
            Copy-Item -LiteralPath "$trial\$mesh" -Destination $hold
            if ((Get-FileHash -LiteralPath $hold).Hash -ne $active) { throw "Trial changed" }
            $restore=$hold
            Copy-Item -LiteralPath $saved.FullName -Destination "$trial\$mesh" -Force
        }
        if ((Get-FileHash -LiteralPath "$trial\$mesh").Hash -ne $expected) { throw "Wrong house for front lighting" }
    } elseif ($Set -eq "Stock") {
        if ($Import) { throw "Stock is the original control" }
        $sources="$trial\Content\Environment\Dressing\Meshes"
        foreach ($part in "garage_0","garage_1","garage_2","privy_0","privy_1","privy_2","hen_house_0","lean_to_0") {
            $name="SM_prop_$part.uasset"
            if (Test-Path -LiteralPath "$root\Content\Environment\Dressing\Meshes\$name") { throw "New shared mesh $name" }
            if (Test-Path -LiteralPath "$sources\$name") {
                Move-Item -LiteralPath "$sources\$name" -Destination "$dest\$([guid]::NewGuid())-$name"
            }
        }
        if ((Get-FileHash -LiteralPath "$trial\$mesh").Hash -ne $installed) {
            Copy-Item -LiteralPath "$root\$mesh" -Destination "$trial\$mesh" -Force
        }
    } elseif ($Import) {
        if ($Set -eq "Yards") {
            if ((Get-FileHash -LiteralPath "$trial\$mesh").Hash -ne $installed) {
                Copy-Item -LiteralPath "$root\$mesh" -Destination "$trial\$mesh" -Force
            }
        } elseif ($Set -ne "Damage") {
            # A GLB reimport leaves old build settings on the FBX. Keep the
            # previous private package outside Content for a clean import.
            $private=Get-Item -LiteralPath "$trial\$mesh" -ErrorAction Stop
            $sha=(Get-FileHash -LiteralPath $private.FullName).Hash
            $known=@($installed)
            foreach ($tag in "Loft","Granary") {
                if (Test-Path "$dir\$tag\import.sha256") {
                    $known+=Get-Content -LiteralPath "$dir\$tag\import.sha256"
                }
            }
            if ($sha -notin $known -or $private.FullName -ne "$trial\$mesh") { throw "Unknown private mesh" }
            $previous="$dest\prior-$([guid]::NewGuid()).uasset"
            Move-Item -LiteralPath $private.FullName -Destination $previous -ErrorAction Stop
        }
        $env:CONTENTION_FIELD_VARIANT=$Set
        $log="$dest\Import.log"
        & "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$trial\Contention.uproject" -run=pythonscript "-script=$PSScriptRoot\import_field.py" -unattended -nosplash -nosound -RenderOffscreen "-abslog=$log" $off
        if ($LASTEXITCODE -ne 0 -or -not (Select-String -LiteralPath $log -SimpleMatch "Field trial imported $Set")) {
            if ($previous -and -not (Test-Path -LiteralPath "$trial\$mesh")) {
                Copy-Item -LiteralPath $previous -Destination "$trial\$mesh"
            }
            throw "Trial import failed. Check $log"
        }
        (Get-FileHash -LiteralPath "$trial\$mesh").Hash | Set-Content "$dest\import.sha256"
        if ($Set -eq "Damage") {
            (Get-FileHash -LiteralPath $statePaths).Hash | Set-Content "$dest\states.sha256"
        }
        return
    } elseif ((Get-Content "$dest\import.sha256") -ne (Get-FileHash -LiteralPath "$trial\$mesh").Hash) {
        throw "Import $Set into the independent test project first."
    }
    . "$trial\tools\unreal\ContentionCapture.ps1"
    $schedule=@("1=showhud","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
        "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0")
    $t=3
    $names=@()
    $poses=@(40,90,150,"ridge","yard","lane","west")
    if ($Set -eq "Damage") {
        $poses=@()
        $found=(Get-FileHash -LiteralPath $statePaths).Hash
        if (Compare-Object (Get-Content "$dest\states.sha256") $found) { throw "State imports changed" }
        $features=(Get-Content "$trial\data\maps\greybox_01\map.json" -Raw | ConvertFrom-Json).features
        $ids=@($features | Where-Object type -eq "building" | Select-Object -ExpandProperty id)
        $index=$ids.IndexOf("village_house_1")
        if ($index -lt 0) { throw "Check house index" }
        $schedule+="2=Contention.LightRig lowsun pitch=-25 yaw=123 sky=3.8 angle=1.5 ev=12"
        # Bring the intact house into view before measuring it. Every wall view
        # should arrive from the same game camera, including the first one.
        $schedule+=@("3=Contention.CameraMatch 492.94 473.66 1.905 -2 90 96",
                     "6=Contention.CameraMatch 502.8 479.2 6.4 -6 131 71",
                     "9=Contention.CameraGame 40","9.3=Contention.CameraLook 488.667 465.667 106")
        $t=12
        foreach ($state in 0,1,2,1,-1) {
            $prefix=@("whole","chipped","open","back","restore")[[int]($names.Count/3)]
            $schedule+="$t=Contention.BuildingState $index $state"
            $t+=4
            foreach ($view in "wall","yard","40") {
                $key="${prefix}_$view"
                $address=("$dest\$key.json").Replace("\","/")
                switch ($view) {
                    "wall" {$schedule+="$t=Contention.CameraMatch 492.94 473.66 1.905 -2 90 96"}
                    "yard" {$schedule+="$t=Contention.CameraMatch 502.8 479.2 6.4 -6 131 71"}
                    "40" {
                        $schedule+="$t=Contention.CameraGame 40"
                        $schedule+="$($t+0.3)=Contention.CameraLook 488.667 465.667 106"
                    }
                }
                $schedule+="$($t+1.9)=Contention.CameraWrite $address"
                $schedule+="$($t+2.4)=Shot"
                $names+=$key
                $t+=3
            }
        }
    }
    if ($Porch) {
        $poses=@()
        $schedule+="2=Contention.LightRig overcast pitch=-32 yaw=123 sky=7 angle=8 ev=11.85"
        $schedule+=@("3=Contention.CameraGame 40","3.3=Contention.CameraLook 488.667 465.667 106")
        $t=8
    } elseif ($Front) {
        $schedule+="2=Contention.LightRig lowsun pitch=-25 yaw=123 sky=3.8 angle=1.5 ev=12"
        $poses=@(40,"ridge","yard")
    }
    foreach ($h in $poses) {
        $pose=switch ($h) {
            "ridge" {"498.5 482 16.35 -26 114 58"}
            "yard"  {"502.8 479.2 6.4 -6 131 71"}
            "lane"  {"535 456 52 -37 -108 65"}
            "west"  {"478 488 29 -38 65 57"}
        }
        if ($pose) {
            $schedule+="$t=Contention.CameraMatch $pose"
        } else {
            $schedule+="$t=Contention.CameraGame $h"
            $schedule+="$($t+0.3)=Contention.CameraLook 488.667 465.667 106"
        }
        if ($h -eq 40) { $t+=3 }
        $write=("$dest\$h.json").Replace("\","/")
        $schedule+="$($t+1.6)=Contention.CameraWrite $write"
        $schedule+="$($t+2)=Shot"
        $names+="$h"
        $t+=3
    }
    $extras=if ($Set -eq "Damage") {
        @()
    } elseif ($Porch) {
        @(@("yard","502.8 479.2 6.4 -6 131 71"),
          @("approach","502 475 2.04 9 149 71"),
          @("wall","492.94 473.66 1.905 -2 90 96"),
          @("drain","495.55 472.78 1.54 1 70 71"),
          @("door","505.1 468.5 1.93 5 166 70"),
          @("gable","507.9 477.9 3.22 3 146 67"),
          @("weststore","481.5 483.4 4.2 -15 37 53"),
          @("eaststore","544 451 4.1 -13 -155 55"),
          @("crossing","512 421 43 -42 -90 57"),
          @("street","511 445 4.2 -3 -94 70"))
    } elseif ($Front) {
        @(@("gate","499.4 485 5.25 0 118 64"),
          @("garage","481.5 483.4 4.2 -15 37 53"),
          @("drive","544 451 4.1 -13 -155 55"))
    } elseif ($Set -in "Stock","Yards") {
        @( @("garage","481.5 483.4 4.2 -15 37 53"),
                           @("drive","544 451 4.1 -13 -155 55"),
                           @("store","472 480 4 -16 134 46"),
                           @("coop","481.2 589.7 3.3 -17 143 43"),
                           @("lean","577 573 4 -18 -125 51"))
    } else {
        @(@("sun","502 449 11 -17 -127 62"),
          @("wash","482 468.5 4 -13 -40 52"),
          @("run","470 579 3.1 -13 -50 43"),
          @("shed","566 574 3.2 -13 -49 51"))
    }
    foreach ($extra in $extras) {
        $key=$extra[0]
        $write=("$dest\$key.json").Replace("\","/")
        $schedule+="$t=Contention.CameraMatch $($extra[1])"
        $schedule+="$($t+1.6)=Contention.CameraWrite $write"
        $schedule+="$($t+2)=Shot"
        $names+=$key
        $t+=3
    }
    $light=if ($Porch) { "overcast" } else { "lowsun" }
    $game=@{Name=$Set;Out=$dest;Engine=$Engine;Scalability=2;LightPreset=$light
        GameArgs=@($off,"-ContentionScenario=slice","-ContentionNoFog","-NoTextureStreaming")
        LogPattern="building village_house_1|LightRig lowsun:|CameraGame:|Battle view done|LogMaterial: Warning|Error:"}
    Invoke-ContentionCapture @game -Schedule $schedule -ShotNames $names -Seconds ($t+2) |
        Select-Object ExitCode,WallSeconds,PeakMemoryMB
    if (Select-String -LiteralPath "$dest\$Set.log" -Pattern ': Error:|LogMaterial: Warning') { throw "Check $Set.log" }
    (Get-FileHash -LiteralPath "$trial\$mesh").Hash | Set-Content "$dest\capture.sha256"
    (Get-FileHash -LiteralPath "$trial\Binaries\Win64\UnrealEditor-Contention.dll").Hash | Set-Content "$dest\runtime.sha256"
    (Get-FileHash -LiteralPath "$trial\Config\DefaultGame.ini").Hash | Set-Content "$dest\game.sha256"
} finally {
    if ($restore) {
        Copy-Item -LiteralPath $restore -Destination "$trial\$mesh" -Force
        if ((Get-FileHash -LiteralPath "$trial\$mesh").Hash -ne $active) { throw "Verify the active trial package" }
    }
    $lock.Delete($false)
    if ($installed -and (Get-FileHash -LiteralPath "$root\$mesh").Hash -ne $installed) { throw "Shared package changed." }
}
