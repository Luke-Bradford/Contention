# Buildings drawn by section from the sim (#852, docs/design/destruction-v2.md 11), on the battle map (the change is about the battle).
# Three mortar sections (squads 14-16, after the demo's 0-13) stand south of village_house_1 (building index 3, centre about 488, 466)
# and fire on its roof from 37 s, repeating every 8 s; the camera watches the house from the RTS 150 m preset, then from 45 m.
# A frame window is measured before the first strike and again after the last (same session, same camera: runs minutes apart differ
# by up to 30 % on the shared server). Stills: before, after the first salvo, after the last, and a close one on the walls.
# Usage (PowerShell tool, from the repo root; about 2 min):
#   & tools/unreal/run_sections_852.ps1 -Out D:\Contention\work\852\run1
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [string[]]$Extra = @(),
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$target = "488 466"
$at = @("2.4=Contention.Order spawn adc_guided_mortar 0 470 380", "2.5=Contention.Order spawn edp_mortar_team 0 488 380",
    "2.6=Contention.Order spawn psa_mortar_team 0 505 380",
    "30=Contention.CameraPreset rts150", "30.3=Contention.CameraLook 488 466 -90",
    "33=Contention.FrameWindow 3 before", "33.5=Shot")
foreach ($k in 0..5) {
    $t = 37 + 8 * $k
    $at += "$t=Contention.Order mission 14 $target"
    $at += "$($t + 0.1)=Contention.Order mission 15 $target"
    $at += "$($t + 0.2)=Contention.Order mission 16 $target"
}
$at += @("52=Shot", "70=Shot", "88=Contention.CameraPreset ref100", "88.3=Contention.CameraLook 488 466 -90", "88.5=Contention.CameraHeight 45", "90=Shot",
    "92=Contention.FrameWindow 3 after", "95=Shot")
$names = @("house_before", "house_salvo1_rts150", "house_salvo3_rts150", "house_close", "house_after_rts150")
$null = Invoke-ContentionCapture -Out $Out -Name "sections" -Schedule $at -ShotNames $names -Seconds 100 -MaxFps 0 `
    -GameArgs $Extra -LogPattern "Frame window|Destruction fx|Combat effects|Battle view done|Map view: building|hash|Error:|Warning:.*ection" -Engine $Engine
Get-Content "$Out\sections.log" | Select-String "Frame window"
