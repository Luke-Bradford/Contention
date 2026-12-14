# Import either six scaled masks or the shared placement material into an isolated project.
param([ValidateSet("Half","Quarter","HalfOther","QuarterOther","Live","Static","Swap")][string]$Mode="Half",[string]$Engine="D:\UE\5.8")
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$pigment=$Mode -in @("Live","Static","Swap")
$group=if($pigment){"Pigment"}else{"Wash"}
$project=if($pigment){"pigment_project"}else{"wash_project"}
$work="$root\Saved\Court\Field\$group\$Mode"
$trial="$work\Trial"
$dest=$work
$off="-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge"
$bad=': Error:|LogMaterial: Warning|Failed to compile Material|LoadErrors: While trying to load package|FPackageName: Skipped package /Game/|LightRig: (ignoring|unknown key|the level lacks)'
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue) { throw "Editor in use" }
    $version=(Get-Content "$Engine\Engine\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId
    if ((Get-Content "$trial\Binaries\Win64\UnrealEditor.modules" -Raw|ConvertFrom-Json).BuildId -ne $version) {
        throw "Select a compatible build before capturing"
    }
    python "$PSScriptRoot\$project.py" $Mode --initial
    if ($LASTEXITCODE) { throw "Check house project" }
    $import=if($pigment){"pigment_import"}else{"wash_import"}
    $success=if($pigment){"Verified placement material for six static models"}else{"Verified six smaller wall masks"}
    $log="$dest\Import.log"
    $self=Get-Process -Id $PID
    $priority=$self.PriorityClass
    try {
        $self.PriorityClass="BelowNormal"
        & "$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$trial\Contention.uproject" -run=pythonscript "-script=$PSScriptRoot\$import.py" -unattended -nosplash -nosound -RenderOffscreen "-abslog=$log" $off
    } finally { $self.PriorityClass=$priority }
    if ($LASTEXITCODE -or -not (Select-String -LiteralPath $log -SimpleMatch $success) -or
        (Select-String -LiteralPath $log -Pattern $bad)) {throw "Check $log"}
    python "$PSScriptRoot\$project.py" $Mode
    if ($LASTEXITCODE) { throw "Check staged house" }
} finally {
    $lock.Delete($false)
}
