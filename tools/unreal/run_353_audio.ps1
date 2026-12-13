# Combat audio budget run (#353, docs/design/combat-audio.md 15 acceptance). Stages the #341 firefight south of the village
# on map 01 (run_vfx_proof.ps1: two ADC rifle squads and an MG team at y 342-350 against two EDP rifle squads and an MG team at
# y 415-420 from 30 s, an ADC guided mortar mission on the EDP line at 37 s, a smoke grenade at 44 s) and listens to it from
# the focus (435, 360), 10-18 m behind the ADC line on the EDP line of fire, once per camera height (close, tactical,
# operational). No stills: the run's product is the "Combat audio:" summary line of each height (scheduled, started,
# dropped, replaced, peak voices by category).
#
# Contention.AudioDryRun 1 counts a one-shot of a set with no files as a 3 s voice, so the voice budget (11) is measured
# before the sets have files; with files in /Game/Audio the same run counts the real voices. The launcher starts the game
# with -nosound (no audio device): nothing is heard, the bookkeeping is the same.
# Usage (repo root, PowerShell; take the shared editor lock first):  & tools/unreal/run_353_audio.ps1 -Out D:\Contention\work\353
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [int[]]$Heights = @(20, 90, 1500),
    [string]$Focus = "435 360 -90",
    [int]$Seconds = 66,
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
New-Item -ItemType Directory -Force $Out | Out-Null
$stage = @("2.4=Contention.Order spawn adc_guided_mortar 0 420 150",
    "30=Contention.Order spawn adc_rifle_squad 0 430 345", "30.1=Contention.Order spawn adc_mg_team 0 465 342",
    "30.2=Contention.Order spawn adc_rifle_squad 0 400 350",
    "30.3=Contention.Order spawn edp_rifle_squad 1 430 415", "30.4=Contention.Order spawn edp_mg_team 1 462 420",
    "30.5=Contention.Order spawn edp_rifle_squad 1 400 415",
    "37=Contention.Order mission 14 440 418", "44=Contention.Order smoke 15 0 20")
$summary = @()
foreach ($h in $Heights) {
    $at = $stage + @("0.5=Contention.AudioDryRun 1", "1=Contention.CameraLook $Focus", "1.5=Contention.CameraGame $h")
    $run = Invoke-ContentionCapture -Out $Out -Name "audio_$h" -Schedule $at -Seconds $Seconds `
        -GameArgs @("-ContentionAdvanceTo=512,520") -LogPattern "Battle view done|Combat audio|hash|Error:" -Engine $Engine
    $line = Select-String -Path $run.Log -Pattern "Combat audio: \d+ scheduled" | Select-Object -Last 1
    $fps = Select-String -Path $run.Log -Pattern "Battle view done" | Select-Object -Last 1
    $summary += "height $h m: $($line.Line)"
    $summary += "height $h m: $($fps.Line)"
}
$summary | Set-Content (Join-Path $Out "summary.txt")
$summary
