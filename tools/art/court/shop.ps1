# Private comparison of the village shop in Brodek.
param([ValidateSet("Control","Import","Shop","Glass")][string]$Mode="Shop",[string]$Engine="D:\UE\5.8")
$poses=[ordered]@{
    corner="514.6 511.7 1.62 6.8 32.8 62"; facade="512 501 1.68 8.4 0 61"
    entrance="520.4 499.9 1.6 4.7 -10 58"; aisle="522.7 504.7 1.71 0.8 6 53"
    upper="519.7 497 5.16 2.6 -13 54"; south="528 483 1.62 9 -76.4 68"
    loading="543.7 492.1 1.57 7.6 -133 72"; store="555 511 1.62 5.8 158 63"
    roof="518 510 13 -22 33 53"; approach="515 486 1.62 5 -41 61"
    street="517.9 480.85 1.67 1 -58 56"; driveway="497.7 472.6 1.51 -6 -45.66 53"
    rear="539 522 3.18 1.4 104 64"; display="521.85 497.1 1.58 1 -7 58"
    shop40="531 501 36"; shop90="531 501 36"; shop150="531 501 36"
    road40="521 486 36"; road90="521 486 36"; road150="521 486 36"
    cornerSun="514.6 511.7 1.62 6.8 32.8 62"; facadeSun="512 501 1.68 8.4 0 61"
    aisleSun="522.7 504.7 1.71 0.8 6 53"; loadingSun="543.7 492.1 1.57 7.6 -133 72"
}
if ($Mode -eq "Glass") {
    $poses=[ordered]@{pane="522.5 504.85 1.64 -3 0 70"; pavement="523.1 504.85 1.34 -21 0 55"
                     facade=$poses.facade; shop40=$poses.shop40}
}
& "$PSScriptRoot\field_pair.ps1" -Study Shop -Engine $Engine -Mode $Mode -Poses $poses
