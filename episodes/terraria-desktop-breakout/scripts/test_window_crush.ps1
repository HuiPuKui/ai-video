param(
    [switch]$AutoClose
)

$ErrorActionPreference = "Stop"

Add-Type -TypeDefinition @'
using System;
using System.Text;
using System.Collections.Generic;
using System.Runtime.InteropServices;

public struct WRECT { public int Left, Top, Right, Bottom; }
public struct WPOINT { public int X, Y; }

public class WinTarget {
    public IntPtr Hwnd;
    public uint Pid;
    public string Title;
}

public static class WindowCrushTester {
    public delegate bool EnumWindowsProc(IntPtr hWnd, IntPtr lParam);

    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumWindowsProc lpEnumFunc, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetWindowText(IntPtr hWnd, StringBuilder lpString, int nMaxCount);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint lpdwProcessId);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hWnd, out WRECT lpRect);
    [DllImport("user32.dll")] public static extern bool GetClientRect(IntPtr hWnd, out WRECT lpRect);
    [DllImport("user32.dll")] public static extern bool ClientToScreen(IntPtr hWnd, ref WPOINT lpPoint);
    [DllImport("user32.dll")] public static extern int GetWindowLong(IntPtr hWnd, int nIndex);
    [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr hWnd, IntPtr hWndInsertAfter, int X, int Y, int cx, int cy, uint uFlags);
    [DllImport("user32.dll")] public static extern int SetWindowRgn(IntPtr hWnd, IntPtr hRgn, bool bRedraw);
    [DllImport("gdi32.dll")] public static extern IntPtr CreateRectRgn(int nLeftRect, int nTopRect, int nRightRect, int nBottomRect);
    [DllImport("gdi32.dll")] public static extern bool DeleteObject(IntPtr hObject);
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();

    public const uint SWP_NOZORDER = 0x0004;
    public const uint SWP_NOACTIVATE = 0x0010;

    public static List<WinTarget> FindTargets(HashSet<uint> dotnetPids) {
        List<WinTarget> list = new List<WinTarget>();
        EnumWindows(delegate(IntPtr h, IntPtr l) {
            if (!IsWindowVisible(h)) return true;
            StringBuilder sb = new StringBuilder(256);
            GetWindowText(h, sb, 256);
            string title = sb.ToString();
            uint pid;
            GetWindowThreadProcessId(h, out pid);
            if (dotnetPids.Contains(pid) || title.IndexOf("tModLoader", StringComparison.OrdinalIgnoreCase) >= 0 || title.IndexOf("Terraria", StringComparison.OrdinalIgnoreCase) >= 0) {
                WRECT r;
                GetWindowRect(h, out r);
                if ((r.Right - r.Left) >= 200 && (r.Bottom - r.Top) >= 100) {
                    WinTarget wt = new WinTarget();
                    wt.Hwnd = h;
                    wt.Pid = pid;
                    wt.Title = title;
                    list.Add(wt);
                }
            }
            return true;
        }, IntPtr.Zero);
        return list;
    }
}
'@

[WindowCrushTester]::SetProcessDPIAware() | Out-Null

# Locate tModLoader dotnet PIDs
$pids = New-Object 'System.Collections.Generic.HashSet[uint32]'
Get-CimInstance Win32_Process -Filter "Name='dotnet.exe'" | ForEach-Object {
    if ($_.CommandLine -match "tModLoader\.dll") {
        [void]$pids.Add([uint32]$_.ProcessId)
    }
}

$targets = [WindowCrushTester]::FindTargets($pids)
if ($targets.Count -eq 0) {
    Write-Host "[ERROR] Could not find a visible tModLoader window! Make sure tModLoader is open and not minimized." -ForegroundColor Red
    if (-not $AutoClose) { Read-Host "Press Enter to exit" }
    exit 1
}

$t = $targets[0]
$hwnd = $t.Hwnd
$origW = New-Object WRECT
$origC = New-Object WRECT
$origPt = New-Object WPOINT
[WindowCrushTester]::GetWindowRect($hwnd, [ref]$origW) | Out-Null
[WindowCrushTester]::GetClientRect($hwnd, [ref]$origC) | Out-Null
[WindowCrushTester]::ClientToScreen($hwnd, [ref]$origPt) | Out-Null
$style = [WindowCrushTester]::GetWindowLong($hwnd, -16)
$exStyle = [WindowCrushTester]::GetWindowLong($hwnd, -20)

$ow = $origW.Right - $origW.Left
$oh = $origW.Bottom - $origW.Top

Write-Host "=== Found tModLoader Window ===" -ForegroundColor Cyan
Write-Host ("HWND   : 0x{0:X} (PID={1})" -f $hwnd.ToInt64(), $t.Pid)
Write-Host ("Title  : {0}" -f $t.Title)
Write-Host ("Window : ({0},{1}) Size={2}x{3}" -f $origW.Left, $origW.Top, $ow, $oh)
Write-Host ("Client : {0}x{1} Origin=({2},{3})" -f $origC.Right, $origC.Bottom, $origPt.X, $origPt.Y)
Write-Host ("Style  : 0x{0:X8}  ExStyle: 0x{1:X8}" -f $style, $exStyle)
Write-Host ""
Write-Host "Keep watching the tModLoader window! Test starts in 2 seconds (auto-restores at end)..." -ForegroundColor Yellow
Start-Sleep -Seconds 2

function Show-State([string]$label) {
    $wr = New-Object WRECT
    $cr = New-Object WRECT
    [WindowCrushTester]::GetWindowRect($hwnd, [ref]$wr) | Out-Null
    [WindowCrushTester]::GetClientRect($hwnd, [ref]$cr) | Out-Null
    Write-Host ("  [{0}] Window={1}x{2} (Top={3}, Bottom={4}) | Client={5}x{6}" -f $label, ($wr.Right - $wr.Left), ($wr.Bottom - $wr.Top), $wr.Top, $wr.Bottom, $cr.Right, $cr.Bottom)
}

try {
    # --- TEST A: Stepped SetWindowPos top-down crush ---
    Write-Host "=== TEST A: Stepped SetWindowPos (push top border down, anchor bottom) ===" -ForegroundColor Green
    $flags = [WindowCrushTester]::SWP_NOZORDER -bor [WindowCrushTester]::SWP_NOACTIVATE
    foreach ($targetH in @(450, 250, 120)) {
        $newTop = $origW.Bottom - $targetH
        [WindowCrushTester]::SetWindowPos($hwnd, [IntPtr]::Zero, $origW.Left, $newTop, $ow, $targetH, $flags) | Out-Null
        Start-Sleep -Milliseconds 150
        Show-State ("Requested H=" + $targetH + " after 150ms")
        Start-Sleep -Milliseconds 1000
        Show-State ("Requested H=" + $targetH + " after 1.15s")
    }

    # Restore before Test B
    [WindowCrushTester]::SetWindowPos($hwnd, [IntPtr]::Zero, $origW.Left, $origW.Top, $ow, $oh, $flags) | Out-Null
    Start-Sleep -Milliseconds 800

    # --- TEST B: Smooth 60fps SetWindowPos top-down crush ---
    Write-Host ""
    Write-Host "=== TEST B: Smooth 60fps SetWindowPos (2 sec continuous top-down crush -> 110px) ===" -ForegroundColor Green
    $steps = 90
    for ($i = 1; $i -le $steps; $i++) {
        $h = [int]($oh - (($oh - 110) * $i / $steps))
        $top = $origW.Bottom - $h
        [WindowCrushTester]::SetWindowPos($hwnd, [IntPtr]::Zero, $origW.Left, $top, $ow, $h, $flags) | Out-Null
        Start-Sleep -Milliseconds 16
    }
    Show-State "End of 60fps SetWindowPos"
    Start-Sleep -Milliseconds 1000
    Show-State "1s after SetWindowPos stopped"

    # Restore before Test C
    [WindowCrushTester]::SetWindowPos($hwnd, [IntPtr]::Zero, $origW.Left, $origW.Top, $ow, $oh, $flags) | Out-Null
    Start-Sleep -Milliseconds 800

    # --- TEST C: Smooth 60fps SetWindowRgn top-down clip ---
    Write-Host ""
    Write-Host "=== TEST C: Smooth 60fps SetWindowRgn (2 sec clip top->bottom down to 80px slit) ===" -ForegroundColor Green
    Write-Host "  (Watch carefully: does it flicker, show black flashes, or turn into Vista borders?)" -ForegroundColor Yellow
    for ($i = 1; $i -le 90; $i++) {
        $cutTop = [int](($oh - 80) * $i / 90)
        $rgn = [WindowCrushTester]::CreateRectRgn(0, $cutTop, $ow, $oh)
        [WindowCrushTester]::SetWindowRgn($hwnd, $rgn, $true) | Out-Null
        Start-Sleep -Milliseconds 16
    }
    Start-Sleep -Milliseconds 1200

    # --- TEST D: Smooth 60fps SetWindowRgn left+right squeeze ---
    Write-Host ""
    Write-Host "=== TEST D: Smooth 60fps SetWindowRgn (2 sec left+right squeeze down to 80px slit) ===" -ForegroundColor Green
    for ($i = 1; $i -le 90; $i++) {
        $cutX = [int]((($ow - 80) / 2) * $i / 90)
        $rgn = [WindowCrushTester]::CreateRectRgn($cutX, 0, ($ow - $cutX), $oh)
        [WindowCrushTester]::SetWindowRgn($hwnd, $rgn, $true) | Out-Null
        Start-Sleep -Milliseconds 16
    }
    Start-Sleep -Milliseconds 1200
}
finally {
    Write-Host ""
    Write-Host "=== Restoring original tModLoader window ===" -ForegroundColor Cyan
    [WindowCrushTester]::SetWindowRgn($hwnd, [IntPtr]::Zero, $true) | Out-Null
    $flags = [WindowCrushTester]::SWP_NOZORDER -bor [WindowCrushTester]::SWP_NOACTIVATE
    [WindowCrushTester]::SetWindowPos($hwnd, [IntPtr]::Zero, $origW.Left, $origW.Top, $ow, $oh, $flags) | Out-Null
    Start-Sleep -Milliseconds 300
    Show-State "Restored"
}

Write-Host ""
Write-Host "All 4 tests completed cleanly! Copy the output above and tell me what you visually saw in Test A/B/C/D." -ForegroundColor Cyan
if (-not $AutoClose) {
    Read-Host "Press Enter to close"
}
