<#
.SYNOPSIS
  Drives the RTS camera (#10) with real keyboard and mouse-wheel input and screenshots each step, so a camera
  change can be checked in the running game without a person at the keyboard.

.DESCRIPTION
  Launches the demo battle windowed, brings the window to the front, parks the cursor in the middle (no edge
  pan), then: start view -> hold W (pan) -> hold Q (rotate) -> wheel in (close band) -> wheel out (operational
  band) -> F (auto-follow on) -> wait. Saves one PNG per step to -OutDir and prints the camera lines from the
  game log. Needs an interactive desktop (a connected RDP session or the console), not a service.

.EXAMPLE
  powershell -File tools/unreal/drive_camera.ps1 -OutDir C:/build/camera
#>
param(
    [string]$OutDir = (Join-Path $env:TEMP "contention-camera"),
    [string]$Engine = "D:\UE\5.8\Engine\Binaries\Win64\UnrealEditor.exe",
    [int]$LoadSeconds = 45
)
$ErrorActionPreference = "Stop"
$Project = (Resolve-Path (Join-Path $PSScriptRoot "..\..\Contention.uproject")).Path
New-Item -ItemType Directory -Force $OutDir | Out-Null

Add-Type -AssemblyName System.Drawing
Add-Type @"
using System;
using System.Runtime.InteropServices;
public static class ContentionInput {
    [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
    [DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte scan, uint flags, UIntPtr extra);
    [DllImport("user32.dll")] public static extern void mouse_event(uint flags, int dx, int dy, int data, UIntPtr extra);
    public static void Key(byte vk, bool down) { keybd_event(vk, 0, down ? 0u : 2u, UIntPtr.Zero); }
    public static void Wheel(int notches) { mouse_event(0x0800, 0, 0, notches * 120, UIntPtr.Zero); }
}
"@

function Shot([IntPtr]$Hwnd, [string]$Name) {
    $r = New-Object ContentionInput+RECT
    [ContentionInput]::GetWindowRect($Hwnd, [ref]$r) | Out-Null
    $bmp = New-Object System.Drawing.Bitmap ($r.R - $r.L), ($r.B - $r.T)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.CopyFromScreen($r.L, $r.T, 0, 0, $bmp.Size)
    $path = Join-Path $OutDir "$Name.png"
    $bmp.Save($path, [System.Drawing.Imaging.ImageFormat]::Png)
    $g.Dispose(); $bmp.Dispose()
    Write-Host "shot $path"
}
function Hold([IntPtr]$Hwnd, [byte]$Vk, [double]$Seconds) {
    [ContentionInput]::SetForegroundWindow($Hwnd) | Out-Null
    [ContentionInput]::Key($Vk, $true); Start-Sleep -Milliseconds ([int]($Seconds * 1000)); [ContentionInput]::Key($Vk, $false)
}
function Wheel([IntPtr]$Hwnd, [int]$Notches) {
    [ContentionInput]::SetForegroundWindow($Hwnd) | Out-Null
    $step = [Math]::Sign($Notches)
    for ($i = 0; $i -lt [Math]::Abs($Notches); $i++) { [ContentionInput]::Wheel($step); Start-Sleep -Milliseconds 60 }
}

$log = Join-Path (Split-Path $Project) "Saved\Logs\Contention.log"
$game = Start-Process -FilePath $Engine -PassThru -ArgumentList @(
    "`"$Project`"", "/Game/Maps/Battle", "-game", "-ContentionBattle", "-ContentionSeconds=90",
    "-windowed", "-ResX=1280", "-ResY=720", "-nop4")
Start-Sleep -Seconds $LoadSeconds
$game.Refresh()
$hwnd = $game.MainWindowHandle
if ($hwnd -eq [IntPtr]::Zero) { throw "game window not found" }
[ContentionInput]::SetForegroundWindow($hwnd) | Out-Null
$r = New-Object ContentionInput+RECT
[ContentionInput]::GetWindowRect($hwnd, [ref]$r) | Out-Null
[ContentionInput]::SetCursorPos([int](($r.L + $r.R) / 2), [int](($r.T + $r.B) / 2)) | Out-Null
Start-Sleep -Seconds 1

Shot $hwnd "1_start"
Hold $hwnd 0x57 1.5; Start-Sleep -Milliseconds 500; Shot $hwnd "2_after_W"     # W: pan forward
Hold $hwnd 0x51 1.0; Start-Sleep -Milliseconds 500; Shot $hwnd "3_after_Q"     # Q: rotate
Wheel $hwnd 14;      Start-Sleep -Seconds 1;        Shot $hwnd "4_close"       # wheel in
Wheel $hwnd -40;     Start-Sleep -Seconds 1;        Shot $hwnd "5_operational" # wheel out
Wheel $hwnd 18;      Start-Sleep -Seconds 1
Hold $hwnd 0x46 0.1; Start-Sleep -Seconds 8;        Shot $hwnd "6_follow"      # F: auto-follow on

$game.WaitForExit()
Select-String -Path $log -Pattern "LogContention" | ForEach-Object Line
