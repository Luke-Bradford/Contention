# One fixed sequence on the two private houses including a return to intact.
param([ValidateSet("Full","FullOther","Half","Quarter","HalfOther","QuarterOther","Live","Static","Swap")][string]$Mode="Half",[string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$pigment=$Mode -in @("Live","Static","Swap")
$group=if($pigment){"Pigment"}else{"Wash"}
$project=if($pigment){"pigment_project"}else{"wash_project"}
$work="$root\Saved\Court\Field\$group"
$trial="$work\$Mode\Trial"
$dest="$work\Stills\$Mode"
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge"
[void][IO.Directory]::CreateDirectory($dest)
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) { throw "Editor in use" }
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    if ((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $version) {
        throw "Check the build before capturing"
    }
    python "$PSScriptRoot\$project.py" $Mode
    if ($LASTEXITCODE) { throw "Check house project" }
    $sha=(Get-FileHash -LiteralPath "$work\$Mode\bindings.json").Hash
    . "$trial\tools\unreal\ContentionCapture.ps1"

    $schedule=@("1=showhud","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
        "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0","1.6=Contention.SoldierTint 0")
    $names=@()
    $opts=@($off,"-ContentionScenario=slice","-ContentionNoFog","-NoTextureStreaming")
    $day=Get-Content "$PSScriptRoot\daylight.json" -Raw | ConvertFrom-Json
    $plan="$PSScriptRoot\patina_views.json"
    $cfg=Get-Content $plan -Raw | ConvertFrom-Json -AsHashtable
    $opts+=@("-UseFixedTimeStep","-FPS=30")
    $t=5
    $sun=$null
    foreach ($stage in $cfg.steps.Keys) {
        $schedule+="$t=Contention.BuildingState 7 $($cfg.steps[$stage].state)"
        $t+=2
        foreach ($key in $cfg.steps[$stage].poses) {
            $low=$key.EndsWith("Sun")
            if($sun -ne $low) {
                $sky=if($low){"sun"}else{"cloud"}
                $schedule+="$t=Contention.LightRig $($day.$sky) $($day.Village.$sky)"
                $sun=$low
                $t+=2
            }
            $name=$stage+"_"+$key
            $pose=$cfg.poses[$key.Replace("Sun","")]
            if ($key -match '^game(\d+)') {
                $schedule+="$t=Contention.CameraGame $($Matches[1])"
                $schedule+="$($t+0.35)=Contention.CameraLook $pose"
                $t+=1
            } else {
                $schedule+="$t=Contention.CameraMatch $pose"
            }
            $file=("$dest\$name.json").Replace("\","/")
            $schedule+="$($t+1.95)=Contention.CameraWrite $file"
            $schedule+="$($t+2.3)=Shot"
            $names+=$name
            $t+=3
        }
    }
    $schedule+="$t=ListTextures"
    $duration=$t+3
    $run=Invoke-ContentionCapture -Name $Mode -Out $dest -Engine $Engine -Scalability 2 -LightPreset overcast -GameArgs $opts -Schedule $schedule -ShotNames $names -Seconds $duration -LogPattern "Battle view done|building village_house_4|Error:" | Select-Object ExitCode,WallSeconds,PeakMemoryMB
    $run
    if ($run.ExitCode -or (Select-String -LiteralPath "$dest\$Mode.log" -Pattern ': Error:|LogMaterial: Warning|Failed to compile Material|usage: Contention\.')) {throw "Check $Mode.log"}
    (Get-FileHash -LiteralPath $plan).Hash | Set-Content "$dest\views.sha256"
    (Get-FileHash -LiteralPath "$PSScriptRoot\daylight.json").Hash | Set-Content "$dest\sky.sha256"
    $sha | Set-Content "$dest\report.sha256"
    (Get-FileHash -LiteralPath "$trial\Binaries\Win64\UnrealEditor-Contention.dll").Hash | Set-Content "$dest\runtime.sha256"
    (Get-FileHash -LiteralPath "$PSCommandPath").Hash | Set-Content "$dest\script.sha256"
} finally {
    $lock.Delete($false)
}
