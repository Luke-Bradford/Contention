# Codex's wreck kit in the game (#907 step 2): the burnt models, the brew-up's thrown turret, and the fires on each model's
# own Fire / Smoke / Hatch sockets. Through the #461 launcher (off screen, low priority). Usage (PowerShell tool, repo root):
#   & tools/unreal/run_wreck_kit_shots.ps1 -Out D:\Contention\work\907\step2 -Set lineup|battle|scorch|frametime
#
# -Set lineup (look-dev level): Contention.LookDev 0 0 stands every model vehicle in rows and, behind them, every one again as
#   a wreck: by the lineup's order the odd ones brewed up (turret_off body, the thrown turret lying where it landed), the
#   even ones knocked out (burnt body, turret seated at the bearing it was slewed to: 30, 60, 90, 120 deg right of the hull),
#   every fourth (the IFVs) knocked out after immobilisation (#907 step 3: Wreck13's disabled pair). With the eight slice
#   vehicles that row is at y 38, x 0..84: adc ltv, apc, ifv, mbt, then the same for edp. Contention.FxWreck on four of them
#   starts their fire and smoke at the model's sockets (brew-ups on the MBTs, knocked out and catching on the IFVs). Views,
#   game camera (Contention.CameraGame):
#     kit_150   the whole wreck row from 150 m, 25 s into the fires
#     kit_40a   ADC's four from 40 m          kit_40e   EDP's four from 40 m
#     old_40a   ADC's four again from 40 m with Contention.WreckKit 1 (the lineup rebuilt): the step-2 kit, for comparison
# -Set battle (the battle map, fixed 1/60 s step): run_vehicle_damage_shots.ps1's act one, -Tanks ADC MBTs against as many
#   EDP MBTs south of the hedge (ADC at y 140, EDP at -EnemyY, default 190; 28 m apart from x 378). Which tank brews up or is knocked out is
#   the sim's roll: the log's "Vehicle damage: soldier N (player P) at (x, y) <fate> (tick T)" lines (T / 20 is the game
#   second). Nothing here picks a fate: read a run's log, then pass the brewed-up and a knocked-out tank's place and time
#   (-BrewX -BrewY -BrewAt, -KoX -KoY -KoAt) and run again; the fight plays the same way. On main at c99a010 the default
#   staging (-Tanks 4 -EnemyY 190) rolled 4 knocked out and no brew-up, and -Tanks 6 one knocked out; with the EDP line south
#   of ADC (-Tanks 4 -EnemyY 90: the spawned hulls face north, so ADC shows them its rear) it rolled 3 brewed up and 3
#   knocked out, the first an EDP tank at (378, 90), tick 1069. The #907 step 2 shots used
#   -Tanks 4 -EnemyY 90 -BrewX 378 -BrewY 90 -BrewAt 53.45 -KoX 423 -KoY 91 -KoAt 61.95. Views (game camera):
#     throw_up    BrewAt + 0.6 s  the brewed-up tank from 40 m, the cook-off throwing its turret
#     throw_down  BrewAt + 1.6 s  the same, the turret coming down
#     brew_40     BrewAt + 15 s   the same, turret on the ground, fire on the turret ring and the oil column
#     ko_40       KoAt + 15 s     the knocked-out tank from 40 m (grey smoke from its engine deck, or alight if it caught)
#     both_150    after both      both lines from 150 m
#   -Exec "<console command>" (battle and scorch): run at 1 s, before the fight; #1046's before shots used "Contention.FxDust 0".
# -Set scorch (#1041, the battle map as -Set battle, same staging and cameras; pass the #907 step 2 staging above, the defaults
#   roll no brew-up): the ground scorch under each kit wreck, before and after on one frame state (Contention.WreckScorch 0
#   hides every scorch at once; the fight is not touched). Views:
#     brew_40_on, brew_40_off     BrewAt + 15 s, the brewed-up tank from 40 m (with #907's staging an EDP tank died 2 m from it)
#     both_150_on, both_150_off   after both, both lines from 150 m
# -Set trail (#1062, the battle map as -Set battle, same staging; pass -Tanks 4 -EnemyY 90): the missile streak. In that
#   staging an ATGM (soldier 41) is launched at 50.57 s and strikes the EDP tank at (378, 90) at 52.07 s ("Missile launched"
#   and "Missile ends" log lines); its smoke trail hangs over the field after. Views, game camera, on (378, 90):
#     trail_150_laid   52.5 s  from 150 m, the trail just laid       trail_40_laid   54.1 s  from 40 m (#1046's throw_up frame)
#     trail_150_aged   55.8 s  from 150 m, the trail 5 s on          trail_40_aged   57.5 s  from 40 m, 7 s on
#   Before shots: -Exec "Contention.FxTrail 0" (the #819 streak of round puffs); #1104's: -Exec "Contention.FxWake 0" (the #1062
#   trail of stretched round puffs, laid a frame late). -Fps sets the fixed step (default 60; #1104's low-rate check used 30).
# -Set trailflight (#1104, the battle map as -Set trail, same staging and -Fps): one still of the missile in flight, the camera
#   on -FlightX -FlightY (sim metres) at -FlightHeight (40 or 150) for game second -FlightAt: the gap between the motor and the
#   start of its trail. The "Missile launched" line gives the flight's ends and times ("from (x, y) at (tx, ty)").
# -Set trailcost (#1104, the battle map as -Set trail, real frame rate, uncapped): while the ATGM's trail hangs over the fight,
#   Contention.FrameWindow 1.5 s windows alternate the wake strip on and off (Contention.FxWake 1 / 0), -Repeats runs; prints the
#   median of each side's window means and p95s, and the log's peak wake segment count.
# -Set frametime (look-dev level, uncapped): the lineup's wrecks from 60 m with the step-2 kit (Contention.WreckKit 1), then
#   with Wreck13 (2, #907 step 3), then Wreck13 with five fires from 40 m and from 150 m (Contention.FrameWindow 10 s each; the
#   means and p95s are printed), -Repeats runs.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("lineup", "battle", "scorch", "trail", "trailflight", "trailcost", "frametime")][string]$Set = "lineup",
    [ValidateRange(1, 10)][int]$Repeats = 3,
    [ValidateRange(1, 8)][int]$Tanks = 6,
    [ValidateRange(10, 120)][int]$Fps = 60,       # trail, trailflight: the fixed step's rate
    [ValidateRange(0, 1000)][double]$FlightX = 440, [ValidateRange(0, 1000)][double]$FlightY = 60,
    [ValidateRange(51, 200)][double]$FlightAt = 51.2, [ValidateSet(40, 150)][int]$FlightHeight = 40,
    [ValidateRange(0, 1000)][int]$EnemyY = 190,   # battle: the EDP line's y (ADC is at 140; a spawned hull faces north)
    [ValidateRange(0, 1000)][double]$BrewX = 378, [ValidateRange(0, 1000)][double]$BrewY = 140, [ValidateRange(51, 200)][double]$BrewAt = 60,
    [ValidateRange(0, 1000)][double]$KoX = 378, [ValidateRange(0, 1000)][double]$KoY = 190, [ValidateRange(51, 200)][double]$KoAt = 51,
    # battle and scorch: console commands run at 1 s, e.g. "Contention.FxDust 0" for #1046's before shots. The launcher's
    # -ContentionAt list splits on ';' and its entries on '=', so a command is letters, digits, '_', '.', '-' and spaces only.
    [ValidatePattern('^[A-Za-z][A-Za-z0-9_. \-]*\z')][string[]]$Exec = @(),
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

$row = 38   # the lineup's wreck row (sim y): Contention.LookDev 0 0 with two factions' vehicle rows in front of it
$fires = @("Contention.FxWreck brew 36 $row", "Contention.FxWreck brew 84 $row", "Contention.FxWreck ko 24 $row 8",
    "Contention.FxWreck ko 72 $row 14")

if ($Set -eq "lineup") {
    $at = @("9=showhud", "10=Contention.LookDev 0 0")
    $t = 12.0
    foreach ($f in $fires) { $at += "$t=$f"; $t += 0.1 }
    $at += @(
        "14=Contention.CameraLook 42 $row -90", "14.5=Contention.CameraGame 150", "38=Shot",
        "39=Contention.CameraLook 18 $row -90", "39.5=Contention.CameraGame 40", "42=Shot",
        "43=Contention.CameraLook 66 $row -90", "43.5=Contention.CameraGame 40", "46=Shot",
        "47=Contention.WreckKit 1", "47.5=Contention.LookDev 0 0",
        "48=Contention.CameraLook 18 $row -90", "48.5=Contention.CameraGame 40", "52=Shot", "52.5=Contention.WreckKit 2")
    $views = @("kit_150", "kit_40a", "kit_40e", "old_40a")
    $run = Invoke-ContentionCapture -Out $Out -Name "wk" -Schedule $at -ShotNames $views -Seconds 54 -LookDev `
        -LogPattern "Battle view|FxWreck|LogMaterial|Error:" -Engine $Engine
    Write-Output "stills: $($run.Stills.Count) ($($views -join ', '))"
}
elseif ($Set -eq "battle" -or $Set -eq "scorch" -or $Set -eq "trail" -or $Set -eq "trailflight" -or $Set -eq "trailcost") {
    $spacing = 28; $west = 378; $ownY = 140; $enemyY = $EnemyY
    $at = @($Exec | ForEach-Object { "1=$_" })
    for ($i = 0; $i -lt $Tanks; $i++) {
        $x = $west + $i * $spacing
        $at += "$(50 + $i * 0.1)=Contention.Order spawn adc_mbt 0 $x $ownY"
        $at += "$(50.5 + $i * 0.1)=Contention.Order spawn edp_mbt 1 $x $enemyY"
    }
    $mid = ($ownY + $enemyY) / 2
    $centre = $west + ($Tanks - 1) * $spacing / 2
    $f = { param($t) $t.ToString("0.0#", [cultureinfo]::InvariantCulture) }
    # The brew-up's views, then the knock-out's 15 s after it, then the wide view: each step a second after the last at least.
    $koShot = [math]::Max($KoAt + 15, $BrewAt + 17)
    $wide = $koShot + 2
    if ($Set -eq "trail") {
        $at += @(
            "46=showhud",
            "51=Contention.CameraLook 378 90 -90", "51.3=Contention.CameraGame 150", "52.5=Shot",
            "52.6=Contention.CameraLook 378 90 -90", "52.9=Contention.CameraGame 40", "54.1=Shot",
            "54.3=Contention.CameraLook 378 90 -90", "54.6=Contention.CameraGame 150", "55.8=Shot",
            "56=Contention.CameraLook 378 90 -90", "56.3=Contention.CameraGame 40", "57.5=Shot")
        $views = @("trail_150_laid", "trail_40_laid", "trail_150_aged", "trail_40_aged")
        $run = Invoke-ContentionCapture -Out $Out -Name "wkt" -Schedule $at -ShotNames $views -Seconds 59 `
            -GameArgs @("-UseFixedTimeStep", "-FPS=$Fps") `
            -LogPattern "Battle view done|Vehicle damage|Missile|Combat effects|LogMaterial|Error:" -Engine $Engine
        Write-Output "stills: $($run.Stills.Count) ($($views -join ', '))"
        return
    }
    if ($Set -eq "trailflight") {
        foreach ($k in @("FlightX", "FlightY", "FlightAt")) {
            if (-not $PSBoundParameters.ContainsKey($k)) { throw "-Set trailflight needs -$k (from the run's ""Missile launched"" line)" }
        }
        $at += @("46=showhud", "$(& $f ($FlightAt - 2))=Contention.CameraLook $FlightX $FlightY -90",
            "$(& $f ($FlightAt - 1.7))=Contention.CameraGame $FlightHeight", "$(& $f $FlightAt)=Shot")
        $view = "flight_$FlightHeight"
        $run = Invoke-ContentionCapture -Out $Out -Name "wkf$FlightHeight" -Schedule $at -ShotNames @($view) -Seconds ([int][math]::Ceiling($FlightAt) + 2) `
            -GameArgs @("-UseFixedTimeStep", "-FPS=$Fps") -LogPattern "Missile|LogMaterial|Error:" -Engine $Engine
        Write-Output "stills: $($run.Stills.Count) ($view)"
        return
    }
    if ($Set -eq "trailcost") {
        # The trail is laid 50.6-52.1 s and hangs about 10 s: six windows from 52.3 s, on / off in turn, the camera on it from 150 m.
        $at += @("46=showhud", "51=Contention.CameraLook 378 90 -90", "51.3=Contention.CameraGame 150")
        $t = 52.3
        foreach ($i in 0..5) {
            $on = 1 - ($i % 2)
            $at += "$(& $f $t)=Contention.FxWake $on"
            $at += "$(& $f ($t + 0.1))=Contention.FrameWindow 1.5 wake$on"
            $t += 1.7
        }
        $sides = @{ "wake1" = @(); "wake0" = @() }
        $peaks = @()
        foreach ($r in 1..$Repeats) {
            $run = Invoke-ContentionCapture -Out (Join-Path $Out "run$r") -Name "wkc" -Schedule $at -Seconds 64 -MaxFps 0 `
                -LogPattern "Frame window|Missile|Combat effects|Error:" -Engine $Engine
            # The frame's mean and p95, then the GPU's mean (n/a without GPU timing).
            $pattern = "Frame window (wake[01]): [0-9]+ frames, mean ([0-9.]+) ms \([^)]*\), p95 ([0-9.]+) ms, " +
                "worst [0-9.]+ ms; (GPU mean ([0-9.]+) ms|GPU n/a)"
            foreach ($line in (Get-Content $run.Log | Select-String $pattern)) {
                $m = $line.Matches[0]
                $gpu = if ($m.Groups[5].Success) { [double]$m.Groups[5].Value } else { [double]::NaN }
                $sides[$m.Groups[1].Value] += @([pscustomobject]@{
                        Mean = [double]$m.Groups[2].Value; P95 = [double]$m.Groups[3].Value; Gpu = $gpu })
            }
            $peak = Get-Content $run.Log | Select-String "up to ([0-9]+) trail segments on the wake strip" | Select-Object -Last 1
            if ($peak) { $peaks += [int]$peak.Matches[0].Groups[1].Value }
        }
        foreach ($k in @("wake1", "wake0")) {
            $means = @($sides[$k] | ForEach-Object { $_.Mean } | Sort-Object)
            $p95s = @($sides[$k] | ForEach-Object { $_.P95 } | Sort-Object)
            $gpus = @($sides[$k] | ForEach-Object { $_.Gpu } | Where-Object { -not [double]::IsNaN($_) } | Sort-Object)
            if ($means.Count -eq 0) { throw "no frame window '$k' in the logs" }
            $gpuText = if ($gpus.Count -gt 0) { "{0:N2} ms" -f $gpus[[math]::Floor($gpus.Count / 2)] } else { "n/a" }
            Write-Output ("{0}: median mean {1:N2} ms, median p95 {2:N2} ms, median GPU mean {3} over {4} windows ({5})" -f $k,
                $means[[math]::Floor($means.Count / 2)], $p95s[[math]::Floor($p95s.Count / 2)], $gpuText, $means.Count,
                (($means | ForEach-Object { $_.ToString("0.00", [cultureinfo]::InvariantCulture) }) -join " "))
        }
        Write-Output "peak wake segments per run: $($peaks -join ', ')"
        return
    }
    if ($Set -eq "scorch") {
        # Each pair: scorch shown, then hidden half a second later (the next frame drawn without it), then shown again.
        $b = $BrewAt + 15; $w = [math]::Max($KoAt + 15, $b + 3)
        $at += @(
            "46=showhud",
            "$(& $f ($b - 1.5))=Contention.CameraLook $BrewX $BrewY -90", "$(& $f ($b - 1.2))=Contention.CameraGame 40",
            "$(& $f $b)=Shot", "$(& $f ($b + 0.2))=Contention.WreckScorch 0", "$(& $f ($b + 0.7))=Shot",
            "$(& $f ($b + 0.9))=Contention.WreckScorch 1",
            "$(& $f ($w - 1.5))=Contention.CameraLook $centre $mid -90", "$(& $f ($w - 1.2))=Contention.CameraGame 150",
            "$(& $f $w)=Shot", "$(& $f ($w + 0.2))=Contention.WreckScorch 0", "$(& $f ($w + 0.7))=Shot")
        $views = @("brew_40_on", "brew_40_off", "both_150_on", "both_150_off")
        $run = Invoke-ContentionCapture -Out $Out -Name "wks" -Schedule $at -ShotNames $views -Seconds ([int]$w + 3) `
            -GameArgs @("-UseFixedTimeStep", "-FPS=60") `
            -LogPattern "Battle view done|Vehicle damage|wreck kit|wreck scorch|M_FxWreckScorch|LogMaterial|Error:" -Engine $Engine
        Write-Output "stills: $($run.Stills.Count) ($($views -join ', '))"
        return
    }
    $at += @(
        "46=showhud",
        "$(& $f ($BrewAt - 1.5))=Contention.CameraLook $BrewX $BrewY -90", "$(& $f ($BrewAt - 1.2))=Contention.CameraGame 40",
        "$(& $f ($BrewAt + 0.6))=Shot", "$(& $f ($BrewAt + 1.6))=Shot", "$(& $f ($BrewAt + 15))=Shot",
        "$(& $f ($koShot - 1.5))=Contention.CameraLook $KoX $KoY -90", "$(& $f ($koShot - 1.2))=Contention.CameraGame 40",
        "$(& $f $koShot)=Shot",
        "$(& $f ($wide - 1.5))=Contention.CameraLook $centre $mid -90", "$(& $f ($wide - 1.2))=Contention.CameraGame 150",
        "$(& $f $wide)=Shot")
    $views = @("throw_up", "throw_down", "brew_40", "ko_40", "both_150")
    $run = Invoke-ContentionCapture -Out $Out -Name "wkb" -Schedule $at -ShotNames $views -Seconds ([int]$wide + 2) `
        -GameArgs @("-UseFixedTimeStep", "-FPS=60") `
        -LogPattern "Battle view done|Vehicle damage|wreck kit|LogMaterial|Error:" -Engine $Engine
    Write-Output "stills: $($run.Stills.Count) ($($views -join ', '))"
}
else {
    $results = @{}
    foreach ($i in 1..$Repeats) {
        $at = @("9=showhud", "10=Contention.WreckKit 1", "10.2=Contention.LookDev 0 0", "11=Contention.CameraLook 42 $row -90",
            "11.5=Contention.CameraGame 60", "16=Contention.FrameWindow 10 step2", "28=Contention.WreckKit 2",
            "28.2=Contention.LookDev 0 0", "34=Contention.FrameWindow 10 w13")
        $t = 46.0
        foreach ($f in $fires + @("Contention.FxWreck brew 60 $row")) { $at += "$t=$f"; $t += 0.1 }
        $at += @("50=Contention.CameraLook 54 $row -90", "50.3=Contention.CameraGame 40", "52=Contention.FrameWindow 10 w13_5fires_40",
            "64=Contention.CameraLook 42 $row -90", "64.3=Contention.CameraGame 150", "66=Contention.FrameWindow 10 w13_5fires_150")
        $run = Invoke-ContentionCapture -Out (Join-Path $Out "run$i") -Name "wkf" -Schedule $at -Seconds 78 -LookDev -MaxFps 0 `
            -LogPattern "Frame window|FxWreck|Error:" -Engine $Engine
        foreach ($line in (Get-Content $run.Log | Select-String "Frame window (\S+): .* mean ([0-9.]+) ms .* p95 ([0-9.]+) ms")) {
            $m = $line.Matches[0]
            $results[$m.Groups[1].Value] += @([pscustomobject]@{ Mean = [double]$m.Groups[2].Value; P95 = [double]$m.Groups[3].Value })
        }
    }
    foreach ($k in @("step2", "w13", "w13_5fires_40", "w13_5fires_150")) {
        $means = @($results[$k] | ForEach-Object { $_.Mean } | Sort-Object)
        $p95s = @($results[$k] | ForEach-Object { $_.P95 } | Sort-Object)
        if ($means.Count -eq 0) { throw "no frame window '$k' in the logs" }
        Write-Output ("{0}: median mean {1:N2} ms, median p95 {2:N2} ms over {3} runs" -f $k, $means[[math]::Floor($means.Count / 2)],
            $p95s[[math]::Floor($p95s.Count / 2)], $means.Count)
    }
}
