param($Mode,$Trial,$Engine,$Dest,$Off)
$meter=$Mode -like "Meter*" -or $Mode -eq "Tune"
$village=$Mode -like "*Village"
$level=if ($village) {""} else {"BenchmarkCourtWorks"}
$game=@($Off,"-NoTextureStreaming")
if ($village) {$game+=@("-ContentionScenario=slice","-ContentionNoFog")}
$settings=Get-Content "$PSScriptRoot\daylight.json" -Raw | ConvertFrom-Json
$scene=if ($village) {$settings.Village} else {$settings.City}
$lights=[ordered]@{}
foreach ($key in "cloud","sun") {
    $lights[$key]="$($settings.$key) $($scene.$key)"
}
$poses=[ordered]@{}
foreach ($pose in $scene.poses.PSObject.Properties) {
    if ($Mode -ne "Probe" -or $pose.Name -in "corner","row","shop") {
        $poses[$pose.Name]=$pose.Value
    }
}
New-Item -ItemType Directory -Force -Path $Dest | Out-Null
(Get-FileHash "$PSScriptRoot\daylight.json").Hash | Set-Content "$Dest\settings.sha256"
$schedule=@("1=showhud","1.1=r.ScreenPercentage 100","1.2=r.DynamicRes.OperationMode 0",
    "1.3=r.MotionBlurQuality 0","1.4=r.DepthOfFieldQuality 0","1.5=r.LensFlareQuality 0")
if ($meter) {
    & "$PSScriptRoot\day_meter.ps1" $Mode $Trial $Engine $Dest $level $village $schedule $lights $game
    return
}
$names=@()
$t=3
foreach ($light in $lights.Keys) {
    $schedule+="$t=Contention.LightRig $($lights[$light])"
    $t+=2
    foreach ($key in $poses.Keys) {
        $tag=$light+"_"+$key
        $names+=$tag
        if ($key -match '^game(\d+)$') {
            $schedule+="$t=Contention.CameraGame $($Matches[1])"
            $schedule+="$($t+0.35)=Contention.CameraLook $($poses[$key])"
            $t+=2
        } else {$schedule+="$t=Contention.CameraMatch $($poses[$key])"}
        $write=("$Dest\$tag.json").Replace("\","/")
        $schedule+="$($t+2.65)=Contention.CameraWrite $write"
        $schedule+="$($t+3)=Shot"
        $t+=4
    }
}
Invoke-ContentionCapture -Name $Mode -Level $level -Out $Dest -Engine $Engine -Scalability 3 -LightPreset overcast -GameArgs $game -Schedule $schedule -ShotNames $names -Seconds ([int]$t+3) -LogPattern "Battle view done|Error:" | Select-Object ExitCode,WallSeconds,PeakMemoryMB
