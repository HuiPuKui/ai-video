using System.Collections.Concurrent;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Drawing.Text;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.Json;
using System.Windows.Forms;

namespace DesktopOverlay;

public class HeroModCalConfig
{
    public bool Calibrated { get; set; }
    public int GodmodeX { get; set; }
    public int GodmodeY { get; set; }
    public int TimeBtnX { get; set; }
    public int TimeBtnY { get; set; }
    public int DayBtnX { get; set; }
    public int DayBtnY { get; set; }

    // Client-origin-relative offsets so moving the Terraria window never invalidates calibration!
    public bool HasRelative { get; set; }
    public int RelGodmodeX { get; set; }
    public int RelGodmodeY { get; set; }
    public int RelTimeBtnX { get; set; }
    public int RelTimeBtnY { get; set; }
    public int RelDayBtnX { get; set; }
    public int RelDayBtnY { get; set; }
}

/// <summary>
/// Manages 100% REAL Windows OS gags for EP03 Skeletron Prime:
///   1. Zero-focus-steal WH_CBT (HCBT_CREATEWND) positioned real Win32 MessageBoxW cascade &amp; centered finale BONG!
///   2. Minimalist Win11 BSOD (#0078D7) real desktop wallpaper hijack (race-free async apply + TranscodedWallpaper-safe restore!)
///   3. 3-point client-relative HERO's Mod calibration &amp; cursor-pinned hidden click beneath PrimeVice's pincer!
/// </summary>
public sealed class PrimeDesktopGags : IDisposable
{
    // Shared cursor-freeze state so Beat 4 PrimeLaser beam NEVER snaps onto HERO buttons during hidden clicks!
    public static volatile bool HiddenClickActive;
    public static POINT HiddenClickFrozenCursor;

    private readonly string _sharedAssetDir;
    private readonly string _calPath;
    private readonly string _wallpaperBackupTxt;
    private readonly string _wallpaperHijackFlag;
    private readonly string _hijackWallpaperPath;

    private string _origWallpaperPath = "";
    private string _origWallpaperSafeCopy = "";
    private volatile bool _wallpaperHijacked;
    private long _wallpaperGen;
    private Task<bool>? _wallpaperRenderTask;
    private readonly object _wallpaperLock = new();
    private readonly ConcurrentBag<IntPtr> _popupHwnds = new();
    private long _popupGen;
    private int _activePopupCount;
    private int _userClosedPopupCount;
    private int _wave2UserClosedCount;
    private volatile bool _dodgeArmed;
    private int _dodgeDone;
    private int _dodgeTriggeredCount;
    private readonly object _slotLock = new();
    private readonly bool[] _gridSlotOccupied = new bool[9];
    private RECT _gridWorkRect;
    private int _gridPopW = 540;
    private int _gridPopH = 216;
    private readonly object _popupUiLock = new();
    private Thread? _popupUiThread;
    private Control? _popupUiInvoker;
    private readonly List<Form> _openPopupForms = new();
    private ManualResetEventSlim? _popupUiReady;
    private System.Diagnostics.Process? _cmdProc;
    private IntPtr _cmdHwnd = IntPtr.Zero;

    public static readonly (float fx, float fy)[] Grid3x3Slots =
    {
        (0.030f, 0.030f), (0.500f, 0.055f), (0.970f, 0.025f), // Top row (0, 1, 2)
        (0.045f, 0.485f), (0.500f, 0.465f), (0.955f, 0.500f), // Mid row (3, 4, 5)
        (0.030f, 0.955f), (0.500f, 0.930f), (0.970f, 0.960f)  // Bot row (6, 7, 8)
    };

    public HeroModCalConfig HeroCal { get; private set; } = new();
    public bool WallpaperHijacked => _wallpaperHijacked;
    public int ActiveErrorPopupCount => Volatile.Read(ref _activePopupCount);
    public int UserClosedPopupCount => Volatile.Read(ref _userClosedPopupCount);
    public int Wave2UserClosedCount => Volatile.Read(ref _wave2UserClosedCount);
    public bool DidWave2Dodge => Volatile.Read(ref _dodgeDone) != 0;
    public int ConsumeDodgeEvents() => Interlocked.Exchange(ref _dodgeTriggeredCount, 0);
    public void ResetUserClosedPopupCount()
    {
        Interlocked.Exchange(ref _userClosedPopupCount, 0);
        Interlocked.Exchange(ref _wave2UserClosedCount, 0);
    }

    public void ConfigurePopupGrid(RECT workR, int popW, int popH)
    {
        lock (_slotLock)
        {
            _gridWorkRect = workR;
            _gridPopW = popW;
            _gridPopH = popH;
            Array.Clear(_gridSlotOccupied, 0, _gridSlotOccupied.Length);
        }
        _dodgeArmed = false;
        Interlocked.Exchange(ref _dodgeDone, 0);
        Interlocked.Exchange(ref _dodgeTriggeredCount, 0);
        ResetUserClosedPopupCount();
    }

    public void ArmWave2Dodge()
    {
        Interlocked.Exchange(ref _wave2UserClosedCount, 0);
        Interlocked.Exchange(ref _dodgeDone, 0);
        _dodgeArmed = true;
    }

    private (int px, int py) GetGridSlotPixelPos(int slot)
    {
        slot = Math.Clamp(slot, 0, Grid3x3Slots.Length - 1);
        int availX = Math.Max(40, _gridWorkRect.Width - _gridPopW);
        int availY = Math.Max(40, _gridWorkRect.Height - _gridPopH);
        int px = _gridWorkRect.Left + (int)MathF.Round(availX * Grid3x3Slots[slot].fx);
        int py = _gridWorkRect.Top + (int)MathF.Round(availY * Grid3x3Slots[slot].fy);
        return (px, py);
    }

    private int ClaimGridSlot(int preferredSlot)
    {
        lock (_slotLock)
        {
            if (preferredSlot >= 0 && preferredSlot < 9 && !_gridSlotOccupied[preferredSlot])
            {
                _gridSlotOccupied[preferredSlot] = true;
                return preferredSlot;
            }
            for (int i = 0; i < 9; i++)
            {
                if (!_gridSlotOccupied[i])
                {
                    _gridSlotOccupied[i] = true;
                    return i;
                }
            }
            return -1;
        }
    }

    private bool TrySwapToAdjacentFreeSlot(ref int currentSlot, out int nx, out int ny)
    {
        nx = 0;
        ny = 0;
        lock (_slotLock)
        {
            int bestSlot = -1;
            int bestDist = int.MaxValue;
            int curR = currentSlot / 3;
            int curC = currentSlot % 3;
            for (int i = 0; i < 9; i++)
            {
                if (i == currentSlot || _gridSlotOccupied[i]) continue;
                int d = Math.Abs(i / 3 - curR) + Math.Abs(i % 3 - curC);
                if (d < bestDist)
                {
                    bestDist = d;
                    bestSlot = i;
                }
            }
            if (bestSlot < 0) return false;
            if (currentSlot >= 0 && currentSlot < 9)
                _gridSlotOccupied[currentSlot] = false;
            _gridSlotOccupied[bestSlot] = true;
            currentSlot = bestSlot;
            (nx, ny) = GetGridSlotPixelPos(bestSlot);
            return true;
        }
    }

    private void ReleaseGridSlot(int slot)
    {
        if (slot < 0 || slot >= 9) return;
        lock (_slotLock)
        {
            _gridSlotOccupied[slot] = false;
        }
    }

    public PrimeDesktopGags(string sharedAssetDir)
    {
        _sharedAssetDir = sharedAssetDir;
        _calPath = Path.Combine(AppContext.BaseDirectory, "prime_hero_cal.json");
        _wallpaperBackupTxt = Path.Combine(sharedAssetDir, "orig_wallpaper_backup.txt");
        _wallpaperHijackFlag = Path.Combine(sharedAssetDir, "prime_wallpaper_hijacked.flag");
        _hijackWallpaperPath = Path.Combine(sharedAssetDir, "prime_hijacked_wallpaper.png");

        CaptureOriginalWallpaper();
        LoadCalibration();
    }

    private void CaptureOriginalWallpaper()
    {
        try
        {
            Directory.CreateDirectory(_sharedAssetDir);
            string cur = Win32.GetCurrentWallpaperPath();
            bool wasHijacked = File.Exists(_wallpaperHijackFlag)
                || (!string.IsNullOrEmpty(cur) && File.Exists(_hijackWallpaperPath)
                    && string.Equals(Path.GetFullPath(cur), Path.GetFullPath(_hijackWallpaperPath), StringComparison.OrdinalIgnoreCase));

            if (wasHijacked && File.Exists(_wallpaperBackupTxt))
            {
                string saved = File.ReadAllText(_wallpaperBackupTxt).Trim();
                if (!string.IsNullOrEmpty(saved) && File.Exists(saved))
                {
                    _origWallpaperSafeCopy = saved;
                    _origWallpaperPath = saved;
                    Win32.SetWallpaperPath(saved);
                    try { File.Delete(_wallpaperHijackFlag); } catch { }
                    Console.WriteLine($"[RECOVER] Auto-restored original desktop wallpaper: {saved}");
                    return;
                }
            }

            if (!string.IsNullOrEmpty(cur) && File.Exists(cur))
            {
                _origWallpaperPath = cur;
                string ext = Path.GetExtension(cur);
                if (string.IsNullOrWhiteSpace(ext) || ext.Length > 6) ext = ".jpg";
                _origWallpaperSafeCopy = Path.Combine(_sharedAssetDir, "orig_wallpaper_safe_copy" + ext);
                File.Copy(cur, _origWallpaperSafeCopy, overwrite: true);

                bool isTranscoded = cur.IndexOf("TranscodedWallpaper", StringComparison.OrdinalIgnoreCase) >= 0;
                string restoreTarget = isTranscoded ? _origWallpaperSafeCopy : cur;
                File.WriteAllText(_wallpaperBackupTxt, restoreTarget);
            }
        }
        catch (Exception ex)
        {
            Console.WriteLine($"[WARN] CaptureOriginalWallpaper: {ex.Message}");
        }
    }

    public void LoadCalibration()
    {
        try
        {
            if (File.Exists(_calPath))
            {
                var loaded = JsonSerializer.Deserialize<HeroModCalConfig>(File.ReadAllText(_calPath));
                if (loaded != null)
                {
                    HeroCal = loaded;
                    Console.WriteLine($"[OK] Loaded prime_hero_cal.json (Calibrated={HeroCal.Calibrated}, Rel={HeroCal.HasRelative})");
                    return;
                }
            }
        }
        catch { }
        HeroCal = new HeroModCalConfig();
    }

    public void SaveCalibration()
    {
        try
        {
            File.WriteAllText(_calPath, JsonSerializer.Serialize(HeroCal, new JsonSerializerOptions { WriteIndented = true }));
        }
        catch { }
    }

    public POINT GetGodmodeScreen(POINT cliOrigin, RECT winR)
    {
        if (HeroCal.Calibrated)
        {
            if (HeroCal.HasRelative)
                return new POINT { X = cliOrigin.X + HeroCal.RelGodmodeX, Y = cliOrigin.Y + HeroCal.RelGodmodeY };
            return new POINT { X = HeroCal.GodmodeX, Y = HeroCal.GodmodeY };
        }
        return new POINT { X = winR.Left + winR.Width / 2, Y = winR.Bottom - 36 };
    }

    public POINT GetTimeBtnScreen(POINT cliOrigin, RECT winR)
    {
        if (HeroCal.Calibrated)
        {
            if (HeroCal.HasRelative)
                return new POINT { X = cliOrigin.X + HeroCal.RelTimeBtnX, Y = cliOrigin.Y + HeroCal.RelTimeBtnY };
            return new POINT { X = HeroCal.TimeBtnX, Y = HeroCal.TimeBtnY };
        }
        return new POINT { X = winR.Left + winR.Width / 2 - 44, Y = winR.Bottom - 36 };
    }

    public POINT GetDayBtnScreen(POINT cliOrigin, RECT winR)
    {
        if (HeroCal.Calibrated)
        {
            if (HeroCal.HasRelative)
                return new POINT { X = cliOrigin.X + HeroCal.RelDayBtnX, Y = cliOrigin.Y + HeroCal.RelDayBtnY };
            return new POINT { X = HeroCal.DayBtnX, Y = HeroCal.DayBtnY };
        }
        return new POINT { X = winR.Left + winR.Width / 2 - 44, Y = winR.Bottom - 96 };
    }

    private void EnsurePopupUiThread()
    {
        lock (_popupUiLock)
        {
            if (_popupUiThread != null && _popupUiThread.IsAlive && _popupUiInvoker != null && !_popupUiInvoker.IsDisposed)
                return;

            _popupUiReady = new ManualResetEventSlim(false);
            _popupUiThread = new Thread(() =>
            {
                try
                {
                    try { Application.SetUnhandledExceptionMode(UnhandledExceptionMode.CatchException); } catch { }
                    Application.ThreadException += (_, _) => { };
                    try { Application.EnableVisualStyles(); } catch { }
                    try { Application.SetCompatibleTextRenderingDefault(false); } catch { }
                    var invoker = new Control();
                    _ = invoker.Handle; // Force HWND creation on this STA UI thread
                    _popupUiInvoker = invoker;
                    _popupUiReady.Set();
                    Application.Run();
                }
                catch
                {
                    try { _popupUiReady?.Set(); } catch { }
                }
            })
            {
                IsBackground = true,
                Name = "PrimeWin11PopupUiLoop"
            };
            _popupUiThread.SetApartmentState(ApartmentState.STA);
            _popupUiThread.Start();
            _popupUiReady.Wait(2000);
        }
    }

    private static Bitmap RenderCrispErrorIcon(int sizePx)
    {
        var bmp = new Bitmap(sizePx, sizePx, PixelFormat.Format32bppArgb);
        using var g = Graphics.FromImage(bmp);
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.InterpolationMode = InterpolationMode.HighQualityBicubic;
        g.PixelOffsetMode = PixelOffsetMode.HighQuality;
        using var sysBmp = SystemIcons.Error.ToBitmap();
        g.DrawImage(sysBmp, new Rectangle(0, 0, sizePx, sizePx));
        return bmp;
    }

    public bool SpawnGridErrorPopup(int preferredSlot, string title, string body, bool isWave2, float fontSizePx = 34f, int iconSizePx = 54)
    {
        int slot = ClaimGridSlot(preferredSlot);
        if (slot < 0) return false;
        var (px, py) = GetGridSlotPixelPos(slot);
        SpawnRealErrorPopup(
            title,
            body,
            px,
            py,
            centerOnMonitor: false,
            monRect: _gridWorkRect,
            width: _gridPopW,
            height: _gridPopH,
            fontSizePx: fontSizePx,
            iconSizePx: iconSizePx,
            gridSlot: slot,
            isWave2: isWave2);
        return true;
    }

    public void SpawnDualButtonStingerPopup(string title, string body, string btn1Text, string btn2Text, RECT monRect)
    {
        SpawnRealErrorPopup(
            title,
            body,
            0,
            0,
            centerOnMonitor: true,
            monRect: monRect,
            width: 780,
            height: 295,
            fontSizePx: 38f,
            iconSizePx: 66,
            primaryBtnText: btn1Text,
            secondaryBtnText: btn2Text);
    }

    /// <summary>
    /// Spawns a 100% genuine, large, ultra-readable native Windows 11 Error Dialog Form on our dedicated STA UI thread!
    /// - Authentic Win11 FixedDialog title bar + real × button + native rounded Win11 button(s) + authentic Windows BONG!
    /// - Supports dynamic 3x3 zero-overlap slot ownership + click-intercepted 1-time dodge into an adjacent empty slot!
    /// </summary>
    public void SpawnRealErrorPopup(
        string title,
        string body,
        int screenX,
        int screenY,
        bool centerOnMonitor = false,
        RECT monRect = default,
        int width = 540,
        int height = 220,
        float fontSizePx = 34f,
        int iconSizePx = 54,
        int gridSlot = -1,
        bool isWave2 = false,
        string primaryBtnText = "确定",
        string? secondaryBtnText = null)
    {
        long gen = Interlocked.Read(ref _popupGen);
        EnsurePopupUiThread();
        var invoker = _popupUiInvoker;
        if (invoker == null || invoker.IsDisposed)
        {
            ReleaseGridSlot(gridSlot);
            return;
        }

        Interlocked.Increment(ref _activePopupCount);

        try
        {
            invoker.BeginInvoke(new Action(() =>
            {
                int mySlot = gridSlot;
                int closedFlag = 0;
                void MarkClosedOnce()
                {
                    if (Interlocked.Exchange(ref closedFlag, 1) == 0)
                    {
                        ReleaseGridSlot(mySlot);
                        mySlot = -1;
                        Interlocked.Decrement(ref _activePopupCount);
                    }
                }

                if (Interlocked.Read(ref _popupGen) != gen)
                {
                    MarkClosedOnce();
                    return;
                }

                try
                {
                    int footerH = 70;
                    int iconPadL = 22;
                    int textPadL = iconPadL + iconSizePx + 18;
                    int textPadR = 20;
                    int clientW = width - 16;
                    int availTextW = Math.Max(220, clientW - textPadL - textPadR);

                    var bodyFont = new Font("Microsoft YaHei", fontSizePx, FontStyle.Bold, GraphicsUnit.Pixel);
                    var btnFont = new Font("Microsoft YaHei", 20f, FontStyle.Bold, GraphicsUnit.Pixel);

                    Size textSz = TextRenderer.MeasureText(
                        body,
                        bodyFont,
                        new Size(availTextW, 0),
                        TextFormatFlags.WordBreak | TextFormatFlags.TextBoxControl);

                    int bodyAreaH = Math.Max(height - footerH - 36, Math.Max(iconSizePx + 40, textSz.Height + 44));
                    int clientH = bodyAreaH + footerH;

                    var form = new Form
                    {
                        AutoScaleMode = AutoScaleMode.None,
                        Text = title,
                        FormBorderStyle = FormBorderStyle.FixedDialog,
                        MaximizeBox = false,
                        MinimizeBox = false,
                        ShowIcon = false,
                        ShowInTaskbar = false,
                        TopMost = true,
                        StartPosition = FormStartPosition.Manual,
                        BackColor = Color.White,
                        ClientSize = new Size(clientW, clientH)
                    };

                    var iconBmp = RenderCrispErrorIcon(iconSizePx);
                    var picIcon = new PictureBox
                    {
                        Image = iconBmp,
                        SizeMode = PictureBoxSizeMode.StretchImage,
                        Size = new Size(iconSizePx, iconSizePx),
                        Location = new Point(iconPadL, Math.Max(16, (bodyAreaH - iconSizePx) / 2)),
                        BackColor = Color.White
                    };

                    var lblBody = new Label
                    {
                        Text = body,
                        Font = bodyFont,
                        ForeColor = Color.FromArgb(20, 20, 20),
                        BackColor = Color.White,
                        AutoSize = false,
                        Location = new Point(textPadL, 12),
                        Size = new Size(Math.Max(200, clientW - textPadL - textPadR), Math.Max(48, bodyAreaH - 24)),
                        TextAlign = ContentAlignment.MiddleLeft
                    };

                    var footer = new Panel
                    {
                        BackColor = Color.FromArgb(242, 242, 242),
                        Location = new Point(0, bodyAreaH),
                        Size = new Size(clientW, footerH)
                    };
                    footer.Paint += (_, pe) =>
                    {
                        using var pen = new Pen(Color.FromArgb(220, 220, 220), 1f);
                        pe.Graphics.DrawLine(pen, 0, 0, footer.Width, 0);
                    };

                    long lastDodgeTick = 0;
                    int btnW1 = Math.Max(124, primaryBtnText.Length * 22 + 44);
                    int rightEdge = clientW - 22;

                    Button? btnSec = null;
                    if (!string.IsNullOrEmpty(secondaryBtnText))
                    {
                        int btnW2 = Math.Max(148, secondaryBtnText.Length * 20 + 44);
                        btnSec = new Button
                        {
                            Text = secondaryBtnText,
                            Font = btnFont,
                            FlatStyle = FlatStyle.System,
                            Size = new Size(btnW2, 40),
                            Location = new Point(rightEdge - btnW2, (footerH - 40) / 2),
                            TabIndex = 1
                        };
                        btnSec.Click += (_, _) => form.Close();
                        footer.Controls.Add(btnSec);
                        rightEdge -= btnW2 + 14;
                    }

                    var btnOk = new Button
                    {
                        Text = primaryBtnText,
                        Font = btnFont,
                        FlatStyle = FlatStyle.System,
                        Size = new Size(btnW1, 40),
                        Location = new Point(rightEdge - btnW1, (footerH - 40) / 2),
                        TabIndex = 0
                    };

                    // Unified 1-time dodge helper: works on ANY popup (Wave 1 residual OR Wave 2) when clicking 确定 OR ×!
                    // Uses timestamp guard + Capture=false so the follow-up real click is NEVER swallowed!
                    bool TryDodgeOnce()
                    {
                        if (mySlot < 0 || !_dodgeArmed || Volatile.Read(ref _wave2UserClosedCount) < 2)
                            return false;
                        if (Interlocked.CompareExchange(ref _dodgeDone, 1, 0) != 0)
                            return false;

                        if (TrySwapToAdjacentFreeSlot(ref mySlot, out int nx, out int ny))
                        {
                            lastDodgeTick = Environment.TickCount64;
                            btnOk.Capture = false;
                            nx = Math.Clamp(nx, monRect.Left + 12, Math.Max(monRect.Left + 12, monRect.Right - form.Width - 12));
                            ny = Math.Clamp(ny, monRect.Top + 12, Math.Max(monRect.Top + 12, monRect.Bottom - form.Height - 12));
                            form.Text = "哈哈哈点不到 :)";
                            form.Location = new Point(nx, ny);
                            Win32.SetWindowPos(form.Handle, Win32.HWND_TOPMOST, nx, ny, form.Width, form.Height, Win32.SWP_SHOWWINDOW);
                            Win32.MessageBeep(Win32.MB_ICONERROR);
                            Interlocked.Increment(ref _dodgeTriggeredCount);
                            return true;
                        }

                        Interlocked.Exchange(ref _dodgeDone, 0);
                        return false;
                    }

                    btnOk.MouseDown += (_, me) =>
                    {
                        if (form.IsDisposed || form.Disposing) return;
                        if (me.Button != MouseButtons.Left) return;
                        TryDodgeOnce();
                    };

                    btnOk.Click += (_, _) =>
                    {
                        if (form.IsDisposed || form.Disposing) return;
                        if (lastDodgeTick != 0 && Environment.TickCount64 - lastDodgeTick < 220)
                            return;
                        try { form.Close(); } catch { }
                    };
                    footer.Controls.Add(btnOk);

                    form.FormClosing += (_, ce) =>
                    {
                        if (ce.CloseReason == CloseReason.UserClosing && Interlocked.Read(ref _popupGen) == gen)
                        {
                            if (TryDodgeOnce())
                                ce.Cancel = true;
                        }
                    };

                    form.Controls.Add(picIcon);
                    form.Controls.Add(lblBody);
                    form.Controls.Add(footer);
                    form.AcceptButton = btnOk;
                    form.CancelButton = btnOk;

                    int winW = form.Width;
                    int winH = form.Height;
                    int tx = screenX;
                    int ty = screenY;
                    if (centerOnMonitor && monRect.Width > 200)
                    {
                        tx = monRect.Left + (monRect.Width - winW) / 2;
                        ty = monRect.Top + (monRect.Height - winH) / 2;
                    }
                    else if (monRect.Width > 200)
                    {
                        tx = Math.Clamp(tx, monRect.Left + 12, Math.Max(monRect.Left + 12, monRect.Right - winW - 12));
                        ty = Math.Clamp(ty, monRect.Top + 12, Math.Max(monRect.Top + 12, monRect.Bottom - winH - 12));
                    }

                    form.Location = new Point(tx, ty);
                    _openPopupForms.Add(form);

                    form.Shown += (_, _) =>
                    {
                        try
                        {
                            _popupHwnds.Add(form.Handle);
                            Win32.MessageBeep(Win32.MB_ICONERROR);
                            Win32.SetWindowPos(form.Handle, Win32.HWND_TOPMOST, tx, ty, winW, winH, Win32.SWP_SHOWWINDOW);
                            Win32.ForceForegroundWindow(form.Handle);
                            Win32.BringWindowToTop(form.Handle);
                        }
                        catch { }
                    };

                    form.FormClosed += (_, _) =>
                    {
                        _openPopupForms.Remove(form);
                        try { iconBmp.Dispose(); } catch { }
                        try { bodyFont.Dispose(); } catch { }
                        try { btnFont.Dispose(); } catch { }
                        if (Interlocked.Read(ref _popupGen) == gen)
                        {
                            Interlocked.Increment(ref _userClosedPopupCount);
                            if (_dodgeArmed)
                                Interlocked.Increment(ref _wave2UserClosedCount);
                        }
                        MarkClosedOnce();
                    };

                    form.Show();
                }
                catch
                {
                    MarkClosedOnce();
                }
            }));
        }
        catch
        {
            ReleaseGridSlot(gridSlot);
            Interlocked.Decrement(ref _activePopupCount);
        }
    }

    /// <summary>
    /// Instant 0ms compiled classic black Windows Command Prompt mode (launched inside real conhost.exe with --cmd-takeover)!
    /// Positions &amp; promotes ITSELF to HWND_TOPMOST + foreground from inside its own process so it ALWAYS pops to the top layer!
    /// </summary>
    public static void RunCmdTakeoverMode(string[] args)
    {
        try
        {
            Win32.EnablePerMonitorDpi();
            Console.OutputEncoding = Encoding.UTF8;
            Console.Title = @"管理员: C:\Windows\System32\cmd.exe";
            Console.BackgroundColor = ConsoleColor.Black;
            Console.ForegroundColor = ConsoleColor.Gray;
            Console.CursorVisible = true;

            try
            {
                IntPtr hOut = Win32.GetStdHandle(-11);
                var font = new CONSOLE_FONT_INFOEX
                {
                    cbSize = (uint)Marshal.SizeOf<CONSOLE_FONT_INFOEX>(),
                    dwFontSizeY = 36,
                    FontFamily = 54,
                    FontWeight = 700,
                    FaceName = "NSimSun"
                };
                Win32.SetCurrentConsoleFontEx(hOut, false, ref font);
            }
            catch { }

            // Promote OUR OWN console HWND to topmost foreground so it NEVER hides behind tModLoader!
            try
            {
                IntPtr myCon = Win32.GetConsoleWindow();
                if (myCon != IntPtr.Zero)
                {
                    int idx = Array.FindIndex(args, a => a.Equals("--cmd-takeover", StringComparison.OrdinalIgnoreCase));
                    if (idx >= 0 && idx + 4 < args.Length
                        && int.TryParse(args[idx + 1], out int cx)
                        && int.TryParse(args[idx + 2], out int cy)
                        && int.TryParse(args[idx + 3], out int cw)
                        && int.TryParse(args[idx + 4], out int ch))
                    {
                        Win32.ForceForegroundWindow(myCon);
                        Win32.SetWindowPos(myCon, Win32.HWND_TOPMOST, cx, cy, cw, ch, Win32.SWP_SHOWWINDOW);
                        Win32.BringWindowToTop(myCon);
                    }
                    else
                    {
                        Win32.ForceForegroundWindow(myCon);
                        Win32.SetWindowPos(myCon, Win32.HWND_TOPMOST, 0, 0, 0, 0, Win32.SWP_NOMOVE | Win32.SWP_NOSIZE | Win32.SWP_SHOWWINDOW);
                    }
                }
            }
            catch { }

            Console.Clear();

            // Mobile-first 36px bold INSTANT lines (total 600ms pacing so ALL 4 lines stay cleanly readable for >=0.65s!)
            Console.ForegroundColor = ConsoleColor.White;
            Console.WriteLine("> 强行关闭无敌.exe");
            Thread.Sleep(200);
            Console.ForegroundColor = ConsoleColor.Red;
            Console.WriteLine("  [失败] 玩家太不要脸，拒绝访问！");
            Console.WriteLine();
            Thread.Sleep(240);
            Console.ForegroundColor = ConsoleColor.Yellow;
            Console.WriteLine("> 接管桌面壁纸 -> 强制蓝屏!!");
            Thread.Sleep(160);
            Console.ForegroundColor = ConsoleColor.Cyan;
            Console.WriteLine("  [OK] 电脑控制权已接管！");

            Thread.Sleep(30000);
        }
        catch { }
    }

    /// <summary>
    /// Launches an authentic classic black Windows Command Prompt (conhost.exe) running our compiled --cmd-takeover
    /// sequence with instant 0ms startup, huge crisp 36px font, self-promoted HWND_TOPMOST, and exact sync to BSOD swap!
    /// </summary>
    public void LaunchRealCmdTakeover(RECT monitorR, RECT winR)
    {
        CloseCmdTakeover();
        try
        {
            string exePath = Environment.ProcessPath ?? Path.Combine(AppContext.BaseDirectory, "DesktopOverlay.exe");
            int cmdW = Math.Clamp(monitorR.Width * 54 / 100, 820, 1080);
            int cmdH = Math.Clamp(monitorR.Height * 32 / 100, 310, 380);
            int cmdX = monitorR.Left + (monitorR.Width - cmdW) / 2;
            int cmdY = monitorR.Top + Math.Clamp((monitorR.Height - cmdH) / 2 - 40, 80, monitorR.Height - cmdH - 80);

            var before = Win32.SnapshotWindowsByClass("ConsoleWindowClass");
            var psi = new System.Diagnostics.ProcessStartInfo
            {
                FileName = "conhost.exe",
                Arguments = $"\"{exePath}\" --cmd-takeover {cmdX} {cmdY} {cmdW} {cmdH}",
                UseShellExecute = false
            };
            _cmdProc = System.Diagnostics.Process.Start(psi);

            Task.Run(async () =>
            {
                for (int i = 0; i < 45; i++)
                {
                    await Task.Delay(20);
                    IntPtr h = Win32.FindWindowByClassAndTitleContains("ConsoleWindowClass", "", before);
                    if (h != IntPtr.Zero)
                    {
                        _cmdHwnd = h;
                        Win32.ForceForegroundWindow(h);
                        Win32.SetWindowPos(h, Win32.HWND_TOPMOST, cmdX, cmdY, cmdW, cmdH, Win32.SWP_SHOWWINDOW);
                        break;
                    }
                }
            });
            Console.WriteLine("[CMD] 已瞬间弹出真实黑色命令行终端（最表层置顶），实时敲击夺权指令并改蓝屏壁纸！");
        }
        catch (Exception ex)
        {
            Console.WriteLine($"[WARN] LaunchRealCmdTakeover failed: {ex.Message}");
        }
    }

    public void CloseCmdTakeover()
    {
        try
        {
            if (_cmdHwnd != IntPtr.Zero && Win32.IsWindow(_cmdHwnd))
                Win32.PostMessage(_cmdHwnd, Win32.WM_CLOSE, IntPtr.Zero, IntPtr.Zero);
        }
        catch { }
        _cmdHwnd = IntPtr.Zero;

        try
        {
            if (_cmdProc != null && !_cmdProc.HasExited)
                _cmdProc.Kill(entireProcessTree: true);
        }
        catch { }
        _cmdProc = null;
    }

    public void SpawnCenteredFinalKickerPopup(string title, string body, RECT monRect)
    {
        SpawnRealErrorPopup(
            title,
            body,
            0,
            0,
            centerOnMonitor: true,
            monRect: monRect,
            width: 780,
            height: 295,
            fontSizePx: 48f,
            iconSizePx: 72);
    }

    /// <summary>
    /// Closes all currently open error popups in a snappy reverse cascade (newest -> oldest) over ~300ms
    /// so clearing a massive 20-popup chaotic flood looks crisp &amp; dramatic before slamming the windows back together!
    /// </summary>
    public void CloseAllErrorPopupsCascade(IntPtr refocusHwnd = default, int stepDelayMs = 15)
    {
        Interlocked.Increment(ref _popupGen);
        var invoker = _popupUiInvoker;
        if (invoker != null && !invoker.IsDisposed)
        {
            Task.Run(async () =>
            {
                Form[] snapshot = Array.Empty<Form>();
                try
                {
                    var tcs = new TaskCompletionSource<Form[]>();
                    invoker.BeginInvoke(new Action(() =>
                    {
                        var arr = _openPopupForms.ToArray();
                        Array.Reverse(arr);
                        tcs.TrySetResult(arr);
                    }));
                    snapshot = await tcs.Task;
                }
                catch { }

                foreach (var f in snapshot)
                {
                    try
                    {
                        invoker.BeginInvoke(new Action(() =>
                        {
                            try { if (!f.IsDisposed) f.Close(); } catch { }
                        }));
                    }
                    catch { }
                    if (stepDelayMs > 0) await Task.Delay(stepDelayMs);
                }

                if (refocusHwnd != IntPtr.Zero && Win32.IsWindow(refocusHwnd))
                {
                    await Task.Delay(40);
                    try { Win32.ForceForegroundWindow(refocusHwnd); } catch { }
                }
            });
        }
    }

    /// <summary>
    /// Drops all open 20 chaotic error popups from TopMost -> Normal background Z-order WITHOUT closing them!
    /// That lets the healing 60fps shards &amp; restored Terraria window merge &amp; slam RIGHT ON TOP OF all 20 popups!
    /// </summary>
    public void DemotePopupsToBackground(IntPtr tmlHwnd = default, IntPtr overlayHwnd = default)
    {
        var invoker = _popupUiInvoker;
        if (invoker != null && !invoker.IsDisposed)
        {
            try
            {
                invoker.BeginInvoke(new Action(() =>
                {
                    foreach (var f in _openPopupForms.ToArray())
                    {
                        try
                        {
                            if (f.IsDisposed || f.Disposing || !f.IsHandleCreated) continue;
                            // NEVER set f.TopMost = false on a live WinForms Form (WinForms recreates/touches child Button handles and can throw ObjectDisposedException!).
                            // Native Win32 SetWindowPos(HWND_NOTOPMOST) cleanly updates Z-order in 0ms with zero WinForms handle churn!
                            Win32.SetWindowPos(
                                f.Handle,
                                Win32.HWND_NOTOPMOST,
                                0, 0, 0, 0,
                                Win32.SWP_NOMOVE | Win32.SWP_NOSIZE | Win32.SWP_NOACTIVATE);
                        }
                        catch { }
                    }
                    if (tmlHwnd != IntPtr.Zero && Win32.IsWindow(tmlHwnd))
                    {
                        try
                        {
                            Win32.SetWindowPos(tmlHwnd, IntPtr.Zero, 0, 0, 0, 0, Win32.SWP_NOMOVE | Win32.SWP_NOSIZE | Win32.SWP_SHOWWINDOW);
                            Win32.ForceForegroundWindow(tmlHwnd);
                            Win32.BringWindowToTop(tmlHwnd);
                        }
                        catch { }
                    }
                    if (overlayHwnd != IntPtr.Zero && Win32.IsWindow(overlayHwnd))
                    {
                        try
                        {
                            Win32.SetWindowPos(overlayHwnd, Win32.HWND_TOPMOST, 0, 0, 0, 0, Win32.SWP_NOMOVE | Win32.SWP_NOSIZE | Win32.SWP_NOACTIVATE);
                        }
                        catch { }
                    }
                }));
            }
            catch { }
        }
    }

    public void CloseAllErrorPopups(IntPtr refocusHwnd = default)
    {
        Interlocked.Increment(ref _popupGen);

        var invoker = _popupUiInvoker;
        if (invoker != null && !invoker.IsDisposed)
        {
            try
            {
                invoker.BeginInvoke(new Action(() =>
                {
                    foreach (var f in _openPopupForms.ToArray())
                    {
                        try
                        {
                            if (!f.IsDisposed) f.Close();
                        }
                        catch { }
                    }
                    _openPopupForms.Clear();
                }));
            }
            catch { }
        }

        while (_popupHwnds.TryTake(out IntPtr h))
        {
            CloseDialogSafe(h);
        }

        uint myPid = Win32.GetCurrentProcessId();
        Win32.EnumWindows((h, _) =>
        {
            Win32.GetWindowThreadProcessId(h, out uint pid);
            if (pid != myPid) return true;
            var cls = new StringBuilder(64);
            Win32.GetClassName(h, cls, 64);
            if (cls.ToString() == "#32770")
                CloseDialogSafe(h);
            return true;
        }, IntPtr.Zero);

        if (refocusHwnd != IntPtr.Zero && Win32.IsWindow(refocusHwnd))
        {
            Task.Run(async () =>
            {
                await Task.Delay(90);
                try
                {
                    if (Win32.IsWindow(refocusHwnd))
                        Win32.ForceForegroundWindow(refocusHwnd);
                }
                catch { }
            });
        }
    }

    private static void CloseDialogSafe(IntPtr h)
    {
        try
        {
            if (h != IntPtr.Zero && Win32.IsWindow(h))
            {
                Win32.PostMessage(h, Win32.WM_COMMAND, new IntPtr(1), IntPtr.Zero);
                Win32.PostMessage(h, Win32.WM_CLOSE, IntPtr.Zero, IntPtr.Zero);
            }
        }
        catch { }
    }

    private int ReadPrimeHeadFrames()
    {
        try
        {
            string pMeta = Path.Combine(_sharedAssetDir, "prime_meta.txt");
            if (File.Exists(pMeta))
            {
                foreach (var line in File.ReadAllLines(pMeta))
                {
                    var parts = line.Split('=');
                    if (parts.Length == 2 && parts[0].Trim() == "headFrames"
                        && int.TryParse(parts[1].Trim(), out int val) && val > 0)
                        return val;
                }
            }
        }
        catch { }
        return 6;
    }

    public void PrepareBsodWallpaperAsync(RECT monitorR, RECT winR)
    {
        lock (_wallpaperLock)
        {
            if (_wallpaperRenderTask != null && !_wallpaperRenderTask.IsCompleted)
                return;

            _wallpaperRenderTask = Task.Run(() => RenderBsodWallpaperToDisk(monitorR, winR));
        }
    }

    public void ApplyPreparedWallpaperAsync(RECT monitorR, RECT winR)
    {
        long gen = Interlocked.Read(ref _wallpaperGen);
        Task.Run(async () =>
        {
            try
            {
                if (Interlocked.Read(ref _wallpaperGen) != gen) return;
                if (string.IsNullOrEmpty(_origWallpaperSafeCopy) || !File.Exists(_origWallpaperSafeCopy))
                    CaptureOriginalWallpaper();

                Task<bool>? renderTask;
                lock (_wallpaperLock)
                {
                    _wallpaperRenderTask ??= Task.Run(() => RenderBsodWallpaperToDisk(monitorR, winR));
                    renderTask = _wallpaperRenderTask;
                }

                bool built = await renderTask;
                if (Interlocked.Read(ref _wallpaperGen) != gen) return;
                if (!built || !File.Exists(_hijackWallpaperPath)) return;

                try { File.WriteAllText(_wallpaperHijackFlag, "1"); } catch { }
                bool ok = Win32.SetWallpaperPath(_hijackWallpaperPath);
                if (ok)
                {
                    _wallpaperHijacked = true;
                    // If Reset/Exit happened WHILE SetWallpaperPath was executing, immediately restore!
                    if (Interlocked.Read(ref _wallpaperGen) != gen)
                    {
                        RestoreOriginalWallpaper();
                        return;
                    }
                    Console.WriteLine("[WALLPAPER] 真实 Windows 11 桌面壁纸已被换成极简蓝屏 BSOD！(按 [Num .] 或退出自动 100% 还原)");
                }
            }
            catch (Exception ex)
            {
                Console.WriteLine($"[WARN] ApplyPreparedWallpaperAsync failed: {ex.Message}");
            }
        });
    }

    private bool RenderBsodWallpaperToDisk(RECT monitorR, RECT winR)
    {
        try
        {
            int w = Math.Max(1280, monitorR.Width);
            int h = Math.Max(720, monitorR.Height);

            using var bmp = new Bitmap(w, h, PixelFormat.Format32bppArgb);
            using var g = Graphics.FromImage(bmp);
            g.SmoothingMode = SmoothingMode.AntiAlias;
            g.TextRenderingHint = TextRenderingHint.ClearTypeGridFit;

            // Authentic minimalist Windows 11 BSOD blue (#0078D7)
            g.Clear(Color.FromArgb(0, 120, 215));

            int winLocalL = Math.Clamp(winR.Left - monitorR.Left, 60, w / 3);
            int winLocalT = Math.Clamp(winR.Top - monitorR.Top, 64, h / 3);
            int winLocalR = Math.Clamp(winR.Right - monitorR.Left, w * 2 / 3, w - 60);
            int rightMarginW = Math.Max(140, w - winLocalR);

            using var whiteBrush = new SolidBrush(Color.White);
            using var softWhiteBrush = new SolidBrush(Color.FromArgb(230, 242, 255));

            // 1. TOP BANNER — scale dynamically to fit cleanly above winLocalT without clipping on large windows!
            float maxBannerH = Math.Max(48f, winLocalT - 14f);
            float sadSize = Math.Clamp(Math.Min(h * 0.072f, maxBannerH * 0.80f), 38f, 84f);
            float headlineSize = Math.Clamp(Math.Min(w * 0.029f, maxBannerH * 0.56f), 28f, 56f);
            using var sadFont = new Font("Segoe UI Light", sadSize, FontStyle.Regular, GraphicsUnit.Pixel);
            using var headFont = new Font("Microsoft YaHei", headlineSize, FontStyle.Bold, GraphicsUnit.Pixel);

            string topText = "检测到玩家打不过开无敌";
            SizeF sadSz = g.MeasureString(":(", sadFont);
            SizeF headSz = g.MeasureString(topText, headFont);
            float totalTopW = sadSz.Width + 20f + headSz.Width;
            float topStartX = Math.Max(24f, (w - totalTopW) * 0.5f);
            float topY = Math.Max(4f, (winLocalT - sadSz.Height) * 0.42f);

            g.DrawString(":(", sadFont, whiteBrush, topStartX, topY);
            g.DrawString(topText, headFont, whiteBrush, topStartX + sadSz.Width + 20f, topY + (sadSz.Height - headSz.Height) * 0.52f);

            // 2. LEFT FLANK — measured wrapped layout so narrow margins (e.g. 1600x900 on 1080p) never overlap!
            float leftX = Math.Max(20f, winLocalL - Math.Min(winLocalL - 20f, 320f));
            float leftBlockW = Math.Max(110f, winLocalL - leftX - 16f);
            using var sideTitleFont = new Font("Microsoft YaHei", Math.Clamp(leftBlockW * 0.115f, 18f, 32f), FontStyle.Bold, GraphicsUnit.Pixel);
            using var sideBodyFont = new Font("Microsoft YaHei", Math.Clamp(leftBlockW * 0.082f, 15f, 23f), FontStyle.Regular, GraphicsUnit.Pixel);

            float leftY = h * 0.30f;
            string s1 = "已接管当前电脑";
            string s2 = "原因：\n开了无敌还想跑";
            string s3 = "0% 完成";
            SizeF sz1 = g.MeasureString(s1, sideTitleFont, (int)leftBlockW);
            SizeF sz2 = g.MeasureString(s2, sideBodyFont, (int)leftBlockW);
            g.DrawString(s1, sideTitleFont, whiteBrush, new RectangleF(leftX, leftY, leftBlockW, sz1.Height + 10f));
            float y2 = leftY + sz1.Height + 16f;
            g.DrawString(s2, sideBodyFont, softWhiteBrush, new RectangleF(leftX, y2, leftBlockW, sz2.Height + 10f));
            float y3 = y2 + sz2.Height + 20f;
            g.DrawString(s3, sideBodyFont, softWhiteBrush, new RectangleF(leftX, y3, leftBlockW, 48f));

            // 3. RIGHT FLANK — 1 crisp vanilla spiked skull cropped with exact headFrames!
            string primeHeadPath = Path.Combine(_sharedAssetDir, "prime_head.png");
            if (File.Exists(primeHeadPath))
            {
                using var headImg = Image.FromFile(primeHeadPath);
                int headFrames = ReadPrimeHeadFrames();
                int fh = Math.Max(1, headImg.Height / Math.Max(1, headFrames));
                int frameIdx = Math.Min(2, Math.Max(0, headFrames - 1));
                var spikedSrc = new Rectangle(0, fh * frameIdx, headImg.Width, fh);

                g.InterpolationMode = InterpolationMode.NearestNeighbor;
                g.PixelOffsetMode = PixelOffsetMode.Half;

                float targetSkullW = Math.Clamp(rightMarginW * 0.72f, 100f, 240f);
                float sc = targetSkullW / Math.Max(1, headImg.Width);
                int rw = (int)MathF.Round(headImg.Width * sc);
                int rh = (int)MathF.Round(fh * sc);
                int rx = Math.Clamp(winLocalR + 20, w - rw - 24, w - rw - 10);
                if (winLocalR + 20 + rw <= w - 10)
                    rx = winLocalR + 20;
                int ry = (int)(h * 0.31f);

                g.DrawImage(headImg, new Rectangle(rx, ry, rw, rh), spikedSrc, GraphicsUnit.Pixel);

                using var codeFont = new Font("Microsoft YaHei", Math.Clamp(rightMarginW * 0.075f, 15f, 20f), FontStyle.Regular, GraphicsUnit.Pixel);
                g.DrawString("终止代码：\n开无敌没用", codeFont, softWhiteBrush, rx, ry + rh + 20f);
            }

            Directory.CreateDirectory(_sharedAssetDir);
            bmp.Save(_hijackWallpaperPath, ImageFormat.Png);
            return true;
        }
        catch (Exception ex)
        {
            Console.WriteLine($"[WARN] RenderBsodWallpaperToDisk failed: {ex.Message}");
            return false;
        }
    }

    public void RestoreOriginalWallpaper()
    {
        Interlocked.Increment(ref _wallpaperGen);
        if (!_wallpaperHijacked && !File.Exists(_wallpaperHijackFlag)) return;

        string target = "";
        if (!string.IsNullOrEmpty(_origWallpaperPath)
            && _origWallpaperPath.IndexOf("TranscodedWallpaper", StringComparison.OrdinalIgnoreCase) < 0
            && File.Exists(_origWallpaperPath))
        {
            target = _origWallpaperPath;
        }
        else if (!string.IsNullOrEmpty(_origWallpaperSafeCopy) && File.Exists(_origWallpaperSafeCopy))
        {
            target = _origWallpaperSafeCopy;
        }

        if (!string.IsNullOrEmpty(target))
        {
            Win32.SetWallpaperPath(target);
            Console.WriteLine($"[WALLPAPER] 已 100% 还原原始桌面壁纸 ({Path.GetFileName(target)})。");
        }
        try { if (File.Exists(_wallpaperHijackFlag)) File.Delete(_wallpaperHijackFlag); } catch { }
        _wallpaperHijacked = false;
    }

    /// <summary>
    /// Performs a HEROsMod-safe real left-click at (screenX, screenY) while freezing Beat 4's PrimeLaser cursor tracking
    /// and re-pinning the cursor before mouse-down so nervous player mouse movement can never miss the HERO button!
    /// </summary>
    public static void PerformHiddenClickUnderClaw(IntPtr tmlHwnd, int screenX, int screenY)
    {
        Task.Run(async () =>
        {
            Win32.GetCursorPos(out POINT oldPos);
            HiddenClickFrozenCursor = oldPos;
            HiddenClickActive = true;
            try
            {
                Win32.SendMouseLeftUp();
                if (tmlHwnd != IntPtr.Zero && Win32.IsWindow(tmlHwnd))
                    Win32.ForceForegroundWindow(tmlHwnd);
                await Task.Delay(25);
                Win32.SetCursorPos(screenX, screenY);
                await Task.Delay(55); // >= 3 frames @ 60Hz for HEROsMod UIView.MouseInside hover detection
                Win32.SetCursorPos(screenX, screenY); // Re-pin in case user moved physical mouse during hover!
                Win32.SendMouseLeftDown();
                await Task.Delay(55);
                Win32.SendMouseLeftUp();
                await Task.Delay(55);
                Win32.SetCursorPos(oldPos.X, oldPos.Y);
            }
            catch { }
            finally
            {
                HiddenClickActive = false;
            }
        });
    }

    public void Dispose()
    {
        CloseCmdTakeover();
        CloseAllErrorPopups();
        RestoreOriginalWallpaper();
    }
}
