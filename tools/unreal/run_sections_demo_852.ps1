# The grey-box section pieces on village_house_1 (#852), without a fight: Contention.SectionDemo draws holed and breached sections
# on its first two faces and holed / open roof cells, then the camera looks from the RTS 150 m preset and from 25 m on each side.
# Usage: & tools/unreal/run_sections_demo_852.ps1 -Out D:\Contention\work\852\demo
param([Parameter(Mandatory = $true)][string]$Out, [string[]]$Extra = @(), [string]$Engine = "D:\UE\5.8")
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$at = @("6=Contention.SectionDemo 3", "8=Contention.CameraPreset rts150", "8.3=Contention.CameraLook 488 466 -90", "10=Shot",
    "12=Contention.CameraPreset ref100", "12.3=Contention.CameraLook 488 462 -90", "12.5=Contention.CameraHeight 25", "14=Shot",
    "16=Contention.CameraLook 498 466 -180", "18=Shot", "20=Contention.CameraLook 488 470 90", "22=Shot")
$names = @("demo_rts150", "demo_south_face", "demo_east_face", "demo_north_face")
$null = Invoke-ContentionCapture -Out $Out -Name "demo" -Schedule $at -ShotNames $names -Seconds 26 `
    -GameArgs $Extra -LogPattern "SectionDemo|Battle view done|Error:" -Engine $Engine
Get-Content "$Out\demo.log" | Select-String "SectionDemo"
