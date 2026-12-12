# Missiles in flight, lost missiles and launch warning (#388): staged fights on map 01 and the views that show what the
# sim's missile events look like in the game. Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_missile_shots.ps1 -Out D:\Contention\work\388\after -Scene a            # missiles in flight and lost
#   & tools/unreal/run_missile_shots.ps1 -Out D:\Contention\work\388\after -Scene b            # the launch warning
#   & tools/unreal/run_missile_shots.ps1 -Out D:\Contention\work\388\probe -Scene b -Probe     # no shots: only the log, to read the times
# Off screen, low priority, 60 fps cap (ContentionCapture.ps1), on the battle map (the change is about the battle), with a
# fixed 1/60 s step so the staged fight plays the same way each run.
#
# Nothing here decides an outcome: which missile strikes, is lost or misses is the sim's roll, read from the log lines this
# run prints ("Missile launched", "Missile ends", "Missile warning"). A change to the sim or the data moves them: run
# -Probe, read the game times, and put them in the view lists below.
# Both scenes use the main road (x 512), the one gap in the hedge lines of y 300, so the two groups have a clear line.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("a", "b")][string]$Scene = "a",
    [switch]$Probe,
    [string[]]$Extra = @(),
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$ownY = 120
$enemyY = 440
$road = 512
$at = @()
$shotNames = @()
$views = @()
if ($Scene -eq "a") {
    # Five LT-2 teams (fire-and-forget: a missile outlives its team) against two tanks. The tanks die first (the demo's own
    # forces and the tanks' guns), so the missiles are lost to a dead target and veer off (vehicles.md 10.5 step 3).
    for ($i = 0; $i -lt 5; $i++) { $at += "$(50 + $i * 0.1)=Contention.Order spawn adc_at_team 0 $($road - 12 + $i * 6) $ownY" }
    for ($i = 0; $i -lt 2; $i++) { $at += "$(50.6 + $i * 0.1)=Contention.Order spawn edp_mbt 1 $($road - 6 + $i * 12) $enemyY" }
    $views = @(
        @{ Name = "launch"; Cmds = @("50.2=Contention.CameraLook $road $ownY -90", "50.3=Contention.CameraHeight 45"); Shot = 50.9 },
        @{ Name = "flight"; Cmds = @("51.2=Contention.CameraLook $road 280 -90", "51.3=Contention.CameraHeight 150"); Shot = 52.0 },
        @{ Name = "lost"; Cmds = @("52.4=Contention.CameraLook $road $enemyY -90", "52.5=Contention.CameraHeight 60"); Shot = 53.3 }
    )
} else {
    # Three LT-3 teams (command-guided, so the crew is warned, vehicles.md 10.6) against the demo's ADC tank (squad 6, at
    # x 502, y 30), 410 m south of them.
    for ($i = 0; $i -lt 3; $i++) { $at += "$(50 + $i * 0.1)=Contention.Order spawn edp_at_team 1 $($road - 6 + $i * 6) $enemyY" }
    $views = @(
        @{ Name = "warning"; Cmds = @("50.1=Contention.CameraLook 502 30 -90", "50.2=Contention.CameraHeight 70", "50.3=Contention.Select 6"); Shot = 51.0 },
        @{ Name = "veer"; Cmds = @(); Shot = 52.4 }
    )
}
if (-not $Probe) {
    foreach ($v in $views) {
        $at += $v.Cmds
        $at += "$($v.Shot)=Shot showui"
        $shotNames += $v.Name
    }
}
$run = Invoke-ContentionCapture -Out $Out -Name "missile_$Scene" -Schedule $at -ShotNames $shotNames -Seconds 90 `
    -GameArgs (@("-UseFixedTimeStep", "-FPS=60") + $Extra) `
    -LogPattern "Missile |Combat effects|Vehicle damage|LogMaterial|Error:" -Engine $Engine
Write-Output "stills: $($run.Stills.Count)"
