param(
    [switch]$AutoClose
)

$ErrorActionPreference = "Stop"
$logPath = Join-Path $PSScriptRoot "last_test_log.txt"
$script:logLines = New-Object System.Collections.Generic.List[string]

function Log([string]$msg, [string]$color = "White") {
    Write-Host $msg -ForegroundColor $color
    $script:logLines.Add($msg)
}

Add-Type -TypeDefinition @'
using System;
using System.Text;
using System.Collections.Generic;
using System.Runtime.InteropServices;

public struct VRECT { public int Left, Top, Right, Bottom; }
public struct VPOINT { public int X, Y; }

public class VWinTarget {
    public IntPtr Hwnd;
    public uint Pid;
    public string Title;
}

public static class VerticalCrushTester {
    public delegate bool EnumWindowsProc(IntPtr hWnd, IntPtr lParam);

    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumWindowsProc lpEnumFunc, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetWindowText(IntPtr hWnd, StringBuilder lpString, int nMaxCount);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint lpdwProcessId);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hWnd, out VRECT lpRect);
    [DllImport("user32.dll")] public static extern bool GetClientRect(IntPtr hWnd, out VRECT lpRect);
    [DllImport("user32.dll")] public static extern bool ClientToScreen(IntPtr hWnd, ref VPOINT lpPoint);
    [DllImport("user32.dll")] public static extern int GetWindowLong(IntPtr hWnd, int nIndex);
    [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr hWnd, IntPtr hWndInsertAfter, int X, int Y, int cx, int cy, uint uFlags);
    [DllImport("user32.dll")] public static extern int SetWindowRgn(IntPtr hWnd, IntPtr hRgn, bool bRedraw);
    [DllImport("gdi32.dll")] public static extern IntPtr CreateRectRgn(int nLeftRect, int nTopRect, int nRightRect, int nBottomRect);
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();

    public const uint SWP_NOZORDER = 0x0004;
    public const uint SWP_NOACTIVATE = 0x0010;

    public static List<VWinTarget> FindTargets(HashSet<uint> dotnetPids) {
        List<VWinTarget> list = new List<VWinTarget>();
        EnumWindows(delegate(IntPtr h, IntPtr l) {
            if (!IsWindowVisible(h)) return true;
            StringBuilder sb = new StringBuilder(256);
            GetWindowText(h, sb, 256);
            string title = sb.ToString();
            uint pid;
            GetWindowThreadProcessId(h, out pid);
            if (dotnetPids.Contains(pid) || title.IndexOf("tModLoader", StringComparison.OrdinalIgnoreCase) >= 0 || title.IndexOf("Terraria", StringComparison.OrdinalIgnoreCase) >= 0) {
                VRECT r;
                GetWindowRect(h, out r);
                if ((r.Right - r.Left) >= 200 && (r.Bottom - r.Top) >= 100) {
                    VWinTarget wt = new VWinTarget();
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

[VerticalCrushTester]::SetProcessDPIAware() | Out-Null

$pids = New-Object 'System.Collections.Generic.HashSet[uint32]'
Get-CimInstance Win32_Process -Filter "Name='dotnet.exe'" | ForEach-Object {
    if ($_.CommandLine -match "tModLoader\.dll") {
        [void]$pids.Add([uint32]$_.ProcessId)
    }
}

$targets = [VerticalCrushTester]::FindTargets($pids)
if ($targets.Count -eq 0) {
    Log "[ERROR] Could not find a visible tModLoader window!" "Red"
    $script:logLines | Set-Content -Path $logPath -Encoding UTF8
    if (-not $AutoClose) { Read-Host "Press Enter to exit" }
    exit 1
}

$t = $targets[0]
$hwnd = $t.Hwnd
$origW = New-Object VRECT
$origC = New-Object VRECT
$origPt = New-Object VPOINT
[VerticalCrushTester]::GetWindowRect($hwnd, [ref]$origW) | Out-Null
[VerticalCrushTester]::GetClientRect($hwnd, [ref]$origC) | Out-Null
[VerticalCrushTester]::ClientToScreen($hwnd, [ref]$origPt) | Out-Null
$style = [VerticalCrushTester]::GetWindowLong($hwnd, -16)
$exStyle = [VerticalCrushTester]::GetWindowLong($hwnd, -20)

$ow = $origW.Right - $origW.Left
$oh = $origW.Bottom - $origW.Top
$centerY = $origW.Top + ($oh / 2.0)

Log "=== Found tModLoader Window ===" "Cyan"
Log ("HWND   : 0x{0:X} (PID={1})" -f $hwnd.ToInt64(), $t.Pid)
Log ("Title  : {0}" -f $t.Title)
Log ("Window : ({0},{1})-({2},{3}) Size={4}x{5}" -f $origW.Left, $origW.Top, $origW.Right, $origW.Bottom, $ow, $oh)
Log ("Client : {0}x{1} Origin=({2},{3})" -f $origC.Right, $origC.Bottom, $origPt.X, $origPt.Y)
Log ("Style  : 0x{0:X8}  ExStyle: 0x{1:X8}" -f $style, $exStyle)
Log ""
Log "Starting simultaneous top+bottom center squeeze in 2 seconds..." "Yellow"
Start-Sleep -Seconds 2

function Log-State([string]$label) {
    $wr = New-Object VRECT
    $cr = New-Object VRECT
    [VerticalCrushTester]::GetWindowRect($hwnd, [ref]$wr) | Out-Null
    [VerticalCrushTester]::GetClientRect($hwnd, [ref]$cr) | Out-Null
    Log ("  [{0}] Window=({1},{2})-({3},{4}) {5}x{6} | Client={7}x{8}" -f $label, $wr.Left, $wr.Top, $wr.Right, $wr.Bottom, ($wr.Right - $wr.Left), ($wr.Bottom - $wr.Top), $cr.Right, $cr.Bottom)
}

$flags = [VerticalCrushTester]::SWP_NOZORDER -bor [VerticalCrushTester]::SWP_NOACTIVATE

try {
    # --- TEST 1: SetWindowPos simultaneous top & bottom inward to center ---
    Log "=== TEST 1: SetWindowPos Top & Bottom -> Center (origH -> 100px) ===" "Green"
    $steps = 90
    $targetH = 100
    for ($i = 1; $i -le $steps; $i++) {
        $h = [int]($oh - (($oh - $targetH) * $i / $steps))
        $top = [int]($centerY - ($h / 2.0))
        [VerticalCrushTester]::SetWindowPos($hwnd, [IntPtr]::Zero, $origW.Left, $top, $ow, $h, $flags) | Out-Null
        if ($i -eq 30 -or $i -eq 60 -or $i -eq 90) {
            Log-State ("Step $i/90 requested H=$h")
        }
        Start-Sleep -Milliseconds 16
    }
    Start-Sleep -Milliseconds 1200
    Log-State "1.2s after TEST 1 stopped (check snap-back)"

    # Restore before Test 2
    [VerticalCrushTester]::SetWindowPos($hwnd, [IntPtr]::Zero, $origW.Left, $origW.Top, $ow, $oh, $flags) | Out-Null
    Start-Sleep -Milliseconds 700

    # --- TEST 2: SetWindowRgn simultaneous top & bottom inward to center ---
    Log ""
    Log "=== TEST 2: SetWindowRgn Top & Bottom -> Center (down to 80px horizontal slit) ===" "Green"
    $maxCutY = [int](($oh - 80) / 2)
    for ($i = 1; $i -le 90; $i++) {
        $cutY = [int]($maxCutY * $i / 90)
        $rgn = [VerticalCrushTester]::CreateRectRgn(0, $cutY, $ow, ($oh - $cutY))
        [VerticalCrushTester]::SetWindowRgn($hwnd, $rgn, $true) | Out-Null
        Start-Sleep -Milliseconds 16
    }
    Log ("  [TEST 2 Peak] Clipped region Y=[{0} .. {1}] visible height={2}px" -f $maxCutY, ($oh - $maxCutY), ($oh - 2 * $maxCutY))
    Start-Sleep -Milliseconds 1400

    # --- TEST 3: SetWindowRgn all 4 sides inward to center box (140x80) ---
    Log ""
    Log "=== TEST 3: SetWindowRgn All 4 Sides -> Center Box (140x80 around player!) ===" "Green"
    $maxCutX = [int](($ow - 140) / 2)
    for ($i = 1; $i -le 90; $i++) {
        $cutX = [int]($maxCutX * $i / 90)
        $cutY = [int]($maxCutY * $i / 90)
        $rgn = [VerticalCrushTester]::CreateRectRgn($cutX, $cutY, ($ow - $cutX), ($oh - $cutY))
        [VerticalCrushTester]::SetWindowRgn($hwnd, $rgn, $true) | Out-Null
        Start-Sleep -Milliseconds 16
    }
    Log ("  [TEST 3 Peak] Clipped center box={0}x{1}px" -f ($ow - 2 * $maxCutX), ($oh - 2 * $maxCutY))
    Start-Sleep -Milliseconds 1400
}
finally {
    Log ""
    Log "=== Restoring original tModLoader window ===" "Cyan"
    [VerticalCrushTester]::SetWindowRgn($hwnd, [IntPtr]::Zero, $true) | Out-Null
    [VerticalCrushTester]::SetWindowPos($hwnd, [IntPtr]::Zero, $origW.Left, $origW.Top, $ow, $oh, $flags) | Out-Null
    Start-Sleep -Milliseconds 300
    Log-State "Restored"
    $script:logLines | Set-Content -Path $logPath -Encoding UTF8
}

Log ""
Log ("Done! Log automatically saved to: " + $logPath) "Cyan"
if (-not $AutoClose) {
    Read-Host "Press Enter to close"
}
