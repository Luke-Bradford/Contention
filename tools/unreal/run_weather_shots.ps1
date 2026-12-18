# Shots and frame times for the sim's weather on screen (#940, docs/design/weather.md 7). Every run is off screen, at low
# priority (ContentionCapture.ps1, #461). Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_weather_shots.ps1 -Out D:\Contention\work\940\x -Set shots|contrast|frametime|battle|all [-Exposure 1.5] [-Repeats 3]
# -Set shots      the look-dev street under -ContentionWeather=<preset> for clear, mist, fog and heavy_rain: two views each,
#                 1 rts150 (the RTS preset, 150 m)  2 close40 (40 m up, pitch -35, looking north), with the HUD (the
#                 weather readout beside the clock). The log's "Weather:" line gives each preset's fog numbers and the
#                 focus transmittance at both views (7.1: at least 0.6).
# -Set contrast   rts150 for clear, fog and dense_fog at a fixed exposure (EV100 -Exposure, default 1.5 for the street): the
#                 same frame with and without the weather fog, so the drawn contrast can be measured without the auto exposure
#                 moving between them. Measure in linear light (decode sRGB first): there the centre's spread under fog over
#                 its spread in clear is about the fog's transmittance times (1 - the preset's sun_dim) for the sunlit part.
# -Set frametime  rts150 uncapped, 25 s, clear and heavy_rain interleaved -Repeats times each (a noisy server dips either
#                 side): one line per run, "<preset> run <n>: <fps> fps" in frametime.txt, and the median per preset
# -Set battle     the slice on map 01 (its own schedule: fog lifting to mist over the first two minutes), one frame of the
#                 ADC start zone with the HUD once the shaders are ready; the run lasts past tick 1,200 for its hash line
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("shots", "contrast", "frametime", "battle", "all")][string]$Set = "all",
    [ValidateRange(0, 20)][double]$Exposure = 1.5,
    [ValidateRange(1, 10)][int]$Repeats = 3,
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

# The two street views of run_fleet_shots.ps1: the RTS preset, and 40 m up above the first block (its y 60 to 110).
$rts = @("3=Contention.CameraPreset off", "3.5=Contention.CameraLook 0 70 -90", "4=Contention.CameraPreset rts150")

if ($Set -in @("shots", "all")) {
    foreach ($preset in @("clear", "mist", "fog", "heavy_rain")) {
        $schedule = $rts + @("14=Shot showui") + @("15=Contention.CameraPreset off", "15.5=Contention.CameraLook 0 100 -90",
            "16=Contention.CameraHeight 40", "16.5=Contention.CameraPitch -35", "24=Shot showui")
        $null = Invoke-ContentionCapture -Out $Out -Name $preset -Schedule $schedule -ShotNames @("rts150", "close40") `
            -Seconds 26 -Level "Street" -GameArgs @("-ContentionWeather=$preset") -LogPattern "Weather|fps|Error:" -Engine $Engine
    }
}
if ($Set -in @("contrast", "all")) {
    foreach ($preset in @("clear", "fog", "dense_fog")) {
        $null = Invoke-ContentionCapture -Out $Out -Name "ev_$preset" -Schedule ($rts + @("14=Shot")) -ShotNames @("rts150") `
            -Seconds 16 -Level "Street" -ExposureEv $Exposure -GameArgs @("-ContentionWeather=$preset") -LogPattern "Weather|Error:" `
            -Engine $Engine
    }
}
if ($Set -in @("frametime", "all")) {
    New-Item -ItemType Directory -Force -Path $Out | Out-Null
    $lines = @()
    $fps = @{ "clear" = @(); "heavy_rain" = @() }
    for ($n = 1; $n -le $Repeats; $n++) {
        foreach ($preset in @("clear", "heavy_rain")) {
            $run = Invoke-ContentionCapture -Out (Join-Path $Out "frametime_${preset}_$n") -Name "frametime" `
                -Schedule ($rts + @("20=Shot")) -ShotNames @("rts150") -Seconds 25 -Level "Street" -MaxFps 0 `
                -GameArgs @("-ContentionWeather=$preset") -LogPattern "fps|Error:" -Engine $Engine
            $text = Get-Content $run.Log -Raw
            if ($text -notmatch "= ([0-9.]+) fps") { throw "no fps line in $($run.Log)" }
            $fps[$preset] += [double]$Matches[1]
            $lines += "$preset run ${n}: $($Matches[1]) fps"
        }
    }
    foreach ($preset in @("clear", "heavy_rain")) {
        $sorted = $fps[$preset] | Sort-Object
        $lines += "$preset median: $($sorted[[int][Math]::Floor($sorted.Count / 2)]) fps of $($sorted.Count) runs"
    }
    $lines | Set-Content (Join-Path $Out "frametime.txt")
    $lines
}
if ($Set -in @("battle", "all")) {
    $schedule = @("44=Contention.CameraLook 512 80 -90", "44.5=Contention.CameraPreset rts150", "50=Shot showui")
    $null = Invoke-ContentionCapture -Out $Out -Name "battle" -Schedule $schedule -ShotNames @("slice_rts150") `
        -Seconds 64 -GameArgs @("-ContentionScenario=slice") -LogPattern "Weather|weather|fps|hash|Error" -Engine $Engine
}
