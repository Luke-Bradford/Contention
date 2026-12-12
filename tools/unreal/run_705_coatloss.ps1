# The look-dev coat loss on village_house_2 (#705 item 6): the render coat lost in a 1.3 m patch of the east face, the brick behind
# it shown with its own colour, relief and roughness, under the overcast rig and under the low-sun rig; plus the same view with the coat
# whole. Shots: whole_overcast, lost_overcast, lost_lowsun. Usage: & tools/unreal/run_705_coatloss.ps1 -Out D:\Contention\work\705\coatloss
param([Parameter(Mandatory = $true)][string]$Out, [string[]]$Extra = @(), [string]$Engine = "D:\UE\5.8")
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$s = @("2=showhud", "50=Contention.CameraLook 496 489.6 160", "50.2=Contention.CameraHeight 5", "50.4=Contention.CameraPitch -18",
    "50.6=Contention.LightRig overcast", "58=Shot",
    "59=Contention.CoatLoss 498 488.6 1.5 1.3", "62=Shot",
    "63=Contention.LightRig lowsun", "72=Shot")
$names = @("whole_overcast", "lost_overcast", "lost_lowsun")
$null = Invoke-ContentionCapture -Out $Out -Name "coat" -Schedule $s -ShotNames $names -Seconds 78 -GameArgs $Extra -LogPattern "CoatLoss|Error:" -Engine $Engine *> $null
