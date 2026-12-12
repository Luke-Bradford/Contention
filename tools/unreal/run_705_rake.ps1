# Raking-light sweep of one wall (village_house_2's east face) and one roof slope (its east slope) for #705: the low-sun rig with the sun
# at 8 degrees (wall) or 14 degrees (roof) from the north then from the south, i.e. along the surface, so relief throws shadow;
# then the same raking light with Nanite tessellation off (r.Nanite.Tessellation 0), so the displacement's share is visible.
# Shots: wall_n, wall_s, wall_notess, roof_n, roof_s, roof_notess. Usage: & tools/unreal/run_705_rake.ps1 -Out D:\Contention\work\705\rake
param([Parameter(Mandatory = $true)][string]$Out, [string[]]$Extra = @(), [string]$Engine = "D:\UE\5.8")
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$wall = @("Contention.CameraLook 498 489 -135", "Contention.CameraHeight 2.6", "Contention.CameraPitch -18")
$roof = @("Contention.CameraLook 495 489 -135", "Contention.CameraHeight 9", "Contention.CameraPitch -38")
$s = @("2=showhud")
$t = 50.0
$names = @()
foreach ($view in @(@("wall", $wall, -8, 10.5), @("roof", $roof, -14, 11.0))) {
    foreach ($c in $view[1]) { $s += "$t=$c"; $t += 0.2 }
    $s += "$t=r.Nanite.Tessellation 1"
    foreach ($az in @(@("n", 90), @("s", -90))) {
        $s += "$t=Contention.LightRig lowsun pitch=$($view[2]) yaw=$($az[1]) ev=$($view[3])"
        $t += 9.0
        $s += "$t=Shot"; $names += "$($view[0])_$($az[0])"; $t += 1.0
    }
    $s += "$t=r.Nanite.Tessellation 0"; $t += 1.0
    $s += "$t=Contention.LightRig lowsun pitch=$($view[2]) yaw=90 ev=$($view[3])"; $t += 8.0
    $s += "$t=Shot"; $names += "$($view[0])_notess"; $t += 1.0
}
$null = Invoke-ContentionCapture -Out $Out -Name "rake" -Schedule $s -ShotNames $names -Seconds ([int]($t + 5)) -GameArgs $Extra -LogPattern "LightRig|Error:" -Engine $Engine *> $null
