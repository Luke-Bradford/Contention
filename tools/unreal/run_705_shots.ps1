# The #705 evidence cameras: the village block at 150 m and 40 m (as #665/#697), plus house 2 and the church at 40 m and
# at a near oblique, each under both light presets, from one launch so the session, exposure and scalability are the same.
# Usage (PowerShell tool, from the repo root; about 3 min):
#   & tools/unreal/run_705_shots.ps1 -Out D:\Contention\work\705\before -EvOvercast 9 -EvLowSun 10     # level lights, exposure fixed
#   & tools/unreal/run_705_shots.ps1 -Out D:\Contention\work\705\after -Rig                            # #705 rigs (their own fixed EV)
# -Rig applies Contention.LightRig <preset>; without it the level's own overcast and Contention.LookSun lowsun are used
# and only the exposure is locked (-EvOvercast / -EvLowSun, EV100), so a before and an after differ in light and material only.
# -View <name> shoots one named view per preset (calibration runs); default shoots all of them.
# Shots (name_preset): village_150, village_40, house2_40, house2_obl, church_40, church_obl.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [switch]$Rig,
    [double]$EvOvercast = 9.0,
    [double]$EvLowSun = 10.0,
    [string[]]$View = @("village_150", "village_40", "house2_40", "house2_obl", "church_40", "church_obl"),
    [string[]]$Extra = @(),
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
# name -> look "x y yaw", height m, pitch. Yaw is the world yaw (0 east, -90 north, 180 west); the house's front is its east
# face (x = 498) and the church's door faces west (x = 464), so the oblique views stand off a corner and look at the front.
$views = @{
    village_150 = @("510 520 -90", 150, -52)
    village_40  = @("510 520 -90", 40, -52)
    house2_40   = @("492 491 -90", 40, -52)
    house2_obl  = @("494 490 160", 6, -20)
    church_40   = @("479 529 -90", 40, -52)
    church_obl  = @("470 524 -35", 12, -14)
}
$schedule = @("2=showhud")
$names = @()
$t = 50.0
foreach ($preset in @("overcast", "lowsun")) {
    if ($Rig) { $schedule += "$t=Contention.LightRig $preset" }
    else {
        if ($preset -eq "lowsun") { $schedule += "$t=Contention.LookSun lowsun" }
        $schedule += "$t=Contention.ExposureLock $(if ($preset -eq 'overcast') { $EvOvercast } else { $EvLowSun })"
    }
    $t += 7.0   # the sky light recaptures, the volumetric fog and Lumen settle
    foreach ($v in $View) {
        $c = $views[$v]
        $schedule += "$t=Contention.CameraLook $($c[0])"
        $schedule += "$($t + 0.2)=Contention.CameraHeight $($c[1])"
        $schedule += "$($t + 0.4)=Contention.CameraPitch $($c[2])"
        $t += 2.5
        $schedule += "$t=Shot"
        $names += "${v}_$preset"
        $t += 1.0
    }
    $t += 2.0
}
$null = Invoke-ContentionCapture -Out $Out -Name "s705" -Schedule $schedule -ShotNames $names -Seconds ([int]($t + 8)) -GameArgs $Extra `
    -LogPattern "fps|hash|LightRig|ExposureLock|LookSun|LogMaterial|Error" -Engine $Engine
