# Combat effects readability proof (#341). Stages a small fight in the open field south of the village (map 01) and
# shoots it at RTS distance:
#   2.4 s  an ADC guided mortar section spawns at (420, 150) (squad 14, after the demo's 0-13)
#   30 s   two ADC rifle squads and an MG team (15-17) at y 342-350 and two EDP rifle squads and an MG team at y 415-420,
#          70 m apart: they fire at once; the EDP squads are AI-owned and move off, so the firefight lasts about 30-34 s
#   37 s   the mortar fires a mission on the EDP position (440, 418): rounds land at about 45 s and 60 s
#   44 s   ADC squad 15 throws a smoke grenade 20 m ahead
# Each entry of the shot list "<time>|<framing>|<label>|<frames>[|burst][|<look x y yaw>]" takes, starting at <time> (game seconds):
#   proof_<nn>_<label>_off.png (effects hidden, `Contention.Vfx 0`), proof_<nn>_<label>_on.png (shown), both 0.25 s apart in the same framing
#   (framing is not repeatable between runs), then <frames> consecutive frames with effects shown into <label>/.
# Framings: ref100 (100 m up, 45 degrees), rts150 (150 m, 48 degrees). The camera looks at -Look (sim x y yaw).
# Usage (from the repo root, PowerShell):  & tools/unreal/run_vfx_proof.ps1 -Out D:\Contention\work\341\proof [-Shots ...]
# The run uses a fixed 1/60 s time step, so a burst's frames are 1/60 s of game time apart however slowly each PNG is
# written (unfixed, a frame being saved took about 0.2 s of game time). Measure the frame rate in a normal run instead
# (-Measure: real time step; give it -Shots with 0 frames): the fps of a fixed-step run includes the PNG writing.
# proof.log keeps the run's log: "Combat effects:" has the effect counts. The run is off screen and at low priority
# (ContentionCapture.ps1); only -Measure runs without the 60 fps cap.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [string[]]$Shots = @("30.4|ref100|fire_ref100|10", "32.3|rts150|fire_rts150|10", "44.8|ref100|blastburst_ref100|40|burst|440 400 -90",
        "46.0|ref100|blast_ref100|0||440 400 -90", "50.0|ref100|smoke_ref100|10", "53.0|rts150|smoke_rts150|0",
        "59.8|rts150|blastburst_rts150|40|burst|440 395 -90", "61.0|rts150|blast_rts150|0||440 395 -90"),
    [string]$Look = "435 368 -90",
    [string[]]$Extra = @(),
    [switch]$Measure,
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"
$repo = (Resolve-Path "$PSScriptRoot\..\..").Path
$at = @("2.4=Contention.Order spawn adc_guided_mortar 0 420 150",
    "30=Contention.Order spawn adc_rifle_squad 0 430 345", "30.1=Contention.Order spawn adc_mg_team 0 465 342",
    "30.2=Contention.Order spawn adc_rifle_squad 0 400 350",
    "30.3=Contention.Order spawn edp_rifle_squad 1 430 415", "30.4=Contention.Order spawn edp_mg_team 1 462 420",
    "30.5=Contention.Order spawn edp_rifle_squad 1 400 415",
    "37=Contention.Order mission 14 440 418", "44=Contention.Order smoke 15 0 20")
$labels = @()
$last = 0
foreach ($s in $Shots) {
    $t, $framing, $label, $frames, $mode, $where = $s -split "\|"
    if (-not $where) { $where = $Look }
    $t = [double]$t
    $labels += $label
    # The framing is set a moment before; the pair and the burst follow 0.25 s apart. "burst" mode: only the burst, at
    # <time> (for an event at a known moment, e.g. a shell landing; give its stills their own entry).
    $at += @("$($t - 0.6)=Contention.CameraPreset $framing", "$($t - 0.5)=Contention.CameraLook $where")
    if ($mode -eq "burst") {
        $at += "$t=Contention.CaptureBurst $frames $label"
    } else {
        $at += @("$t=Contention.Vfx 0", "$($t + 0.25)=Shot", "$($t + 0.5)=Contention.Vfx 1", "$($t + 0.75)=Shot")
        if ([int]$frames -gt 0) { $at += "$($t + 1)=Contention.CaptureBurst $frames $label" }
    }
    $last = [math]::Max($last, $t)
}
$seconds = [int]($last + 4)
# Stills come in pairs, in shot-list order (sorted by time): off then on.
$ordered = @($Shots | Sort-Object { [double](($_ -split "\|")[0]) })
$pairs = @($ordered | Where-Object { ($_ -split "\|")[4] -ne "burst" } | ForEach-Object { ($_ -split "\|")[2] })
$names = @($pairs | ForEach-Object { "$($_)_off"; "$($_)_on" })
$gameArgs = @("-ContentionAdvanceTo=512,520") + $Extra
if (-not $Measure) { $gameArgs += @("-UseFixedTimeStep", "-FPS=60") }
# The frame budget is this proof's own: bursts are the point of it (a 0.05 s flash is in one frame of forty). The
# default list is 12 stills and 110 burst frames. -Measure runs uncapped, to report the real frame rate.
$run = Invoke-ContentionCapture -Out $Out -Name "proof" -Schedule $at -ShotNames $names -Seconds $seconds -GameArgs $gameArgs `
    -MaxFrames 160 -MaxFps $(if ($Measure) { 0 } else { 60 }) `
    -LogPattern "Battle view done|Combat effects|hash|LogMaterial|Error:" -Engine $Engine
$capture = Join-Path $repo "Saved\Capture"
foreach ($label in $labels) {
    $dir = Join-Path $capture $label
    if (Test-Path $dir) {
        $dest = Join-Path $Out $label
        New-Item -ItemType Directory -Force $dest | Out-Null
        Get-ChildItem $dir -Filter *.png | Where-Object { $_.LastWriteTime -gt $run.Start } |
            ForEach-Object { Copy-Item $_.FullName (Join-Path $dest $_.Name) }
    }
}
Write-Output "stills: $($run.Stills.Count) (pairs: $($pairs -join ', ')), bursts in $($labels -join ', ') -> $Out"
