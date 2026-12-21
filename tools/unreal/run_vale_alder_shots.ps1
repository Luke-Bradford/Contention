# Brodek Vale with Codex's Alder916Kit (#1251, tools/art/court/ALDER.md): the oaks, shrubs, grass and hedges with leaves lit through,
# beside the Bough and Wattle meshes they stand in for (as on main), and the frame cost. Off screen, BelowNormal (ContentionCapture.ps1,
# #461); the change is about the battle map, so these runs load brodek_vale with scenario valley. Take the editor lock first
# (Saved/Court/Editor.lock). Import the kit first (tools/unreal/import_vale_alder.py).
# Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_vale_alder_shots.ps1 -Out D:\Contention\work\1251\probe -Set probe
#   & tools/unreal/run_vale_alder_shots.ps1 -Out D:\Contention\work\1251\shots -Set shots
#   & tools/unreal/run_vale_alder_shots.ps1 -Out D:\Contention\work\1251\frametime -Set frametime [-Rounds 3]
# -Set probe: one run that logs the sun's rotation and the swap's counts, with a still of the west lane each way.
# -Set shots: the same frames twice on fixed 1/60 s steps, "alder" (the default) and "before" (-ContentionOldAlder); both runs' sim
#   hash lines must be equal (presentation only). Views (sim metres) at Codex's pitches (150 m at -52.78 deg, 40 m at -42.18 deg):
#   lane_150, lane_40          the west lane turnout (381, 786), Codex's comparison spot, with the sun behind the camera (yaw -LightYaw)
#   back_150, back_40          the same spot looking into the sun (yaw -LightYaw - 180): backlit leaves and blades
#   tread_40                   an adc_mbt spawned at (352, 775) driving to (381, 790) through the verge grass (tracks press it)
#   oakdown_40                 lone tree -OakTree felled (Contention.TreeState <tree> 3 6): the folded oak on the ground
#   breach_40                  hedge_39 8 s after the engineers' charge (blast at -BlastAt s), the dust thinned: the sheared pieces
#   The runs go on to 62 s, past the sim's first hash line (tick 1200 = 60 s).
# -Set frametime: uncapped, real time step, one run per round; in each run the four lane views (lane/back at 150 and 40 m) are measured
#   with Alder and then the Bough/Wattle set swapped in place (Contention.ValeAlder 0/1), so each pair shares the run's load.
#   Before those, tread40: a tank driving the verge at 40 m, one drive per set (see Schedule). Windows of 4 wall seconds. Lines "<set> <view> round n: <mean> ms, p95 <ms>, 1% low <fps>, GPU <ms>, game <ms>, render <ms>,
#   draws <n>, primitives <n>" go to frametime.txt, then the medians per set and view.
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [ValidateSet("probe", "shots", "frametime")][string]$Set = "shots",
    [ValidateRange(1, 6)][int]$Rounds = 3,
    [double]$LightYaw = 145,
    [ValidateRange(0, 4095)][int]$OakTree = 5,
    [ValidateRange(0, 1023)][double]$OakX = 669,
    [ValidateRange(0, 1023)][double]$OakY = 300,
    [ValidateRange(0, 200)][int]$Squad = 28,
    [ValidateRange(40, 200)][double]$BlastAt = 47,
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

$vale = @("-ContentionMap=brodek_vale", "-ContentionScenario=valley")
$pattern = "fps|hash|Vale Alder|Vale Bough|Vale Wattle|ValeAlder|Breach|TreeState|Track contact|Frame window|RelativeRotation|Error"
$inv = [System.Globalization.CultureInfo]::InvariantCulture
function F([double]$v) { return $v.ToString("0.###", $inv) }
function View([double]$t, [double]$x, [double]$y, [int]$height, [double]$yaw = -90) {
    $pitch = if ($height -ge 150) { "-52.78" } else { "-42.18" }
    return @("$(F $t)=Contention.CameraPreset off", "$(F ($t + 0.3))=Contention.CameraLook $(F $x) $(F $y) $(F $yaw)",
        "$(F ($t + 0.6))=Contention.CameraHeight $height", "$(F ($t + 0.9))=Contention.CameraPitch $pitch")
}
$laneX = 381; $laneY = 786
# The battle level's sun (DirectionalLight_1) shines along UE yaw 145 at pitch -40 (-Set probe logs it); a camera yaw is a UE yaw too
# (Contention.CameraLook: -90 looks north).
$front = $LightYaw         # the camera looks the way the light goes: the sun behind it
$back = $LightYaw - 180    # the camera looks into the sun

if ($Set -eq "probe") {
    $s = @("2=showhud", "3=getall DirectionalLightComponent RelativeRotation", "3.5=getall DirectionalLight RootComponent") +
        (View 5 $laneX $laneY 150) + @("10=Shot", "11=Contention.ValeAlder 0", "13=Shot", "14=Contention.ValeAlder 1", "16=Shot")
    $run = Invoke-ContentionCapture -Out $Out -Name "probe" -Schedule $s -ShotNames @("alder", "bough", "alder_again") -Seconds 19 `
        -GameArgs ($vale + @("-UseFixedTimeStep", "-FPS=60")) -LogPattern $pattern -Engine $Engine
    Write-Output "log: $($run.Log)"
}
if ($Set -eq "shots") {
    $s = @("2=showhud", "10=Contention.Order spawn adc_combat_engineers 0 493 483", "12=Contention.Select $Squad",
        "12.5=Contention.Breach 493 497") +
        (View 13 $laneX $laneY 150 $front) + @("17=Shot") + (View 18 $laneX $laneY 40 $front) + @("22=Shot") +
        (View 23 $laneX $laneY 150 $back) + @("27=Shot") + (View 28 $laneX $laneY 40 $back) + @("32=Shot") +
        @("30=Contention.Order spawn adc_mbt 0 352 775", "32.5=Contention.Select $($Squad + 1)", "33=Contention.Move 381 790") +
        (View 33.5 366 783 40 $front) + @("37.5=Shot") +
        (View 38 $OakX $OakY 40) + @("39=Contention.TreeState $OakTree 3 6", "43=Shot") +
        (View ($BlastAt - 3) 493 497 40) + @("$(F ($BlastAt + 8))=Shot")
    $s = @($s | Sort-Object -Stable { [double]($_ -split '=', 2)[0] })   # the tank's spawn and move sit between two views' lines
    $names = @("lane_150", "lane_40", "back_150", "back_40", "tread_40", "oakdown_40", "breach_40")
    foreach ($way in @(@{ Name = "alder"; Extra = @() }, @{ Name = "before"; Extra = @("-ContentionOldAlder") })) {
        $null = Invoke-ContentionCapture -Out (Join-Path $Out $way.Name) -Name $way.Name -Schedule $s -ShotNames $names `
            -Seconds ([int][math]::Max($BlastAt + 11, 62)) -GameArgs ($vale + @("-UseFixedTimeStep", "-FPS=60") + $way.Extra) -LogPattern $pattern -Engine $Engine
    }
}
if ($Set -eq "frametime") {
    New-Item -ItemType Directory -Force -Path $Out | Out-Null
    # tread40 first: an adc_mbt (the valley's 28 forces are squads 0..27, so it is squad 28) drives the lane's verge east, then back
    # west, at 40 m; one set is measured on each drive (odd rounds Alder east, even rounds Alder west), so the tracks press both sets'
    # grass. Then each view: settle 3 s, Alder window, swap, settle 2 s, Bough/Wattle window, swap back. 4 s windows.
    $views = @(@("tread40", 40, $front), @("lane150", 150, $front), @("back150", 150, $back), @("lane40", 40, $front), @("back40", 40, $back))
    function Schedule([int]$n) {
        $first = if ($n % 2) { "alder" } else { "before" }
        $second = if ($n % 2) { "before" } else { "alder" }
        $s = @("2=showhud", "2.5=Contention.Order spawn adc_mbt 0 352 775", "3=Contention.Select 28") + (View 2.5 366 783 40 $front)
        if ($first -eq "before") { $s += "3.5=Contention.ValeAlder 0" }
        $s += @("5=Contention.Move 381 790", "6.5=Contention.FrameWindow 4 $($first)_tread40",
            "14.5=Contention.ValeAlder $(if ($second -eq 'alder') { 1 } else { 0 })", "15=Contention.Move 352 775",
            "16.5=Contention.FrameWindow 4 $($second)_tread40")
        if ($second -eq "before") { $s += "24.5=Contention.ValeAlder 1" }
        $t = 26.0
        foreach ($v in $views[1..($views.Count - 1)]) {
            $s += (View $t $laneX $laneY $v[1] $v[2])
            $s += @("$(F ($t + 3))=Contention.FrameWindow 4 alder_$($v[0])", "$(F ($t + 8))=Contention.ValeAlder 0",
                "$(F ($t + 10))=Contention.FrameWindow 4 before_$($v[0])", "$(F ($t + 15))=Contention.ValeAlder 1")
            $t += 17
        }
        return @{ Schedule = $s; Seconds = [int]($t + 2) }
    }
    $lines = @()
    $rows = @()
    for ($n = 1; $n -le $Rounds; $n++) {
        $plan = Schedule $n
        $run = Invoke-ContentionCapture -Out (Join-Path $Out "round_$n") -Name "frametime" -Schedule $plan.Schedule -ShotNames @() `
            -Seconds $plan.Seconds -MaxFps 0 -GameArgs $vale -LogPattern $pattern -Engine $Engine
        $text = Get-Content $run.Log -Raw
        foreach ($v in $views) {
            foreach ($way in @("alder", "before")) {
                $w = "$($way)_$($v[0])"
                $re = "Frame window ${w}: \d+ frames, mean ([0-9.]+) ms \([0-9.]+ fps\), p95 ([0-9.]+) ms, worst [0-9.]+ ms; " +
                    "(GPU mean ([0-9.]+) ms[^;]*|GPU n/a); [^;]*; (game thread mean ([0-9.]+) ms[^;]*|game thread n/a); [^;]*; " +
                    "draw calls mean ([0-9]+), worst [0-9]+, primitives mean ([0-9]+); 1% low ([0-9.]+) fps \(p99 [0-9.]+ ms\); " +
                    "(render thread mean ([0-9.]+) ms[^\r\n]*|render thread n/a)"
                if ($text -notmatch $re) { throw "no '$w' window in $($run.Log)" }
                $row = [pscustomobject]@{ Way = $way; View = $v[0]; Round = $n; Mean = [double]$Matches[1]; P95 = [double]$Matches[2]
                    Low = [double]$Matches[9]; Gpu = if ($Matches[4]) { [double]$Matches[4] } else { [double]::NaN }
                    Game = if ($Matches[6]) { [double]$Matches[6] } else { [double]::NaN }
                    Render = if ($Matches[11]) { [double]$Matches[11] } else { [double]::NaN }
                    Draws = [int]$Matches[7]; Prims = [int]$Matches[8] }
                $rows += $row
                $lines += "$way $($v[0]) round ${n}: $(F $row.Mean) ms, p95 $(F $row.P95) ms, 1% low $(F $row.Low) fps, GPU $(F $row.Gpu) ms, " +
                    "game $(F $row.Game) ms, render $(F $row.Render) ms, draws $($row.Draws), primitives $($row.Prims)"
            }
        }
        $swaps = [regex]::Matches($text, "Contention\.ValeAlder [01]: [^\r\n]*") | ForEach-Object { $_.Value }
        $lines += "round ${n} swaps: $($swaps -join ' | ')"
    }
    function Median([double[]]$xs) {
        $s = @($xs | Sort-Object); $m = $s.Count
        if ($m -eq 0) { return [double]::NaN }
        if ($m % 2) { return $s[[math]::Floor($m / 2)] } else { return ($s[$m / 2 - 1] + $s[$m / 2]) / 2 }
    }
    foreach ($v in $views) {
        foreach ($way in @("alder", "before")) {
            $r = @($rows | Where-Object { $_.Way -eq $way -and $_.View -eq $v[0] })
            $lines += "median $way $($v[0]) ($($r.Count) rounds): $(F (Median $r.Mean)) ms, p95 $(F (Median $r.P95)) ms, " +
                "1% low $(F (Median $r.Low)) fps, GPU $(F (Median $r.Gpu)) ms, game $(F (Median $r.Game)) ms, render $(F (Median $r.Render)) ms"
        }
        $d = @(for ($n = 1; $n -le $Rounds; $n++) {
            $a = $rows | Where-Object { $_.Way -eq "alder" -and $_.View -eq $v[0] -and $_.Round -eq $n }
            $b = $rows | Where-Object { $_.Way -eq "before" -and $_.View -eq $v[0] -and $_.Round -eq $n }
            $a.Gpu - $b.Gpu })
        $lines += "GPU alder - before $($v[0]) per round: $(($d | ForEach-Object { F $_ }) -join ', ') ms; median $(F (Median $d)) ms"
    }
    $lines | Set-Content (Join-Path $Out "frametime.txt")
    $lines
}
