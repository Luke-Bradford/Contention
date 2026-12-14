# Same two-card arrangement and uncompressed buffers as the project's grey card meter.
param($Mode,$Trial,$Engine,$Dest,$Level,$Village,$Schedule,$Lights,$Game)
$dir="$Trial\Saved\Screenshots\WindowsEditor"
$schedule+="1.6=r.SaveEXR.CompressionQuality 0"
if ($Village) {
    $schedule+=@("4=Contention.CameraLook 441 485 -90","4.3=Contention.CameraHeight 45","4.6=Contention.CameraPitch -89")
    $locations="430 485 452 485"
} else {
    $schedule+="4=Contention.CameraMatch 280 210 45 -89 -90 50"
    $locations="269 210 291 210"
}
$t=6
foreach ($light in $Lights.Keys) {
    $schedule+="$t=Contention.LightRig $($Lights[$light])"
    $schedule+="$($t+1)=Contention.Cards $locations"
    $schedule+="$($t+9)=HighResShot 1 0 0 0 0 0 1 1"
    $t+=13
}
$start=Get-Date
try {
    Invoke-ContentionCapture -Name $Mode -Level $Level -Out $Dest -Engine $Engine -Scalability 3 -GameArgs $Game -Schedule $schedule -Seconds ($t+3) -LogPattern "Cards:|Battle view done|Error:" | Select-Object ExitCode,WallSeconds,PeakMemoryMB
} catch {
    # With manual EXR dumps the launcher counts only ordinary Shot commands. All other errors are fatal.
    if ($_.Exception.Message -notlike "capture '$Mode': the schedule has 0 Shot entries but the game wrote $($Lights.Count) stills; copied unnamed,*") {throw}
}
$exrs=@(Get-ChildItem -LiteralPath $dir -Filter "HighresScreenshot*_PreTonemapHDRColor.exr" | Where-Object { $_.LastWriteTime -gt $start } | Sort-Object LastWriteTime)
if ($exrs.Count -ne $Lights.Count) {throw "Missing new HDR shots"}
$i=0
foreach ($light in $Lights.Keys) {
    $base=$exrs[$i].FullName -replace "_PreTonemapHDRColor.exr$","_BaseColor.exr"
    if ((Get-Item $base).LastWriteTime -le $start) {throw "Stale base buffer"}
    Copy-Item -LiteralPath $exrs[$i].FullName -Destination "$Dest\$($light)_pre.exr"
    Copy-Item -LiteralPath $base -Destination "$Dest\$($light)_base.exr"
    $i++
}
(Get-FileHash "$PSCommandPath").Hash | Set-Content "$Dest\meter.sha256"
python "$PSScriptRoot\..\..\unreal\meter_cards.py" $Dest @($Lights.Keys)
if ($LASTEXITCODE) {throw "Check grey card masks"}
