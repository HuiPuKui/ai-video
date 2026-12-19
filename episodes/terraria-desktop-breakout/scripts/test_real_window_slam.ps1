$ErrorActionPreference = "Stop"
$logPath = Join-Path $PSScriptRoot "last_slam_log.txt"

Add-Type -TypeDefinition @'
using System;
using System.Text;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Threading;

public struct SRECT { public int Left, Top, Right, Bottom; }

public class SWinTarget {
    public IntPtr Hwnd;
    public uint Pid;
    public string Title;
    public string ClassName;
}

public static class RealWindowSlam {
    public delegate bool EnumWindowsProc(IntPtr hWnd, IntPtr lParam);

    [DllImport("user32.dll")] public static extern bool EnumWindows(EnumWindowsProc lpEnumFunc, IntPtr lParam);
    [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr hWnd);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetWindowText(IntPtr hWnd, StringBuilder lpString, int nMaxCount);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)] public static extern int GetClassName(IntPtr hWnd, StringBuilder lpClassName, int nMaxCount);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint lpdwProcessId);
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr hWnd, out SRECT lpRect);
    [DllImport("user32.dll")] public static extern bool GetClientRect(IntPtr hWnd, out SRECT lpRect);
    [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr hWnd, IntPtr hWndInsertAfter, int X, int Y, int cx, int cy, uint uFlags);
    [DllImport("user32.dll")] public static extern short GetAsyncKeyState(int vKey);
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
    [DllImport("winmm.dll")] public static extern uint timeBeginPeriod(uint uMilliseconds);
    [DllImport("winmm.dll")] public static extern uint timeEndPeriod(uint uMilliseconds);

    public const uint SWP_NOZORDER = 0x0004;
    public const uint SWP_NOACTIVATE = 0x0010;

    public static List<SWinTarget> FindTargets(HashSet<uint> dotnetPids) {
        List<SWinTarget> list = new List<SWinTarget>();
        EnumWindows(delegate(IntPtr h, IntPtr l) {
            if (!IsWindowVisible(h)) return true;
            StringBuilder sb = new StringBuilder(256);
            GetWindowText(h, sb, 256);
            string title = sb.ToString();
            uint pid;
            GetWindowThreadProcessId(h, out pid);
            // STRICTLY match ONLY the exact tModLoader dotnet.exe PID (never IDE/browser/console windows!)
            if (dotnetPids.Contains(pid)) {
                StringBuilder cls = new StringBuilder(128);
                GetClassName(h, cls, 128);
                string className = cls.ToString();
                if (className == "ConsoleWindowClass" || className == "CASCADIA_HOSTING_WINDOW_CLASS") return true;
                SRECT r;
                GetWindowRect(h, out r);
                if ((r.Right - r.Left) >= 200 && (r.Bottom - r.Top) >= 30) {
                    SWinTarget wt = new SWinTarget();
                    wt.Hwnd = h;
                    wt.Pid = pid;
                    wt.Title = title;
                    wt.ClassName = className;
                    list.Add(wt);
                }
            }
            return true;
        }, IntPtr.Zero);
        return list;
    }

    public static bool IsKeyPressedEdge(int vk, ref bool prevDown) {
        bool down = (GetAsyncKeyState(vk) & 0x8000) != 0;
        bool edge = down && !prevDown;
        prevDown = down;
        return edge;
    }

    // Smooth, crisp vertical animation centered at centerY
    public static void AnimateHeight(IntPtr hwnd, int x, double centerY, int width, int fromH, int toH, int durationMs, bool easeIn) {
        uint flags = SWP_NOZORDER | SWP_NOACTIVATE;
        Stopwatch sw = Stopwatch.StartNew();
        while (true) {
            double t = sw.Elapsed.TotalMilliseconds / durationMs;
            if (t > 1.0) t = 1.0;
            double k = easeIn ? (t * t * t) : (1.0 - Math.Pow(1.0 - t, 3.0));
            int h = (int)Math.Round(fromH + (toH - fromH) * k);
            int top = (int)Math.Round(centerY - h / 2.0);
            SetWindowPos(hwnd, IntPtr.Zero, x, top, width, h, flags);
            if (t >= 1.0) break;
            Thread.Sleep(4);
        }
    }
}
'@

[RealWindowSlam]::SetProcessDPIAware() | Out-Null
[RealWindowSlam]::timeBeginPeriod(1) | Out-Null

$log = New-Object System.Collections.Generic.List[string]
function Log([string]$s, [string]$c = "White") {
    Write-Host $s -ForegroundColor $c
    $log.Add($s)
}

$pids = New-Object 'System.Collections.Generic.HashSet[uint32]'
Get-CimInstance Win32_Process -Filter "Name='dotnet.exe'" | ForEach-Object {
    if ($_.CommandLine -match "tModLoader\.dll") {
        [void]$pids.Add([uint32]$_.ProcessId)
    }
}

$targets = [RealWindowSlam]::FindTargets($pids)
if ($targets.Count -eq 0) {
    Log "[ERROR] Could not find a visible tModLoader window!" "Red"
    $log | Set-Content -Path $logPath -Encoding UTF8
    Read-Host "Press Enter to exit"
    exit 1
}

$t = $targets[0]
$hwnd = $t.Hwnd
$origW = New-Object SRECT
$origC = New-Object SRECT
[RealWindowSlam]::GetWindowRect($hwnd, [ref]$origW) | Out-Null
[RealWindowSlam]::GetClientRect($hwnd, [ref]$origC) | Out-Null

$ox = $origW.Left
$oy = $origW.Top
$ow = $origW.Right - $origW.Left
$oh = $origW.Bottom - $origW.Top
$centerY = $oy + ($oh / 2.0)
$chromeH = $oh - $origC.Bottom
$minTargetH = [Math]::Max(65, $chromeH + 30)   # ~69px window -> ~30px pure client height

$flags = [RealWindowSlam]::SWP_NOZORDER -bor [RealWindowSlam]::SWP_NOACTIVATE
$locked = $false
$lockedH = $oh
$currentH = $oh
$snapBackCount = 0

function Report-Size([string]$tag) {
    $wr = New-Object SRECT
    $cr = New-Object SRECT
    [RealWindowSlam]::GetWindowRect($hwnd, [ref]$wr) | Out-Null
    [RealWindowSlam]::GetClientRect($hwnd, [ref]$cr) | Out-Null
    Log ("  [{0}] Window={1}x{2} (Top={3}) | Client={4}x{5}" -f $tag, ($wr.Right - $wr.Left), ($wr.Bottom - $wr.Top), $wr.Top, $cr.Right, $cr.Bottom) "Gray"
}

Log "=== Real Native Window Squeeze Controller (Zero Clipping / Zero Snap-Back) ===" "Cyan"
Log ("Target : HWND=0x{0:X} PID={1} Class={2} Title={3}" -f $hwnd.ToInt64(), $t.Pid, $t.ClassName, $t.Title)
Log ("Origin : Pos=({0},{1}) Window={2}x{3} Client={4}x{5} (ChromeH={6}px)" -f $ox, $oy, $ow, $oh, $origC.Right, $origC.Bottom, $chromeH)
Log ""
Log "Global Hotkeys (you can click INSIDE Terraria and play while pressing these!):" "Yellow"
Log "  [F2]  Fast SLAM to flat (0.18s -> ~70px) & LOCK (will NOT auto-restore)" "Green"
Log "  [F3]  Fast 3-HIT HYDRAULIC CRUSH (55% -> 24% -> ~70px) & LOCK" "Green"
Log "  [F4]  Fast RESTORE to original size (0.20s)" "Cyan"
Log "  [F5]  Quick Demo: Fast Slam -> Hold 0.8s -> Fast Restore" "Magenta"
Log "  [F6]  Restore window & Exit" "Red"
Log ""

$pF2 = $false; $pF3 = $false; $pF4 = $false; $pF5 = $false; $pF6 = $false

try {
    while ($true) {
        # F2 = 0x71: Fast single slam & lock
        if ([RealWindowSlam]::IsKeyPressedEdge(0x71, [ref]$pF2)) {
            Log "[F2] Fast Slam -> LOCKED!" "Green"
            [RealWindowSlam]::AnimateHeight($hwnd, $ox, $centerY, $ow, $currentH, $minTargetH, 180, $true)
            $currentH = $minTargetH
            $lockedH = $minTargetH
            $locked = $true
            Report-Size "Slammed & Locked"
        }

        # F3 = 0x72: 3-Hit hydraulic crush & lock
        if ([RealWindowSlam]::IsKeyPressedEdge(0x72, [ref]$pF3)) {
            Log "[F3] 3-Hit Hydraulic Crush -> LOCKED!" "Green"
            $h1 = [int]($oh * 0.55)
            $h2 = [int]($oh * 0.24)
            $h3 = $minTargetH

            [RealWindowSlam]::AnimateHeight($hwnd, $ox, $centerY, $ow, $currentH, $h1, 150, $true)
            $currentH = $h1; $lockedH = $h1; $locked = $true
            Report-Size "Hit 1"
            [System.Threading.Thread]::Sleep(380)

            [RealWindowSlam]::AnimateHeight($hwnd, $ox, $centerY, $ow, $currentH, $h2, 140, $true)
            $currentH = $h2; $lockedH = $h2
            Report-Size "Hit 2"
            [System.Threading.Thread]::Sleep(380)

            [RealWindowSlam]::AnimateHeight($hwnd, $ox, $centerY, $ow, $currentH, $h3, 130, $true)
            $currentH = $h3; $lockedH = $h3
            Report-Size "Hit 3 (LOCKED)"
        }

        # F4 = 0x73: Fast restore
        if ([RealWindowSlam]::IsKeyPressedEdge(0x73, [ref]$pF4)) {
            Log "[F4] Fast Restore!" "Cyan"
            $locked = $false
            [RealWindowSlam]::AnimateHeight($hwnd, $ox, $centerY, $ow, $currentH, $oh, 200, $false)
            $currentH = $oh
            $lockedH = $oh
            Report-Size "Restored"
        }

        # F5 = 0x74: Fast Slam -> Hold 0.8s -> Fast Restore
        if ([RealWindowSlam]::IsKeyPressedEdge(0x74, [ref]$pF5)) {
            Log "[F5] Fast Slam -> Hold 0.8s -> Fast Restore" "Magenta"
            [RealWindowSlam]::AnimateHeight($hwnd, $ox, $centerY, $ow, $currentH, $minTargetH, 180, $true)
            $currentH = $minTargetH
            $lockedH = $minTargetH
            $locked = $true
            Report-Size "Slammed"

            # Hold for 800ms while actively preventing any snap-back
            $holdSw = [System.Diagnostics.Stopwatch]::StartNew()
            while ($holdSw.ElapsedMilliseconds -lt 800) {
                $curR = New-Object SRECT
                [RealWindowSlam]::GetWindowRect($hwnd, [ref]$curR) | Out-Null
                if ([Math]::Abs(($curR.Bottom - $curR.Top) - $lockedH) -gt 4) {
                    $snapBackCount++
                    $top = [int][Math]::Round($centerY - $lockedH / 2.0)
                    [RealWindowSlam]::SetWindowPos($hwnd, [IntPtr]::Zero, $ox, $top, $ow, $lockedH, $flags) | Out-Null
                }
                [System.Threading.Thread]::Sleep(8)
            }

            $locked = $false
            [RealWindowSlam]::AnimateHeight($hwnd, $ox, $centerY, $ow, $currentH, $oh, 200, $false)
            $currentH = $oh
            Report-Size "Restored"
        }

        # F6 = 0x75: Restore & Exit
        if ([RealWindowSlam]::IsKeyPressedEdge(0x75, [ref]$pF6)) {
            Log "[F6] Exiting & Restoring..." "Red"
            break
        }

        # Anti-snapback guard while locked (even if user clicks inside Terraria!)
        if ($locked) {
            $curR = New-Object SRECT
            [RealWindowSlam]::GetWindowRect($hwnd, [ref]$curR) | Out-Null
            $curW = $curR.Right - $curR.Left
            $curH = $curR.Bottom - $curR.Top
            if ([Math]::Abs($curH - $lockedH) -gt 4 -or [Math]::Abs($curW - $ow) -gt 4) {
                $snapBackCount++
                $top = [int][Math]::Round($centerY - $lockedH / 2.0)
                [RealWindowSlam]::SetWindowPos($hwnd, [IntPtr]::Zero, $ox, $top, $ow, $lockedH, $flags) | Out-Null
                if ($snapBackCount -le 5) {
                    Log ("  [Guard] Blocked Terraria snap-back attempt #{0} (tried {1}x{2} -> pinned back to {3}x{4})" -f $snapBackCount, $curW, $curH, $ow, $lockedH) "Yellow"
                }
            }
        }

        [System.Threading.Thread]::Sleep(8)
    }
}
finally {
    [RealWindowSlam]::SetWindowPos($hwnd, [IntPtr]::Zero, $ox, $oy, $ow, $oh, $flags) | Out-Null
    [RealWindowSlam]::timeEndPeriod(1) | Out-Null
    Log ("Final snap-back blocks: {0}" -f $snapBackCount) "Cyan"
    $log | Set-Content -Path $logPath -Encoding UTF8
}
