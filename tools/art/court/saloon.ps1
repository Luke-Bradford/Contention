# Private comparison of the parked and burnt saloon in Brodek.
param([ValidateSet("Control","Import","Saloon")][string]$Mode="Saloon",[string]$Engine="D:\UE\5.8")
$poses=[ordered]@{
    street="516.6 490.3 1.51 -6 44.34 53"; drive="497.7 472.6 1.51 -6 -45.66 53"
    farm="196.6 406.3 1.51 -6 44.34 53"; wreck="516.6 462.3 1.51 -6 44.34 53"
    streetRear="525.4 481.7 1.51 -6 -135.66 53"; driveRear="506.3 481.4 1.51 -6 134.34 53"
    farmRear="205.4 397.7 1.51 -6 -135.66 53"; wreckRear="525.4 453.7 1.51 -6 -135.66 53"
    flank="515.2 486 1.23 -4 0 55"; shell="515.2 458 1.23 -4 0 55"
    farmSide="195.2 402 1.23 -4 0 55"; driveSide="502 471.2 1.23 -4 -90 55"
    front="520.6 490.55 1.15 -5 84.98 46"; rear="521.4 481.45 1.17 -5 -95.02 46"
    rim="518.4 487.88 .61 -7 11 45"; seat="518.3 487.56 1.38 -7 27 51"
    inside="518.3 459.56 1.38 -10 27 51"; grille="519.32 489.62 1.27 -17 54 55"
    lane="512.6 497.3 2.35 -5 54 62"; path="509.5 472 1.74 -4 -138 61"
    village40="521 486 36"; village90="521 486 36"; village150="521 486 36"
    south40="521 458 36"; south90="521 458 36"; south150="521 458 36"
    streetSun="516.6 490.3 1.51 -6 44.34 53"; wreckSun="516.6 462.3 1.51 -6 44.34 53"
    driveSun="497.7 472.6 1.51 -6 -45.66 53"; farmSun="196.6 406.3 1.51 -6 44.34 53"
}
& "$PSScriptRoot\field_pair.ps1" -Study Saloon -Engine $Engine -Mode $Mode -Poses $poses
