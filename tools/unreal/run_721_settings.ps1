# Engine settings evidence for #721, on the battle map (the change is about the battle frame: its wires, fences and
# procedural terrain), through the #461 launcher. Modes (warm: see below):
#   frametime  uncapped fps of the whole run (the "Battle view done" line) per configuration, -Repeats times each, with the
#              scalability levels and cvars logged at 70 s and one ProfileGPU dump at 75 s; prints one line per run and the median of each
#   shots      per configuration, the village street's poles, wires and fences at 100 m (ref100) and at the 40 m game camera
#   lumen      the project configuration only: the 100 m village view lit, as Lumen's scene (r.Lumen.Visualize 3), as its surface
#              cache coverage (5), and as the mesh and global distance fields: is the ProceduralMeshComponent terrain in them?
# Configurations (-Configs, any of):
#   project    Config/ as it is (the shipped settings)
#   epic       the engine's Epic values for the two #609 cvars (8 directional shadow rays, TSR history 200 %), set from the console
#   cine       every scalability group at 4 (cinematic: 16 shadow rays, TSR history 200 %, and the other groups' cinematic values)
#   raytracing ray-tracing support compiled in (r.RayTracing=1 and the skin cache it needs, r.SkinCache.CompileShaders=1, through
#              -ini); Lumen stays on software tracing
#   substrate  Substrate materials (r.Substrate=1 through -ini)
# raytracing and substrate need a full shader build: run -Mode warm with -Configs of one of them first (one 20 min run that
# only compiles), or the frame-time runs measure the compiler.
# Usage (PowerShell tool, from the repo root):
#   & tools/unreal/run_721_settings.ps1 -Out D:\Contention\work\721\ft -Mode frametime -Configs project,epic -Repeats 3
#   & tools/unreal/run_721_settings.ps1 -Out D:\Contention\work\721\shots -Mode shots -Configs project,epic
#   & tools/unreal/run_721_settings.ps1 -Out D:\Contention\work\721\lumen -Mode lumen
param(
    [Parameter(Mandatory = $true)][string]$Out,
    [Parameter(Mandatory = $true)][ValidateSet("frametime", "shots", "lumen", "warm")][string]$Mode,
    [ValidateSet("project", "epic", "cine", "raytracing", "substrate")][string[]]$Configs = @("project"),
    [ValidateRange(1, 10)][int]$Repeats = 3,
    [string]$Engine = "D:\UE\5.8"
)
$ErrorActionPreference = "Stop"
. "$PSScriptRoot\ContentionCapture.ps1"

$table = @{
    project    = @{ Args = @(); Scalability = -1 }
    epic       = @{ Args = @("-ExecCmds=`"r.Shadow.Virtual.SMRT.RayCountDirectional 8,r.TSR.History.ScreenPercentage 200`""); Scalability = -1 }
    cine       = @{ Args = @(); Scalability = 4 }
    raytracing = @{ Args = @("-ini:Engine:[/Script/Engine.RendererSettings]:r.RayTracing=1,[/Script/Engine.RendererSettings]:r.SkinCache.CompileShaders=1"); Scalability = -1 }
    substrate  = @{ Args = @("-ini:Engine:[/Script/Engine.RendererSettings]:r.Substrate=1"); Scalability = -1 }
}
# The village street (map 01): pole line, service drops to the houses, garden fences (run_wire_shots.ps1 view 3).
$look = "512 500 -90"
# Logs each cvar's value and who set it (console query), so a run shows which settings it measured.
$queries = @("sg.ShadowQuality", "sg.AntiAliasingQuality", "r.Shadow.Virtual.SMRT.RayCountDirectional", "r.TSR.History.ScreenPercentage", "r.RayTracing", "r.Substrate")

function Invoke-Config([string]$name, [string]$dir, [string[]]$schedule, [int]$seconds, [int]$maxFps, [string[]]$shotNames) {
    $c = $table[$name]
    Invoke-ContentionCapture -Out $dir -Name $name -Schedule $schedule -Seconds $seconds -MaxFps $maxFps -ShotNames $shotNames `
        -GameArgs $c.Args -Scalability $c.Scalability -LogPattern "Battle view done|LastSetBy|Error:" -Engine $Engine
}

switch ($Mode) {
    "warm" {
        foreach ($name in $Configs) {
            $null = Invoke-Config $name "$Out\warm_$name" @("44=Contention.CameraLook $look", "44.5=Contention.CameraPreset ref100") 1200 30 @()
        }
    }
    "frametime" {
        $results = @{}
        foreach ($i in 1..$Repeats) {
            foreach ($name in $Configs) {
                $at = @("44=Contention.CameraLook $look", "44.5=Contention.CameraPreset ref100")
                $t = 70.0
                foreach ($q in $queries) { $at += ("{0}={1}" -f $t.ToString([cultureinfo]::InvariantCulture), $q); $t += 0.2 }
                $at += "75=ProfileGPU"
                $run = Invoke-Config $name "$Out\${name}_$i" $at 90 0 @()
                $line = (Get-Content $run.Log | Select-String "Battle view done").Line
                if ($line -notmatch "= ([0-9.]+) fps") { throw "no fps line in the $name run $i" }
                if (-not $results.ContainsKey($name)) { $results[$name] = @() }
                $results[$name] += [double]$Matches[1]
                Write-Output ("{0} run {1}: {2:N1} fps, peak memory {3:N0} MB" -f $name, $i, [double]$Matches[1], $run.PeakMemoryMB)
            }
        }
        foreach ($name in $Configs) {
            $s = $results[$name] | Sort-Object
            Write-Output ("{0}: median {1:N1} fps of {2} (min {3:N1}, max {4:N1})" -f $name, $s[[int][math]::Floor($s.Count / 2)], $s.Count, $s[0], $s[-1])
        }
    }
    "shots" {
        foreach ($name in $Configs) {
            $at = @("44=Contention.CameraLook $look", "44.5=Contention.CameraPreset ref100", "50=Shot",
                "51=Contention.CameraPreset off", "51.3=Contention.CameraGame 40", "56=Shot")
            $null = Invoke-Config $name "$Out\$name" $at 58 60 @("street_100m", "street_40m")
        }
    }
    "lumen" {
        $at = @("44=Contention.CameraLook $look", "44.5=Contention.CameraPreset ref100", "50=Shot",
            "51=r.Lumen.Visualize 3", "54=Shot",
            "55=r.Lumen.Visualize 5", "58=Shot",
            "59=r.Lumen.Visualize 0", "59.2=ShowFlag.VisualizeMeshDistanceFields 1", "62=Shot",
            "63=ShowFlag.VisualizeMeshDistanceFields 0", "63.2=ShowFlag.VisualizeGlobalDistanceField 1", "66=Shot")
        $null = Invoke-Config "project" "$Out\project" $at 68 60 @("lit", "lumen_scene", "surface_cache", "mesh_sdf", "global_sdf")
    }
}
