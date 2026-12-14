param([string]$Engine="D:\UE\5.8",[switch]$Street)
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot\..\..\..").Path
$study="$root\Saved\Court\Field\BrodekVale"
$trial="$study\Battle\Trial"
$job=if($Street){'vale_import_street'}else{'vale_models'}
$done=if($Street){'Vale frontage loaded'}else{'Verified Brodek Vale models 45'}
$log=if($Street){"$study\Street\Import.log"}else{"$study\Battle\Models.log"}
$lock=New-Item -ItemType Directory -Path "$root\Saved\Court\Editor.lock" -ErrorAction Stop
try {
    if(Get-Process UnrealEditor* -ErrorAction SilentlyContinue){throw "Editor in use"}
    $cmd="$Engine\Engine\Binaries\Win64\UnrealEditor-Cmd.exe"
    $opts=@("$trial\Contention.uproject","-run=pythonscript","-script=$PSScriptRoot\$job.py",
        "-unattended","-nosplash","-nosound","-RenderOffscreen","-abslog=$log",
        "-DisablePlugins=EditorToolset,PCGToolset,ModelContextProtocol,PCGPrimitives,Fab,Bridge")
    $proc=Start-Process -FilePath $cmd -ArgumentList $opts -PassThru -WindowStyle Hidden
    $proc.PriorityClass='BelowNormal'
    $proc.WaitForExit()
    if($proc.ExitCode -or !(Select-String -LiteralPath $log -SimpleMatch $done)){
        Select-String -LiteralPath $log -Pattern 'Python: Error|: Error:' | Select-Object -Last 10 | ForEach-Object Line
        throw "Check $log"
    }
    Write-Output $done
} finally { $lock.Delete($false) }
