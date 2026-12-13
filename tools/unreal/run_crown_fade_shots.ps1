# Shots and frame times for the crown fade (#309, map01-dressing.md 2.7). Every run is off screen, at low priority
# (ContentionCapture.ps1, #461). Run under the shared editor lock.
# Usage (PowerShell tool, from the worktree):
#   & tools/unreal/run_crown_fade_shots.ps1 -Out D:\Contention\work\309\x -Set shots|frametime [-Repeats 3]
# The change is about the battle (a squad under the crowns of a wood), so these runs load map 01 with its demo forces; the
# first ~45 s are shader preparation. One rifle squad of the player's side is spawned (Contention.Order spawn) in the middle
# of wood_se (845, 290) and the camera looks at it.
# -Set shots      ref100 (100 m up, 45 degrees: the issue's view) with the fade on, then the same frame with Contention.CrownFade 0;
#                 the game camera at 60 m with the fade on, then off; and the ref100 frame on again with the HUD (unit markers)
# -Set frametime  the ref100 view uncapped, -Repeats times each way (fade on, fade off): "<way> run <n>: <fps> fps" in frametime.txt
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("shots", "frametime")][string]$Set = "shots",
    [ValidateRange(1, 10)][int]$Repeats = 3,
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

$spawn = @("8=Contention.Order spawn adc_rifle_squad 0 845 290")
function Ref100([double]$t) {
    return @("$t=Contention.CameraPreset off", "$($t + 0.2)=Contention.CameraLook 845 290 -90", "$($t + 0.5)=Contention.CameraPreset ref100")
}
function Game60([double]$t) {
    return @("$t=Contention.CameraPreset off", "$($t + 0.2)=Contention.CameraLook 845 290 -90", "$($t + 0.5)=Contention.CameraGame 60")
}
$pattern = "fps|Error:|Crown fade|Order"

if ($Set -eq "shots") {
    $s = $spawn + (Ref100 40) + @("48=Shot", "49=Contention.CrownFade 0", "51=Shot", "52=Contention.CrownFade 1") `
        + (Game60 53) + @("58=Shot", "59=Contention.CrownFade 0", "61=Shot", "62=Contention.CrownFade 1") `
        + (Ref100 63) + @("68=Shot showui")
    $null = Invoke-ContentionCapture -Out $Out -Name "crowns" -Schedule $s `
        -ShotNames @("ref100_fade_on", "ref100_fade_off", "game60_fade_on", "game60_fade_off", "ref100_fade_on_hud") `
        -Seconds 71 -LogPattern $pattern -Engine $Engine
}
if ($Set -eq "frametime") {
    New-Item -ItemType Directory -Force -Path $Out | Out-Null
    $lines = @()
    foreach ($way in @(@{ Name = "on"; Cmd = @() }, @{ Name = "off"; Cmd = @("9=Contention.CrownFade 0") })) {
        $fps = @()
        for ($n = 1; $n -le $Repeats; $n++) {
            $run = Invoke-ContentionCapture -Out (Join-Path $Out "frametime_$($way.Name)_$n") -Name "frametime" `
                -Schedule ($spawn + $way.Cmd + (Ref100 10) + @("50=Shot")) -ShotNames @("ref100") -Seconds 55 -MaxFps 0 `
                -LogPattern $pattern -Engine $Engine
            $text = Get-Content $run.Log -Raw
            if ($text -notmatch "= ([0-9.]+) fps") { throw "no fps line in $($run.Log)" }
            $fps += [double]$Matches[1]
            $lines += "$($way.Name) run ${n}: $($Matches[1]) fps"
        }
        $sorted = $fps | Sort-Object
        $lines += "$($way.Name) median: $($sorted[[int][Math]::Floor($sorted.Count / 2)]) fps of $($fps.Count) runs"
    }
    $lines | Set-Content (Join-Path $Out "frametime.txt")
    $lines
}
