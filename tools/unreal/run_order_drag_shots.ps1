# The right-drag order preview (#911): ghost men by cover rank, the facing arrow, the squad line, then the men arriving where
# the ghosts were. Through the #461 launcher on the battle map (the preview needs the map's cover cells), staged as the drill
# shots are (greybox_01, scenario hold_wall: ADC rifle squads 0 and 1 and an MG team hold the open ground south of the
# east-field wall).
# Usage (PowerShell tool, from the repo root; the editor lock first, see CLAUDE.md "Machines"):
#   & tools/unreal/run_order_drag_shots.ps1 -Out D:\Contention\work\911\a [-Set probe|single|line]
# probe: no stills; the log says where squads 0 and 1 are and what each order did.
# single: squad 0 alone, right button held then dragged: ghosts + facing arrow; then released and the men arriving.
# line: squads 0 and 1 dragged along a line; ghosts + line + arrows; then arrived.
# -From / -To: the press and drag pixels (1920 x 1080 viewport).
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("probe", "single", "line")][string]$Set = "single",
    [string]$Engine = "D:\UE\5.8",
    [string]$From = "900 560",
    [string]$To = "1060 470",
    [double]$LookX = 590,
    [double]$LookY = 450,
    [double]$Height = 40,
    [int]$Seconds = 60
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

$select = if ($Set -eq "line") { "Contention.Select 0 1" } else { "Contention.Select 0" }
$stage = @(
    "4=$select",
    ("5=Contention.CameraLook {0} {1} -90" -f $LookX, $LookY),
    ("5.4=Contention.CameraGame {0}" -f $Height),
    "6=Contention.CursorAt 1700 150"
)
$gameArgs = @("-ContentionMap=greybox_01", "-ContentionScenario=hold_wall")
$pattern = "Orders|Error:|fps|hash"
if ($Set -eq "probe") {
    $schedule = $stage + @("8=Contention.RightHold $From $To", "9=Contention.RightRelease")
    $null = Invoke-ContentionCapture -Out $Out -Name "probe" -Schedule $schedule -Seconds $Seconds -GameArgs $gameArgs `
        -LogPattern $pattern -Engine $Engine
    return
}
# held (preview) -> released -> arrived. The men walk about 1.6 m/s: the arrival still is 32 s after the order.
$schedule = $stage + @("8=Contention.RightHold $From $To", "9=Shot showui", "10=Contention.RightRelease",
    "11=Contention.CursorAt 1700 150", "42=Shot showui")
$null = Invoke-ContentionCapture -Out $Out -Name $Set -Schedule $schedule -ShotNames @("${Set}_held", "${Set}_arrived") `
    -Seconds $Seconds -GameArgs $gameArgs -LogPattern $pattern -Engine $Engine
