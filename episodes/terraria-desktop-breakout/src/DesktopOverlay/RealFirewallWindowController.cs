using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Text;
using System.Windows.Forms;

namespace DesktopOverlay;

/// <summary>
/// Manages a 100% REAL Windows 11 OS Window (HWND) dragged out by Wall of Flesh to block bullets:
///   1. Primary: Launches &amp; controls Microsoft's genuine built-in Windows Defender Firewall Control Panel window
///      (`control.exe /name Microsoft.WindowsFirewall`, `CabinetWClass`), resized cleanly and moved at 60fps via `SetWindowPos`.
///   2. Auto-Fallback (STILL a 100% real Win11 OS HWND, NEVER fake Raylib overlay drawing!): If Control Panel is blocked
///      by Group Policy or fails to appear within 2.4s, creates a genuine native WinForms `WS_OVERLAPPEDWINDOW` window
///      (`Windows Defender 防火墙`) with real Win11 titlebar, DWM shadow, and taskbar button.
/// </summary>
public sealed class RealFirewallWindowController : IDisposable
{
    private IntPtr _hwnd = IntPtr.Zero;
    private bool _launchedByUs;
    private bool _isFallbackForm;
    private RECT _origRect;
    private bool _hasOrigRect;
    private int _winW = 540;
    private int _winH = 540;

    private volatile bool _launching;
    private volatile bool _activeOnScreen;
    private float _curX;
    private float _curY;
    private float _recoilOffsetX;
    private float _recoilVelX;

    // Knock-away physics when Terraria window slams back right
    private bool _knockingAway;
    private float _knockVx;
    private float _knockVy;
    private float _knockTimer;

    // Fallback native OS Form thread (only spawned if control.exe fails)
    private Thread? _fallbackThread;
    private Form? _fallbackForm;
    private Label? _fallbackCounterLabel;

    public bool HasValidWindow => _hwnd != IntPtr.Zero && Win32.IsWindow(_hwnd);
    public bool IsActiveOnScreen => _activeOnScreen && HasValidWindow;
    public bool IsLaunching => _launching;
    public int Width => _winW;
    public int Height => _winH;
    public int InterceptCount { get; private set; }

    public RECT CurrentScreenRect
    {
        get
        {
            if (HasValidWindow && Win32.GetWindowRect(_hwnd, out RECT r) && r.Width >= 120)
                return r;
            return new RECT
            {
                Left = (int)MathF.Round(_curX),
                Top = (int)MathF.Round(_curY),
                Right = (int)MathF.Round(_curX) + _winW,
                Bottom = (int)MathF.Round(_curY) + _winH
            };
        }
    }

    /// <summary>
    /// Pre-opens the genuine Microsoft Windows Defender Firewall window (or attaches if already open)
    /// and parks it neatly off the left edge so Wall of Flesh can yank it out at 60fps with ZERO lag or focus flash!
    /// </summary>
    public void PrepareAsync(IntPtr tmlHwnd, RECT mon, RECT workR)
    {
        if (HasValidWindow)
        {
            ParkOffscreen(mon, workR);
            return;
        }
        if (_launching) return;

        _launching = true;
        _winW = Math.Clamp((int)(mon.Width * 0.28f), 460, 580);
        _winH = Math.Clamp((int)(workR.Height * 0.54f), 460, 600);

        Task.Run(() =>
        {
            try
            {
                // 1. Reuse an already-open real Windows Defender Firewall Control Panel window if present
                IntPtr existing = FindExistingFirewallWindow();
                if (existing != IntPtr.Zero)
                {
                    _hwnd = existing;
                    _launchedByUs = false;
                    _isFallbackForm = false;
                    if (Win32.GetWindowRect(_hwnd, out RECT er))
                    {
                        _origRect = er;
                        _hasOrigRect = true;
                    }
                    ParkOffscreen(mon, workR);
                    Console.WriteLine($"[FIREWALL] Attached to existing REAL Windows Firewall window (HWND=0x{_hwnd.ToInt64():X}).");
                    return;
                }

                // 2. Launch genuine built-in Microsoft Windows Defender Firewall Control Panel window!
                var before = Win32.SnapshotWindowsByClass("CabinetWClass");
                try
                {
                    Process.Start(new ProcessStartInfo
                    {
                        FileName = "control.exe",
                        Arguments = "/name Microsoft.WindowsFirewall",
                        UseShellExecute = true
                    });
                }
                catch (Exception ex)
                {
                    Console.WriteLine($"[FIREWALL] control.exe launch warning: {ex.Message}");
                }

                IntPtr found = IntPtr.Zero;
                var sw = Stopwatch.StartNew();
                while (sw.ElapsedMilliseconds < 2400)
                {
                    found = FindNewFirewallWindow(before);
                    if (found != IntPtr.Zero) break;
                    Thread.Sleep(60);
                }

                if (found != IntPtr.Zero)
                {
                    _hwnd = found;
                    _launchedByUs = true;
                    _isFallbackForm = false;
                    ParkOffscreen(mon, workR);
                    if (tmlHwnd != IntPtr.Zero && Win32.IsWindow(tmlHwnd))
                        Win32.ForceForegroundWindow(tmlHwnd);
                    Console.WriteLine($"[FIREWALL] Launched REAL Windows Defender Firewall Control Panel (HWND=0x{_hwnd.ToInt64():X}) and parked offscreen!");
                    return;
                }

                // 3. Fallback: STILL a 100% genuine native Win11 OS Form HWND (real Win11 titlebar, DWM shadow, taskbar entry)
                Console.WriteLine("[FIREWALL] control.exe did not appear in 2.4s -> creating native Win11 OS Firewall Form window.");
                CreateNativeFallbackWindow(mon, workR, tmlHwnd);
            }
            finally
            {
                _launching = false;
            }
        });
    }

    private static IntPtr FindExistingFirewallWindow()
    {
        IntPtr found = IntPtr.Zero;
        Win32.EnumWindows((h, _) =>
        {
            if (!Win32.IsWindowVisible(h)) return true;
            var cls = new StringBuilder(128);
            Win32.GetClassName(h, cls, 128);
            if (cls.ToString() != "CabinetWClass") return true;

            var sb = new StringBuilder(256);
            Win32.GetWindowText(h, sb, 256);
            string title = sb.ToString();
            if (title.IndexOf("防火墙", StringComparison.OrdinalIgnoreCase) >= 0
                || title.IndexOf("Firewall", StringComparison.OrdinalIgnoreCase) >= 0)
            {
                found = h;
                return false;
            }
            return true;
        }, IntPtr.Zero);
        return found;
    }

    private static IntPtr FindNewFirewallWindow(HashSet<IntPtr> beforeCabinet)
    {
        IntPtr byTitle = FindExistingFirewallWindow();
        if (byTitle != IntPtr.Zero) return byTitle;

        IntPtr anyNew = IntPtr.Zero;
        Win32.EnumWindows((h, _) =>
        {
            if (!Win32.IsWindowVisible(h)) return true;
            if (beforeCabinet.Contains(h)) return true;
            var cls = new StringBuilder(128);
            Win32.GetClassName(h, cls, 128);
            if (cls.ToString() != "CabinetWClass") return true;
            if (!Win32.GetWindowRect(h, out RECT r) || r.Width < 180 || r.Height < 140) return true;
            anyNew = h;
            return false;
        }, IntPtr.Zero);
        return anyNew;
    }

    private void CreateNativeFallbackWindow(RECT mon, RECT workR, IntPtr tmlHwnd)
    {
        var ready = new ManualResetEventSlim(false);
        _fallbackThread = new Thread(() =>
        {
            Application.SetHighDpiMode(HighDpiMode.PerMonitorV2);
            var form = new Form
            {
                Text = "Windows Defender 防火墙",
                StartPosition = FormStartPosition.Manual,
                Location = new Point(mon.Left - _winW - 40, workR.Top + 160),
                Size = new Size(_winW, _winH),
                BackColor = Color.White,
                FormBorderStyle = FormBorderStyle.Sizable,
                ShowInTaskbar = true
            };

            var header = new Panel { Dock = DockStyle.Top, Height = 96, BackColor = Color.FromArgb(0, 103, 192) };
            var titleLbl = new Label
            {
                Text = "Windows Defender 防火墙",
                ForeColor = Color.White,
                Font = new Font("Microsoft YaHei UI", 18f, FontStyle.Bold),
                AutoSize = false,
                Dock = DockStyle.Fill,
                TextAlign = ContentAlignment.MiddleCenter
            };
            header.Controls.Add(titleLbl);

            var shieldBox = new Panel { Dock = DockStyle.Fill, BackColor = Color.White };
            shieldBox.Paint += (_, e) =>
            {
                e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
                int cx = shieldBox.Width / 2;
                int cy = shieldBox.Height / 2 - 42;
                Point[] shieldPts =
                {
                    new(cx, cy - 84),
                    new(cx + 72, cy - 56),
                    new(cx + 62, cy + 28),
                    new(cx, cy + 82),
                    new(cx - 62, cy + 28),
                    new(cx - 72, cy - 56)
                };
                using var fillL = new SolidBrush(Color.FromArgb(0, 120, 215));
                using var fillR = new SolidBrush(Color.FromArgb(16, 137, 62));
                using var pen = new Pen(Color.FromArgb(0, 78, 152), 5f);
                e.Graphics.FillPolygon(fillL, shieldPts);
                using var clipR = new Region(new Rectangle(cx, cy - 90, 90, 190));
                e.Graphics.SetClip(clipR, CombineMode.Replace);
                e.Graphics.FillPolygon(fillR, shieldPts);
                e.Graphics.ResetClip();
                e.Graphics.DrawPolygon(pen, shieldPts);

                using var checkPen = new Pen(Color.White, 11f) { StartCap = LineCap.Round, EndCap = LineCap.Round, LineJoin = LineJoin.Round };
                e.Graphics.DrawLines(checkPen, new[] { new Point(cx - 28, cy + 2), new Point(cx - 6, cy + 24), new Point(cx + 34, cy - 22) });
            };

            var statusLbl = new Label
            {
                Text = "防火墙状态：已开启（正在保护桌面）",
                ForeColor = Color.FromArgb(16, 124, 16),
                Font = new Font("Microsoft YaHei UI", 14f, FontStyle.Bold),
                Dock = DockStyle.Bottom,
                Height = 46,
                TextAlign = ContentAlignment.MiddleCenter
            };
            var counterLbl = new Label
            {
                Text = "已拦截威胁：0",
                ForeColor = Color.FromArgb(20, 30, 48),
                Font = new Font("Microsoft YaHei UI", 16f, FontStyle.Bold),
                Dock = DockStyle.Bottom,
                Height = 52,
                TextAlign = ContentAlignment.MiddleCenter
            };
            _fallbackCounterLabel = counterLbl;

            form.Controls.Add(shieldBox);
            form.Controls.Add(statusLbl);
            form.Controls.Add(counterLbl);
            form.Controls.Add(header);

            form.Shown += (_, _) =>
            {
                _hwnd = form.Handle;
                _launchedByUs = true;
                _isFallbackForm = true;
                _fallbackForm = form;
                ready.Set();
            };

            Application.Run(form);
        });
        _fallbackThread.SetApartmentState(ApartmentState.STA);
        _fallbackThread.IsBackground = true;
        _fallbackThread.Start();

        ready.Wait(1500);
        if (HasValidWindow)
        {
            ParkOffscreen(mon, workR);
            if (tmlHwnd != IntPtr.Zero && Win32.IsWindow(tmlHwnd))
                Win32.ForceForegroundWindow(tmlHwnd);
        }
    }

    public void ParkOffscreen(RECT mon, RECT workR)
    {
        _activeOnScreen = false;
        _knockingAway = false;
        InterceptCount = 0;
        _recoilOffsetX = 0f;
        _recoilVelX = 0f;
        _curX = mon.Left - _winW - 40;
        _curY = workR.Top + Math.Max(40, (workR.Height - _winH) / 2);

        if (!HasValidWindow) return;
        // Hide cleanly while parked so the real Firewall window NEVER flashes or pops up prematurely before Beat 3!
        Win32.ShowWindow(_hwnd, Win32.SW_HIDE);
        Win32.SetWindowPos(_hwnd, IntPtr.Zero, (int)_curX, (int)_curY, _winW, _winH,
            Win32.SWP_NOZORDER | Win32.SWP_NOACTIVATE);
    }

    public void BeginDeploy(RECT mon, RECT workR)
    {
        _knockingAway = false;
        InterceptCount = 0;
        _recoilOffsetX = 0f;
        _recoilVelX = 0f;
        _curX = mon.Left - _winW - 20;
        _curY = workR.Top + Math.Max(40, (workR.Height - _winH) / 2);
        _activeOnScreen = true;
        if (HasValidWindow)
        {
            // Size once on deploy so 60fps movement uses SWP_NOSIZE (zero WM_SIZE repaint flicker!)
            Win32.SetWindowPos(_hwnd, IntPtr.Zero, (int)_curX, (int)_curY, _winW, _winH,
                Win32.SWP_NOZORDER | Win32.SWP_NOACTIVATE);
            Win32.ShowWindow(_hwnd, Win32.SW_SHOWNOACTIVATE);
        }
        UpdateFallbackCounter();
    }

    public void UpdatePosition(float targetX, float targetY, float dt, IntPtr overlayHwnd)
    {
        if (!HasValidWindow || !_activeOnScreen) return;

        if (_knockingAway)
        {
            _knockTimer += dt;
            _knockVy += 1950f * dt;
            _curX += _knockVx * dt;
            _curY += _knockVy * dt;
            Win32.SetWindowPos(_hwnd, overlayHwnd, (int)MathF.Round(_curX), (int)MathF.Round(_curY), 0, 0,
                Win32.SWP_NOSIZE | Win32.SWP_NOACTIVATE | Win32.SWP_SHOWWINDOW);
            if (_knockTimer >= 1.35f)
            {
                _knockingAway = false;
                _activeOnScreen = false;
                Win32.ShowWindow(_hwnd, Win32.SW_HIDE);
            }
            return;
        }

        // Spring recoil physics when lasers hit the real Firewall window!
        float spring = -_recoilOffsetX * 320f;
        float damp = -_recoilVelX * 24f;
        _recoilVelX += (spring + damp) * dt;
        _recoilOffsetX = Math.Clamp(_recoilOffsetX + _recoilVelX * dt, -26f, 26f);

        _curX = targetX;
        _curY = targetY;

        int drawX = (int)MathF.Round(_curX + _recoilOffsetX);
        int drawY = (int)MathF.Round(_curY);
        // Place directly below the transparent topmost Raylib overlay with SWP_NOSIZE -> silky 60fps glide, ZERO repaint flicker!
        IntPtr insertAfter = (overlayHwnd != IntPtr.Zero && Win32.IsWindow(overlayHwnd)) ? overlayHwnd : IntPtr.Zero;
        uint flags = insertAfter != IntPtr.Zero
            ? (Win32.SWP_NOSIZE | Win32.SWP_NOACTIVATE | Win32.SWP_SHOWWINDOW)
            : (Win32.SWP_NOSIZE | Win32.SWP_NOZORDER | Win32.SWP_NOACTIVATE | Win32.SWP_SHOWWINDOW);
        Win32.SetWindowPos(_hwnd, insertAfter, drawX, drawY, 0, 0, flags);
    }

    public void OnBulletBlocked()
    {
        InterceptCount++;
        _recoilOffsetX = Math.Max(-22f, _recoilOffsetX - 11f);
        _recoilVelX -= 190f;
        UpdateFallbackCounter();
    }

    public void KnockAway(float vx, float vy)
    {
        if (!IsActiveOnScreen) return;
        _knockingAway = true;
        _knockVx = vx;
        _knockVy = vy;
        _knockTimer = 0f;
    }

    private void UpdateFallbackCounter()
    {
        if (!_isFallbackForm || _fallbackForm == null || _fallbackCounterLabel == null) return;
        try
        {
            if (!_fallbackForm.IsDisposed && _fallbackForm.IsHandleCreated)
            {
                int count = InterceptCount;
                _fallbackForm.BeginInvoke(() =>
                {
                    if (_fallbackCounterLabel != null && !_fallbackCounterLabel.IsDisposed)
                        _fallbackCounterLabel.Text = $"已拦截威胁：×{count}";
                });
            }
        }
        catch { }
    }

    public void ResetAndClose(RECT mon, RECT workR)
    {
        _activeOnScreen = false;
        _knockingAway = false;
        InterceptCount = 0;

        if (!HasValidWindow) return;

        if (_isFallbackForm && _fallbackForm != null)
        {
            try
            {
                if (!_fallbackForm.IsDisposed && _fallbackForm.IsHandleCreated)
                    _fallbackForm.BeginInvoke(() => { try { _fallbackForm.Close(); } catch { } });
            }
            catch { }
            _hwnd = IntPtr.Zero;
            _fallbackForm = null;
            return;
        }

        if (_launchedByUs)
        {
            try { Win32.PostMessage(_hwnd, Win32.WM_CLOSE, IntPtr.Zero, IntPtr.Zero); } catch { }
            _hwnd = IntPtr.Zero;
            _launchedByUs = false;
        }
        else if (_hasOrigRect)
        {
            Win32.SetWindowPos(_hwnd, IntPtr.Zero, _origRect.Left, _origRect.Top, _origRect.Width, _origRect.Height,
                Win32.SWP_NOZORDER | Win32.SWP_NOACTIVATE | Win32.SWP_SHOWWINDOW);
        }
        else
        {
            ParkOffscreen(mon, workR);
        }
    }

    public void Dispose()
    {
        ResetAndClose(default, default);
    }
}
