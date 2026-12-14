# Pin the same live roster and fixed timestep for the second pack.
param([ValidateSet("Trace","Dyed","Mend")][string]$Mode="Mend",[switch]$Import,
    [ValidateSet("Cloud","Sun","PlainCloud","PlainSun","Follow","FollowSun","Uniform","Repeat","Close","CloseSun","Scout")][string[]]$Runs=@(),
    [string]$Engine="D:\UE\5.8")
if ($Mode -ne "Mend" -and $Import) {throw "Mend only"}
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$study="$root\Saved\Court\Field\Satchel"
$work=if($Mode -eq "Mend"){"$study\$Mode"}else{"$root\Saved\Court\Field\Twill\$Mode"}
$trial="$work\Trial"
$day=Get-Content "$PSScriptRoot\daylight.json" -Raw | ConvertFrom-Json
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge"
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) { throw "Editor in use" }
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    if ((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $version) {
        throw "Pin a matching build before capturing"
    }
    $bad=': Error:|LogMaterial: Warning|Failed to compile Material|LoadErrors: While trying to load package|FPackageName: Skipped package /Game/'
    if($Import) {
        python "$PSScriptRoot\satchel_project.py" --initial
        if($LASTEXITCODE){throw "Check private reference"}
        $scriptName="satchel_import"
        $success="Verified second EDP canvas"
        $log="$work\Import.log"
        $self=Get-Process -Id $PID
        $priority=$self.PriorityClass
        try {
            $self.PriorityClass="BelowNormal"
            & "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$trial\Contention.uproject" -run=pythonscript "-script=$PSScriptRoot\$scriptName.py" -unattended -nosplash -nosound -RenderOffscreen "-abslog=$log" $off
        } finally { $self.PriorityClass=$priority }
        if ($LASTEXITCODE -or -not (Select-String -LiteralPath $log -SimpleMatch $success) -or
            (Select-String -LiteralPath $log -Pattern $bad)) {throw "Check $log"}
    }
    if($Mode -eq "Trace"){python "$PSScriptRoot\twill_project.py" Trace}
    elseif($Mode -eq "Dyed"){python "$PSScriptRoot\twill_dye.py"}
    else{python "$PSScriptRoot\satchel_project.py"}
    if($LASTEXITCODE){throw "Check treatment"}
    $sha=(Get-FileHash "$work\bindings.json").Hash
    . "$trial\tools\unreal\ContentionCapture.ps1"
    foreach($Set in $Runs){
        $dest="$study\Stills\$Set\$Mode"
        [void][IO.Directory]::CreateDirectory($dest)
        $switch=if ($Set -eq "Uniform"){0}else{1}
        $sky=if ($Set.EndsWith("Sun")){"sun"}else{"cloud"}
        $schedule=@("1=Contention.SoldierLooks $switch","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
            "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0",
            "3=Contention.Battle greybox_01 slice","4=showhud","4.6=Contention.SoldierTint 0","5=Contention.LightRig $($day.$sky) $($day.Village.$sky)")
        $plan=if($Set -eq "Scout"){"satchel_scout"}elseif($Set.StartsWith("Follow")){"satchel_views"}else{"wardrobe_views"}
        $poses=Get-Content "$PSScriptRoot\$plan.json" -Raw|ConvertFrom-Json -AsHashtable
        if($Set.StartsWith("Close")){$poses.edpPass="310 952 2.4 -5.6 9.3 12"}
        if($Set.StartsWith("Plain")){
            $fixed=[ordered]@{}
            foreach($key in $poses.Keys){
                if($key -match '^edp(40|90)'){$fixed[$key.Replace("Tint","Plain")]=$poses[$key]}
            }
            $poses=$fixed
        }elseif($Set -notin @("Cloud","Repeat","Uniform")){
            foreach($key in @($poses.Keys)){if($key.StartsWith("adc")){$poses.Remove($key)}}
        }
        $t=10
        foreach($key in $poses.Keys){
            $pose=$poses[$key]
            if($key -match '^(?:adc|edp)(40|90)'){
                $schedule+="$t=Contention.CameraGame $($Matches[1])"
                $schedule+="$($t+.25)=Contention.CameraLook $pose"
            } else {
                $schedule+="$t=Contention.CameraMatch $pose"
            }
            if ($key.EndsWith('Tint')) {
                $schedule+="$($t+.45)=Contention.SoldierTint 1"
            } else {
                $schedule+="$($t+.45)=Contention.SoldierTint 0"
            }
            $write=("$dest\$key.json").Replace("\","/")
            $schedule+="$($t+1.93)=Contention.CameraWrite $write"
            $schedule+="$($t+2.33)=Shot"
            $t+=3
        }
        $run=Invoke-ContentionCapture -Name $Mode -Out $dest -Engine $Engine -Scalability 2 -LightPreset overcast -GameArgs @($off,"-ContentionScenario=slice","-ContentionNoFog","-NoTextureStreaming","-UseFixedTimeStep","-FPS=30") -Schedule $schedule -ShotNames @($poses.Keys) -Seconds ([int]$t+3) -LogPattern "Battle view done|Error:" | Select-Object ExitCode,WallSeconds,PeakMemoryMB
        $run
        if ($run.ExitCode -or (Select-String -LiteralPath "$dest\$Mode.log" -Pattern $bad)) { throw "Check $Mode.log" }
        (Get-FileHash "$PSScriptRoot\$plan.json").Hash | Set-Content "$dest\views.sha256"
        (Get-FileHash "$PSScriptRoot\daylight.json").Hash | Set-Content "$dest\sky.sha256"
        $sha | Set-Content "$dest\report.sha256"
        (Get-FileHash -LiteralPath "$trial\Binaries\Win64\UnrealEditor-Contention.dll").Hash | Set-Content "$dest\runtime.sha256"
        (Get-FileHash -LiteralPath "$PSCommandPath").Hash | Set-Content "$dest\script.sha256"
    }
} finally {
    $lock.Delete($false)
}
