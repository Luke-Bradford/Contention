# Shots and frame times for the civilian fleet and the army vehicles (#628). Every run is off screen, at low priority
# (ContentionCapture.ps1, #461). Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_fleet_shots.ps1 -Out D:\Contention\work\628\after -Set street|frametime|battle|all [-Repeats 3]
# -Set street     the look-dev street, capped at 60 fps: 1 rts150 (the RTS preset, 150 m)  2 close40 (40 m up, looking north)
# -Set frametime  the same two views uncapped, 25 s, -Repeats times each (the issue wants 3): one line per run,
#                 "<view> run <n>: <fps> fps" in frametime.txt, and the median per view
# -Set battle     the slice scenario on map 01: a frame of the ADC start zone with units (the first ~45 s are shader
#                 preparation), and one of a bit later, so a vehicle the sim has damaged shows its model
# (The lineup of every vehicle in the look-dev level is run_vehicle_shots.ps1 -Set lineup.)
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("street", "frametime", "battle", "all")][string]$Set = "all",
    [ValidateRange(1, 10)][int]$Repeats = 3,
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

# The two street views: the RTS preset, and 40 m up above the first block's cars (their y 60 to 110).
$rts = @("3=Contention.CameraPreset off", "3.5=Contention.CameraLook 0 70 -90", "4=Contention.CameraPreset rts150")
$close = @("3=Contention.CameraPreset off", "3.5=Contention.CameraLook 0 100 -90", "4=Contention.CameraHeight 40",
    "4.5=Contention.CameraPitch -35")

if ($Set -in @("street", "all")) {
    $schedule = $rts + @("14=Shot") + @("15=Contention.CameraPreset off", "15.5=Contention.CameraLook 0 100 -90",
        "16=Contention.CameraHeight 40", "16.5=Contention.CameraPitch -35", "24=Shot")
    $null = Invoke-ContentionCapture -Out $Out -Name "street" -Schedule $schedule -ShotNames @("rts150", "close40") `
        -Seconds 26 -Level "Street" -LogPattern "fps|Error:" -Engine $Engine
}
if ($Set -in @("frametime", "all")) {
    New-Item -ItemType Directory -Force -Path $Out | Out-Null
    $lines = @()
    foreach ($view in @(@{ Name = "rts150"; Schedule = $rts }, @{ Name = "close40"; Schedule = $close })) {
        $fps = @()
        for ($n = 1; $n -le $Repeats; $n++) {
            $run = Invoke-ContentionCapture -Out (Join-Path $Out "frametime_$($view.Name)_$n") -Name "frametime" `
                -Schedule ($view.Schedule + @("20=Shot")) -ShotNames @($view.Name) -Seconds 25 -Level "Street" -MaxFps 0 `
                -LogPattern "fps|Error:" -Engine $Engine
            $text = Get-Content $run.Log -Raw
            if ($text -notmatch "= ([0-9.]+) fps") { throw "no fps line in $($run.Log)" }
            $fps += [double]$Matches[1]
            $lines += "$($view.Name) run ${n}: $($Matches[1]) fps"
        }
        $sorted = $fps | Sort-Object
        $lines += "$($view.Name) median: $($sorted[[int][Math]::Floor($sorted.Count / 2)]) fps of $($fps.Count) runs"
    }
    $lines | Set-Content (Join-Path $Out "frametime.txt")
    $lines
}
if ($Set -in @("battle", "all")) {
    $schedule = @("44=Contention.CameraLook 512 80 -90", "44.5=Contention.CameraPreset ref100", "50=Shot showui",
        "62=Shot showui")
    $null = Invoke-ContentionCapture -Out $Out -Name "battle" -Schedule $schedule -ShotNames @("adc_zone_start", "adc_zone_later") `
        -Seconds 64 -GameArgs @("-ContentionScenario=slice", "-ContentionNoFog") -LogPattern "fps|hash|Vehicle|Error" -Engine $Engine
}
