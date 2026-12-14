# Squad drills made readable (#840, docs/design/drills.md 10): the HUD's member rings, contact marks, wounded crosses and
# pips, drag lines and the SCREEN option, over a staged fight on the battle map, through the #461 launcher (off screen,
# below normal priority, 60 fps cap). The battle map, not the look-dev pad: the drills need cover cells to dive into and
# drag the wounded to, and the pad has none.
# Staging (scenario hold_wall, greybox_01): ADC holds open ground south of the east-field wall (y 440): rifle squads 0
# and 1, MG team 2; EDP's attack starts far north (y ~964) and is not in the frame. An EDP MG team is spawned at
# (590, 860), 435 m north of squad 0 (past the 400 m an infantryman spots at, so nobody fires before the move); own rifle
# squad 0 is selected, gets its SCREEN option on (Contention.Screen on) and is ordered north to (590, 560), along the
# east fence of the village plots (their sheds, woodpile and hedges are the cover), into the MG's arc: it reacts to
# contact, takes casualties, some wounded, and drags them once its fire has been quiet for 5 s.
# Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_drill_shots.ps1 -Out D:\Contention\work\840\a [-Set probe|shots]
# -Set probe: no stills; the run's log (<Out>\probe.log) has a "Drill:" line per ContactReact, wound and drag, and the
#   "Toast:" lines, to time the shots from.
# -Set shots: the named views below at 40 m and 90 m (Contention.CameraGame, the zoom bands' own pitch).
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("probe", "shots")][string]$Set = "shots",
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

$stage = @(
    "4=Contention.Order spawn edp_mg_team 1 590 860",
    "5=Contention.Select 0",
    "5.3=Contention.Screen on",
    "5.6=Contention.Move 590 560",
    "6=Contention.CameraLook 585 525 -90",
    "6.3=Contention.CursorAt 1700 150"
)
$gameArgs = @("-ContentionMap=greybox_01", "-ContentionScenario=hold_wall")
$pattern = "Drill|Toast|Orders|Error:|fps|hash"

if ($Set -eq "probe") {
    $null = Invoke-ContentionCapture -Out $Out -Name "probe" -Schedule $stage -Seconds 120 -GameArgs $gameArgs `
        -LogPattern $pattern -Engine $Engine
}
if ($Set -eq "shots") {
    # Each view: "<game seconds>|<camera height m>|<name>". Times from a probe run of the same staging (the sim is
    # deterministic; the run's log says when each drill happened).
    # From probe run D:\Contention\work\840\probe2 (tick / 20 = game s): squad 0's contact at tick 1135 (57 s; the MG
    # is ~265 m off, so its mark is the edge chevron), soldier 4 wounded at 1226 (61 s), soldier 7 drags it from 1620 (81 s)
    # until 1895 (95 s). Each view's camera move is 1.2 s before its still, after the previous still.
    $views = @(
        "57.8|40|contact_40",
        "59.2|90|contact_90",
        "63.5|40|wounded_40",
        "84|40|drag_40",
        "86|90|drag_90"
    )
    $schedule = $stage
    $names = @()
    foreach ($v in $views) {
        $t, $h, $n = $v -split '\|'
        $schedule += @(("{0}=Contention.CameraGame {1}" -f ([double]$t - 1.2), $h), "$t=Shot showui")
        $names += $n
    }
    $null = Invoke-ContentionCapture -Out $Out -Name "drills" -Schedule $schedule -ShotNames $names -Seconds 120 `
        -GameArgs $gameArgs -LogPattern $pattern -Engine $Engine
}
