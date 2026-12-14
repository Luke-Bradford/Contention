# Named off-screen match shots. Both levels have the same origin, street, light and camera.
param([switch]$Compare, [string]$Engine = 'D:\UE\5.8')
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path "$PSScriptRoot\..\..\..").Path
. "$repo\tools\unreal\ContentionCapture.ps1"

$views = [ordered]@{
    street   = '13 -35 4 6.2 -111 58'
    tactical = '23 -39 46.3 -42 -120.53 51'
    detail   = '-4.8 -16.4 2.7 -1 -66 55'
    roof     = '-15.2 -17 27.7 -32 -48.2 56'
    strategic = '42 -79 127.45 -53.38 -118 47'
}
$schedule = @('1=showhud', '1.1=r.ScreenPercentage 100')
$t = 2
foreach ($pose in $views.Values) {
    $schedule += "$t=Contention.CameraMatch $pose"
    $schedule += "$($t+3)=Shot"
    $t += 4
}
$levels = @('BenchmarkCourt')
if ($Compare) { $levels += 'BenchmarkCourtA' }
foreach ($level in $levels) {
    $options = @{
        Out = "$repo\Saved\Court"
        Name = $level
        Level = $level
        Engine = $Engine
        Schedule = $schedule
        ShotNames = @($views.Keys)
        Seconds = $t+1
        Scalability = 3
        # These editor toolsets try to register unavailable Python classes in -game.
        GameArgs = @('-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives')
        LogPattern = 'CameraMatch: frozen|LogMaterial: Warning|Error:'
    }
    Invoke-ContentionCapture @options | Select-Object ExitCode, WallSeconds
}
