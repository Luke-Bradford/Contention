# Read-only game captures for the visual journal. One shared editor lease per map.
param([Parameter(Mandatory)][ValidateSet("Brodek","Roster","CourtLight","Battle","Street")][string]$Set)
$ErrorActionPreference = "Stop"
$root = (Resolve-Path "$PSScriptRoot\..\..\..").Path
. "$root\tools\unreal\ContentionCapture.ps1"
$out = "$root\Saved\Court\Survey"
$run = @{
    Out = $out
    Name = $Set
    GameArgs = @("-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives")
    Scalability = 3
    LogPattern = "Battle view done|look-dev|drawn with|LogMaterial: Warning|Error:|CameraMatch: frozen"
}
$at = @("1=showhud","1.1=r.ScreenPercentage 100")
$labels = @()
function Add-ReviewPose([string]$Name,[string]$Pose,[int]$Hold=4) {
    $script:at += "$script:t=Contention.CameraMatch $Pose"
    $script:t += $Hold
    $script:at += "$script:t=Shot"
    $script:labels += $Name
    $script:t++
}
if ($Set -eq "Brodek") {
    $run.GameArgs += @("-ContentionScenario=slice","-ContentionNoFog")
    $t = 7
    Add-ReviewPose "south" "303 22 86 -55 -90 59"
    Add-ReviewPose "north" "683 1009 80 -54 90 62"
    Add-ReviewPose "plain" "512 512 1190 -90 -90 79" 6
    Add-ReviewPose "valley" "880 10 575 -44 -126 81"
    Add-ReviewPose "ridge" "745 655 121 -43 -112 67"
    Add-ReviewPose "farm" "283 292 130 -47 -125 59"
    Add-ReviewPose "town" "566 419 150 -52 -119 59"
    Add-ReviewPose "lane" "535 456 52 -37 -108 65"
    $at += "$t=Contention.LookSun lowsun"
    $t += 3
    Add-ReviewPose "laneSun" "535 456 52 -37 -108 65" 5
    Add-ReviewPose "townSun" "566 419 150 -52 -119 59"
    Add-ReviewPose "farmSun" "283 292 130 -47 -125 59"
    Add-ReviewPose "valleySun" "880 10 575 -44 -126 81"
}
if ($Set -eq "Roster") {
    $run.LookDev = $true
    $at += @("3=Contention.LookDev 0 0","3.5=Contention.CameraPreset off","3.8=Contention.SoldierTint 0")
    $t=5
    Add-ReviewPose "formation" "34 -32 40 -37 -105 62" 6
    Add-ReviewPose "adc" "23 -14 10 -18 -101 83"
    Add-ReviewPose "edp" "23 0 10 -18 -101 83"
    Add-ReviewPose "infantry" "5 -9 2.05 -7 -94 68"
    Add-ReviewPose "profile" "1.8 -5 1.56 -6 -95 49"
    Add-ReviewPose "crew" "8.4 -5 1.56 -6 -100 49"
    Add-ReviewPose "worn" "24 11 12 -20 -101 83"
}
if ($Set -eq "CourtLight") {
    $run.Level = "BenchmarkCourtProof"
    $t=3
    Add-ReviewPose "block" "23 -39 46.3 -42 -120.53 51"
    Add-ReviewPose "team" "7.58 -6.45 1.94 -10 141 61"
    Add-ReviewPose "wagon" "6.8 -17.62 2.02 -6 -146 51"
    $at += "$t=Contention.LightRig overcast"
    $t+=5
    Add-ReviewPose "cloudWagon" "6.8 -17.62 2.02 -6 -146 51"
    Add-ReviewPose "cloudTeam" "7.58 -6.45 1.94 -10 141 61"
    Add-ReviewPose "cloudBlock" "23 -39 46.3 -42 -120.53 51"
}
if ($Set -eq "Battle") {
    # Use the project's existing map 01 demo, with the action camera from run_vfx_shots.
    $run.GameArgs += @("-ContentionAdvanceTo=512,520", "-ContentionFollow", "-ContentionNoFog")
    $at += @("24=Contention.CameraPreset off","25=Contention.CameraHeight 38")
    foreach ($n in 1..10) {
        $t=39+5*$n
        $at += "$t=Contention.CameraFollow 1"
        $at += "$($t+2)=Contention.CameraFollow 0"
        $at += "$($t+3)=Shot"
        $at += "$($t+4)=Shot"
        $labels += @("action${n}a","action${n}b")
    }
    $t += 6
}
if ($Set -eq "Street") {
    $run.GameArgs += @("-ContentionAdvanceTo=512,520","-ContentionNoFog")
    $at += "3=Contention.LookSun lowsun"
    foreach ($cam in @(
        @(7,"North","533 977 6 -13 -130 57"),
        @(16,"Field","540 956 11 -14 -118 64"),
        @(27,"Crossing","513 432 6 -9 -96 68"),
        @(40,"Lane","518 481 6 -8 -99 56"),
        @(51,"Road","505 507 2.5 -3 -55 66"),
        @(62,"Gate","522 517 5 -10 -144 66"),
        @(73,"Church","487 512 7 -12 -16 62"),
        @(84,"Yard","523 538 4 -6 130 59"))) {
        $t=$cam[0]
        $at += "$t=Contention.CameraMatch $($cam[2])"
        foreach ($i in 1..4) {
            $at += "$($t+2+1.45*$i)=Shot"
            $labels += "$($cam[1])$i"
        }
    }
    $t += 10
}
if (-not $labels.Count) { throw "No shot list for $Set" }
$leasePath="$root\Saved\Court\Editor.lock"
$lease=New-Item -ItemType Directory -Path $leasePath -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) { throw "Editor busy." }
    Invoke-ContentionCapture @run -Schedule $at -ShotNames $labels -Seconds ($t+2) | Select-Object ExitCode,WallSeconds
} finally {
    $lease.Delete($false)
}
