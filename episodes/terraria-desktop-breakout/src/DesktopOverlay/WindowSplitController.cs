using System.Drawing;
using System.Drawing.Imaging;
using System.Numerics;
using System.Runtime.InteropServices;
using Raylib_cs;
using Color = Raylib_cs.Color;
using RlImage = Raylib_cs.Image;
using RlPixelFormat = Raylib_cs.PixelFormat;

namespace DesktopOverlay;

/// <summary>
/// Diagonal-sliced, live-animated, 2D rigid-body physics window splitter for EP03 Skeletron Prime!
/// - Preserves 100% exact 1:1 original window resolution &amp; size (parks tmlHwnd off-screen on same-DPI monitor boundary -> ZERO WM_DPICHANGED!).
/// - Streams live game frames from tmlHwnd via PrintWindow(PW_RENDERFULLCONTENT) (with instant CopyFromScreen fallback) into a Raylib GPU texture.
/// - Slices the window cleanly along the user's exact diagonal organic curve (top ~59% -> knee ~44% -> bottom ~26%) into TWO freely rotating textured polygon shards.
/// - Left Shard hangs with real pendulum tilt in Prime's mechanical claw; Right Shard launches into true 2D rigid-body physics (gravity, inertia, corner torque, right-wall slam, taskbar floor tumble &amp; natural resting pose)!
/// </summary>
public sealed class WindowSplitController : IDisposable
{
    /// <summary>
    /// Normalized diagonal organic cut polyline (u = X/W, v = Y/H) matching the user's exact sketch:
    /// starts ~59% from left at top edge, curves gently through ~44% knee, slashes diagonally down to ~26% at bottom edge!
    /// </summary>
    public static readonly Vector2[] CutCurveNorm =
    {
        new(0.590f, 0.000f),
        new(0.525f, 0.065f),
        new(0.440f, 0.210f),
        new(0.405f, 0.380f),
        new(0.365f, 0.560f),
        new(0.315f, 0.780f),
        new(0.258f, 1.000f)
    };

    public static Vector2 SampleCutCurveNorm(float t, out Vector2 tangent)
    {
        t = Math.Clamp(t, 0f, 1f);
        float scaled = t * (CutCurveNorm.Length - 1);
        int idx = Math.Min((int)scaled, CutCurveNorm.Length - 2);
        float localT = scaled - idx;
        Vector2 a = CutCurveNorm[idx];
        Vector2 b = CutCurveNorm[idx + 1];
        Vector2 d = b - a;
        tangent = d.LengthSquared() > 1e-6f ? Vector2.Normalize(d) : Vector2.UnitY;
        return Vector2.Lerp(a, b, localT);
    }

    public sealed class ShardBody
    {
        public Vector2 InitPos;      // Initial center-of-mass in overlay coordinates (when unsplit at rot=0)
        public Vector2 Pos;          // Current world/overlay position of center-of-mass
        public Vector2 Vel;          // Linear velocity (px/s)
        public float Rot;            // Angle in radians
        public float Omega;          // Angular velocity (rad/s)
        public float Mass;
        public float InvMass;
        public float Inertia;
        public float InvInertia;
        public Vector2 LocalCenter;  // Centroid inside [0..visW, 0..visH]
        public Vector2[] LocalVerts = Array.Empty<Vector2>(); // Outer collision polygon relative to LocalCenter
        public bool FreePhysics;

        // Heal interpolation start snapshot
        public Vector2 HealStartPos;
        public float HealStartRot;

        public Vector2 LocalToWorld(Vector2 localRelToTopLeft)
        {
            Vector2 r = localRelToTopLeft - LocalCenter;
            float c = MathF.Cos(Rot);
            float s = MathF.Sin(Rot);
            return new Vector2(Pos.X + r.X * c - r.Y * s, Pos.Y + r.X * s + r.Y * c);
        }
    }

    private IntPtr _tmlHwnd = IntPtr.Zero;
    private int _glThreadId;
    private bool _tmlMovedOffscreen;

    private int _padLeft;
    private int _padTop;
    private int _visW;
    private int _visH;
    private int _winFullW;
    private int _winFullH;
    private int _ovX;
    private int _ovY;

    // Live GPU texture + OBS-grade 60fps WGC (primary) + lock-free DIB fallback
    private Texture2D _winTex;
    private bool _winTexLoaded;
    private bool _texIsBgra;
    private Shader _shaderBgra;
    private Shader _shaderRgba;
    private bool _shadersLoaded;

    private WgcWindowCapturer? _wgc;
    private bool _wgcFallbackTriggered;
    private bool _printWindowLive;
    private volatile bool _stopCapture;
    private Thread? _captureThread;
    private readonly object _bufLock = new();
    private byte[]? _bufA;
    private byte[]? _bufB;
    private byte[]? _readyBuf;
    private bool _hasNewFrame;

    private const string FragShaderBgra = @"#version 330
in vec2 fragTexCoord;
in vec4 fragColor;
uniform sampler2D texture0;
out vec4 finalColor;
void main() {
    vec4 c = texture(texture0, fragTexCoord);
    finalColor = vec4(c.b, c.g, c.r, 1.0) * fragColor;
}";

    private const string FragShaderRgba = @"#version 330
in vec2 fragTexCoord;
in vec4 fragColor;
uniform sampler2D texture0;
out vec4 finalColor;
void main() {
    vec4 c = texture(texture0, fragTexCoord);
    finalColor = vec4(c.r, c.g, c.b, 1.0) * fragColor;
}";

    // Pre-built local UV + pixel triangles for Left & Right diagonal shards
    private readonly List<(Vector2 LocalPt, Vector2 Uv)> _leftTriVerts = new();
    private readonly List<(Vector2 LocalPt, Vector2 Uv)> _rightTriVerts = new();
    private Vector2[] _cutPtsLocal = Array.Empty<Vector2>();
    private Vector2[] _leftOutlineLocal = Array.Empty<Vector2>();
    private Vector2[] _rightOutlineLocal = Array.Empty<Vector2>();

    public bool IsActive { get; private set; }
    public RECT AnchorWinRect { get; private set; }
    public RECT AnchorExtRect { get; private set; }
    public RECT AnchorClientRect { get; private set; }
    public POINT AnchorClientOrigin { get; private set; }

    public ShardBody LeftShard { get; } = new();
    public ShardBody RightShard { get; } = new();

    private double _lastImpactSfxAt = -10;

    private static uint GetMonitorDpiSafe(IntPtr hMon)
    {
        try
        {
            if (hMon != IntPtr.Zero && Win32.GetDpiForMonitor(hMon, 0, out uint dx, out _) == 0 && dx > 0)
                return dx;
        }
        catch { }
        return 96;
    }

    private static (int x, int y, uint candDpi) PickSameDpiOffscreenPoint(IntPtr tmlHwnd, RECT winR, out uint origDpi)
    {
        IntPtr origMon = Win32.MonitorFromWindow(tmlHwnd, Win32.MONITOR_DEFAULTTONEAREST);
        origDpi = GetMonitorDpiSafe(origMon);
        RECT monR = Win32.GetMonitorRectForWindow(tmlHwnd);

        int virtLeft = Win32.GetSystemMetrics(Win32.SM_XVIRTUALSCREEN);
        int virtTop = Win32.GetSystemMetrics(Win32.SM_YVIRTUALSCREEN);
        int virtW = Math.Max(1920, Win32.GetSystemMetrics(Win32.SM_CXVIRTUALSCREEN));
        int virtH = Math.Max(1080, Win32.GetSystemMetrics(Win32.SM_CYVIRTUALSCREEN));
        int virtRight = virtLeft + virtW;
        int virtBottom = virtTop + virtH;

        int centeredX = monR.Left + Math.Max(0, (monR.Width - winR.Width) / 2);

        var candidates = new (int x, int y)[]
        {
            (centeredX, virtBottom + 400),
            (centeredX, virtTop - winR.Height - 400),
            (virtLeft - winR.Width - 1200, winR.Top),
            (virtRight + 1200, winR.Top)
        };

        foreach (var (cx, cy) in candidates)
        {
            var cr = new RECT { Left = cx, Top = cy, Right = cx + winR.Width, Bottom = cy + winR.Height };
            if (Win32.MonitorFromRect(ref cr, Win32.MONITOR_DEFAULTTONEAREST) == origMon)
                return (cx, cy, origDpi);
        }

        foreach (var (cx, cy) in candidates)
        {
            var cr = new RECT { Left = cx, Top = cy, Right = cx + winR.Width, Bottom = cy + winR.Height };
            uint cd = GetMonitorDpiSafe(Win32.MonitorFromRect(ref cr, Win32.MONITOR_DEFAULTTONEAREST));
            if (cd == origDpi)
                return (cx, cy, cd);
        }

        return (centeredX, virtBottom + 400, origDpi);
    }

    private static (int x, int y, uint candDpi, string mode) PickSameDpiDwmLiveParkPoint(IntPtr tmlHwnd, RECT winR, out uint origDpi)
    {
        IntPtr origMon = Win32.MonitorFromWindow(tmlHwnd, Win32.MONITOR_DEFAULTTONEAREST);
        origDpi = GetMonitorDpiSafe(origMon);
        RECT monR = Win32.GetMonitorRectForWindow(tmlHwnd);
        int centeredX = monR.Left + Math.Max(0, (monR.Width - winR.Width) / 2);

        // Preferred WGC-live mode: tuck top 2px behind the topmost Win11 bottom taskbar on THIS EXACT MONITOR
        // (supports BOTH primary "Shell_TrayWnd" AND secondary-monitor "Shell_SecondaryTrayWnd"!)
        // Keeps tmlHwnd intersecting its active monitor in DWM so WGC stays locked at 60 FPS, while staying 100% invisible!
        try
        {
            bool foundBottomTaskbar = false;
            var clsBuf = new System.Text.StringBuilder(64);
            Win32.EnumWindows((h, _) =>
            {
                if (!Win32.IsWindowVisible(h)) return true;
                clsBuf.Clear();
                Win32.GetClassName(h, clsBuf, 64);
                string cls = clsBuf.ToString();
                if (cls != "Shell_TrayWnd" && cls != "Shell_SecondaryTrayWnd") return true;
                if (Win32.GetWindowRect(h, out RECT trayR))
                {
                    if (trayR.Height >= 24
                        && trayR.Bottom >= monR.Bottom - 2
                        && trayR.Top <= monR.Bottom - 20
                        && trayR.Left <= centeredX
                        && trayR.Right >= centeredX + winR.Width)
                    {
                        foundBottomTaskbar = true;
                        return false;
                    }
                }
                return true;
            }, IntPtr.Zero);

            if (!foundBottomTaskbar)
            {
                // Fallback work-area check: if bottom work area is shrunk by >=24px, a docked bottom taskbar exists on monR!
                RECT workR = Win32.GetWorkAreaForWindow(tmlHwnd);
                if (workR.Width > 400 && (monR.Bottom - workR.Bottom) >= 24)
                    foundBottomTaskbar = true;
            }

            if (foundBottomTaskbar)
            {
                int probeY = monR.Bottom + 60;
                bool noMonitorBelow =
                    Win32.MonitorFromPoint(new POINT { X = centeredX + 8, Y = probeY }, Win32.MONITOR_DEFAULTTONULL) == IntPtr.Zero &&
                    Win32.MonitorFromPoint(new POINT { X = centeredX + winR.Width / 2, Y = probeY }, Win32.MONITOR_DEFAULTTONULL) == IntPtr.Zero &&
                    Win32.MonitorFromPoint(new POINT { X = centeredX + winR.Width - 8, Y = probeY }, Win32.MONITOR_DEFAULTTONULL) == IntPtr.Zero;

                if (noMonitorBelow)
                {
                    int tuckY = monR.Bottom - 2;
                    var cr = new RECT { Left = centeredX, Top = tuckY, Right = centeredX + winR.Width, Bottom = tuckY + winR.Height };
                    if (Win32.MonitorFromRect(ref cr, Win32.MONITOR_DEFAULTTONEAREST) == origMon)
                        return (centeredX, tuckY, origDpi, "taskbar-tuck-2px");
                }
            }
        }
        catch { }

        var (ox, oy, odpi) = PickSameDpiOffscreenPoint(tmlHwnd, winR, out origDpi);
        return (ox, oy, odpi, "same-dpi-offscreen");
    }

    private void EnsureShadersLoaded()
    {
        if (_shadersLoaded) return;
        try
        {
            _shaderBgra = Raylib.LoadShaderFromMemory(null, FragShaderBgra);
            _shaderRgba = Raylib.LoadShaderFromMemory(null, FragShaderRgba);
            _shadersLoaded = _shaderBgra.Id != 0 && _shaderRgba.Id != 0;
            Console.WriteLine($"[SPLIT] GPU shard shaders loaded: ok={_shadersLoaded} (bgra={_shaderBgra.Id}, rgba={_shaderRgba.Id})");
        }
        catch (Exception ex)
        {
            Console.WriteLine($"[SPLIT] Shader load error: {ex.Message}");
            _shadersLoaded = false;
        }
    }

    private bool _prewarmed;
    private double _rightLaunchElapsed;

    /// <summary>
    /// Pre-warms GLSL shaders, allocates the GPU window texture, and starts OBS-grade 60fps WGC capture
    /// ~1.9s BEFORE the actual split instant so BeginSplit() executes in &lt;2ms with ZERO frame freeze!
    /// </summary>
    public unsafe void PrewarmForSplit(IntPtr tmlHwnd, int ovX, int ovY)
    {
        if (IsActive || _prewarmed) return;
        if (tmlHwnd == IntPtr.Zero || !Win32.IsWindow(tmlHwnd)) return;

        _glThreadId = Thread.CurrentThread.ManagedThreadId;
        _ovX = ovX;
        _ovY = ovY;
        EnsureShadersLoaded();

        if (!Win32.GetWindowRect(tmlHwnd, out RECT winR)) return;
        RECT extR;
        if (Win32.DwmGetWindowAttribute(tmlHwnd, Win32.DWMWA_EXTENDED_FRAME_BOUNDS, out extR, Marshal.SizeOf<RECT>()) != 0
            || extR.Width < 100 || extR.Height < 100)
        {
            extR = new RECT { Left = winR.Left + 7, Top = winR.Top, Right = winR.Right - 7, Bottom = winR.Bottom - 7 };
        }

        _padLeft = Math.Max(0, extR.Left - winR.Left);
        _padTop = Math.Max(0, extR.Top - winR.Top);
        _visW = Math.Max(64, extR.Width);
        _visH = Math.Max(64, extR.Height);
        _winFullW = Math.Max(_visW, winR.Width);
        _winFullH = Math.Max(_visH, winR.Height);

        int byteLen = _visW * _visH * 4;
        if (_bufA == null || _bufA.Length != byteLen) _bufA = new byte[byteLen];
        if (_bufB == null || _bufB.Length != byteLen) _bufB = new byte[byteLen];

        if (!_winTexLoaded || _winTex.Width != _visW || _winTex.Height != _visH)
        {
            UnloadTextureSafe();
            fixed (byte* ptr = _bufA)
            {
                var img = new RlImage { Data = ptr, Width = _visW, Height = _visH, Mipmaps = 1, Format = RlPixelFormat.UncompressedR8G8B8A8 };
                _winTex = Raylib.LoadTextureFromImage(img);
            }
            if (_winTex.Id != 0)
            {
                Raylib.SetTextureFilter(_winTex, TextureFilter.Bilinear);
                _winTexLoaded = true;
            }
        }

        if (_shadersLoaded && (_wgc == null || !_wgc.IsRunning))
        {
            _wgc?.Dispose();
            var wgc = new WgcWindowCapturer(_visW, _visH, _padLeft, _padTop);
            if (wgc.TryStart(tmlHwnd, out _))
                _wgc = wgc;
            else
                wgc.Dispose();
        }
        _prewarmed = true;
    }

    public unsafe bool BeginSplit(IntPtr tmlHwnd, IntPtr overlayHwnd, int ovX, int ovY)
    {
        if (IsActive) return true;
        if (tmlHwnd == IntPtr.Zero || !Win32.IsWindow(tmlHwnd)) return false;

        _glThreadId = Thread.CurrentThread.ManagedThreadId;
        _ovX = ovX;
        _ovY = ovY;
        EnsureShadersLoaded();

        if (!Win32.GetWindowRect(tmlHwnd, out RECT winR)) return false;
        Win32.GetClientRect(tmlHwnd, out RECT cliR);
        POINT cliOrg = new() { X = 0, Y = 0 };
        Win32.ClientToScreen(tmlHwnd, ref cliOrg);

        RECT extR;
        if (Win32.DwmGetWindowAttribute(tmlHwnd, Win32.DWMWA_EXTENDED_FRAME_BOUNDS, out extR, Marshal.SizeOf<RECT>()) != 0
            || extR.Width < 100 || extR.Height < 100)
        {
            extR = new RECT
            {
                Left = winR.Left + 7,
                Top = winR.Top,
                Right = winR.Right - 7,
                Bottom = winR.Bottom - 7
            };
        }

        _padLeft = Math.Max(0, extR.Left - winR.Left);
        _padTop = Math.Max(0, extR.Top - winR.Top);
        int newVisW = Math.Max(64, extR.Width);
        int newVisH = Math.Max(64, extR.Height);
        bool sizeChanged = newVisW != _visW || newVisH != _visH;
        _visW = newVisW;
        _visH = newVisH;
        _winFullW = Math.Max(_visW, winR.Width);
        _winFullH = Math.Max(_visH, winR.Height);

        AnchorWinRect = winR;
        AnchorExtRect = extR;
        AnchorClientRect = cliR;
        AnchorClientOrigin = cliOrg;
        _tmlHwnd = tmlHwnd;

        int byteLen = _visW * _visH * 4;
        if (_bufA == null || _bufA.Length != byteLen) _bufA = new byte[byteLen];
        if (_bufB == null || _bufB.Length != byteLen) _bufB = new byte[byteLen];
        _hasNewFrame = false;
        _readyBuf = null;
        _wgcFallbackTriggered = false;

        // 1. Check if pre-warmed WGC ALREADY has a live 0ms GPU frame ready! (Avoids slow 50ms PrintWindow stall on split frame!)
        bool wgcStarted = _wgc != null && _wgc.IsRunning && !sizeChanged && _shadersLoaded;
        string wgcMsg = wgcStarted ? "prewarmed-0ms" : "cold-start";
        bool seededFromWgc = false;

        if (!_winTexLoaded || sizeChanged)
        {
            UnloadTextureSafe();
            fixed (byte* ptr = _bufA)
            {
                var img = new RlImage { Data = ptr, Width = _visW, Height = _visH, Mipmaps = 1, Format = RlPixelFormat.UncompressedR8G8B8A8 };
                _winTex = Raylib.LoadTextureFromImage(img);
            }
            if (_winTex.Id != 0)
            {
                Raylib.SetTextureFilter(_winTex, TextureFilter.Bilinear);
                _winTexLoaded = true;
            }
        }

        if (wgcStarted && _wgc != null)
        {
            byte[]? preFrame = _wgc.TryTakeLatestBgraFrame();
            if (preFrame != null && _winTexLoaded && _winTex.Id != 0)
            {
                fixed (byte* ptr = preFrame)
                {
                    Raylib.UpdateTexture(_winTex, ptr);
                }
                _texIsBgra = true;
                seededFromWgc = true;
                _printWindowLive = true;
            }
        }

        if (!seededFromWgc)
        {
            _texIsBgra = false;
            _printWindowLive = CapturePrintWindowToRgba(tmlHwnd, _bufA);
            if (!_printWindowLive)
                CaptureScreenFallbackToRgba(overlayHwnd, extR, _bufA);

            if (_winTexLoaded && _winTex.Id != 0)
            {
                fixed (byte* ptr = _bufA)
                {
                    Raylib.UpdateTexture(_winTex, ptr);
                }
            }
        }

        // 2. Build exact Left & Right diagonal polygon meshes & rigid-body inertia properties!
        BuildDiagonalShardGeometry();

        // 3. Start WGC only if not already pre-warmed!
        if (!wgcStarted && _shadersLoaded)
        {
            _wgc?.Dispose();
            var wgc = new WgcWindowCapturer(_visW, _visH, _padLeft, _padTop);
            if (wgc.TryStart(tmlHwnd, out wgcMsg))
            {
                _wgc = wgc;
                wgcStarted = true;
            }
            else
            {
                wgc.Dispose();
                _wgc = null;
            }
        }

        // 4. Park real tModLoader on the SAME monitor / SAME DPI (tucked 2px behind taskbar so DWM keeps 60fps alive -> ZERO WM_DPICHANGED!)
        var (offX, offY, candDpi, parkMode) = PickSameDpiDwmLiveParkPoint(tmlHwnd, winR, out uint origDpi);
        Win32.SetWindowPos(tmlHwnd, IntPtr.Zero, offX, offY, 0, 0,
            Win32.SWP_NOSIZE | Win32.SWP_NOZORDER | Win32.SWP_NOACTIVATE);
        _tmlMovedOffscreen = true;
        _wgc?.MarkParked();

        if (Win32.GetForegroundWindow() != tmlHwnd)
            Win32.ForceForegroundWindow(tmlHwnd);

        // 5. Only run legacy PrintWindow DIB thread if WGC failed to start
        if (!wgcStarted && _printWindowLive)
        {
            StartLegacyDibFallback();
        }

        _prewarmed = false;
        _rightLaunchElapsed = 0;
        IsActive = true;
        Console.WriteLine($"[SPLIT] Diagonal physics split active! size={_visW}x{_visH} engine={(wgcStarted ? "WGC-60FPS-GPU" : "PrintWindow-Fallback")} ({wgcMsg}) park=({offX},{offY})[{parkMode}] DPI={origDpi}->{candDpi}");
        return true;
    }

    private void StartLegacyDibFallback()
    {
        if (_captureThread != null && _captureThread.IsAlive) return;
        _stopCapture = false;
        _captureThread = new Thread(CaptureLoopFastDib)
        {
            IsBackground = true,
            Priority = ThreadPriority.BelowNormal,
            Name = "LiveWindowShardDibCapture"
        };
        _captureThread.Start();
    }

    private void BuildDiagonalShardGeometry()
    {
        float w = _visW;
        float h = _visH;
        float ox = AnchorExtRect.Left - _ovX;
        float oy = AnchorExtRect.Top - _ovY;

        int n = CutCurveNorm.Length;
        _cutPtsLocal = new Vector2[n];
        for (int i = 0; i < n; i++)
            _cutPtsLocal[i] = new Vector2(CutCurveNorm[i].X * w, CutCurveNorm[i].Y * h);

        // Build Left & Right horizontal trapezoid strips as CCW quads: TL -> BL -> BR -> TR
        // (Exact same CCW front-face winding as Raylib's own DrawTexturePro in Y-down orthographic space!)
        _leftTriVerts.Clear();
        _rightTriVerts.Clear();
        for (int i = 0; i < n - 1; i++)
        {
            float u0 = CutCurveNorm[i].X, v0 = CutCurveNorm[i].Y;
            float u1 = CutCurveNorm[i + 1].X, v1 = CutCurveNorm[i + 1].Y;

            // Left strip CCW quad: TL -> BL -> BR -> TR
            var lTL = (new Vector2(0f, v0 * h), new Vector2(0f, v0));
            var lBL = (new Vector2(0f, v1 * h), new Vector2(0f, v1));
            var lBR = (new Vector2(u1 * w, v1 * h), new Vector2(u1, v1));
            var lTR = (new Vector2(u0 * w, v0 * h), new Vector2(u0, v0));
            _leftTriVerts.Add(lTL); _leftTriVerts.Add(lBL); _leftTriVerts.Add(lBR); _leftTriVerts.Add(lTR);

            // Right strip CCW quad: TL -> BL -> BR -> TR
            var rTL = (new Vector2(u0 * w, v0 * h), new Vector2(u0, v0));
            var rBL = (new Vector2(u1 * w, v1 * h), new Vector2(u1, v1));
            var rBR = (new Vector2(w, v1 * h), new Vector2(1f, v1));
            var rTR = (new Vector2(w, v0 * h), new Vector2(1f, v0));
            _rightTriVerts.Add(rTL); _rightTriVerts.Add(rBL); _rightTriVerts.Add(rBR); _rightTriVerts.Add(rTR);
        }

        // Outer polygon outlines (clockwise in screen-Y-down space)
        var leftPoly = new List<Vector2> { new(0f, 0f) };
        for (int i = 0; i < n; i++) leftPoly.Add(_cutPtsLocal[i]);
        leftPoly.Add(new Vector2(0f, h));
        _leftOutlineLocal = leftPoly.ToArray();

        var rightPoly = new List<Vector2> { _cutPtsLocal[0], new(w, 0f), new(w, h) };
        for (int i = n - 1; i >= 1; i--) rightPoly.Add(_cutPtsLocal[i]);
        _rightOutlineLocal = rightPoly.ToArray();

        InitShardPhysics(LeftShard, _leftOutlineLocal, ox, oy);
        InitShardPhysics(RightShard, _rightOutlineLocal, ox, oy);
    }

    private static void InitShardPhysics(ShardBody body, Vector2[] outlineLocal, float ox, float oy)
    {
        // Exact polygon area, centroid & moment of inertia via shoelace formula!
        float signedArea2 = 0f;
        float cx = 0f, cy = 0f;
        int m = outlineLocal.Length;
        for (int i = 0; i < m; i++)
        {
            Vector2 a = outlineLocal[i];
            Vector2 b = outlineLocal[(i + 1) % m];
            float cross = a.X * b.Y - b.X * a.Y;
            signedArea2 += cross;
            cx += (a.X + b.X) * cross;
            cy += (a.Y + b.Y) * cross;
        }
        float area = MathF.Max(100f, MathF.Abs(signedArea2) * 0.5f);
        Vector2 centroid = MathF.Abs(signedArea2) > 1e-3f
            ? new Vector2(cx / (3f * signedArea2), cy / (3f * signedArea2))
            : new Vector2(outlineLocal[0].X, outlineLocal[0].Y);

        var relVerts = new Vector2[m];
        float inertiaSum = 0f;
        for (int i = 0; i < m; i++)
        {
            relVerts[i] = outlineLocal[i] - centroid;
        }
        for (int i = 0; i < m; i++)
        {
            Vector2 a = relVerts[i];
            Vector2 b = relVerts[(i + 1) % m];
            float triCross = MathF.Abs(a.X * b.Y - b.X * a.Y);
            inertiaSum += triCross * (Vector2.Dot(a, a) + Vector2.Dot(a, b) + Vector2.Dot(b, b));
        }

        // Normalize mass ~ 1.0..1.5 proportional to area
        float mass = MathF.Max(0.5f, area / 200000f);
        float inertia = MathF.Max(8000f, (inertiaSum / 12f) / 200000f);

        body.LocalCenter = centroid;
        body.LocalVerts = relVerts;
        body.Mass = mass;
        body.InvMass = 1f / mass;
        body.Inertia = inertia;
        body.InvInertia = 1f / inertia;
        body.InitPos = new Vector2(ox + centroid.X, oy + centroid.Y);
        body.Pos = body.InitPos;
        body.Vel = Vector2.Zero;
        body.Rot = 0f;
        body.Omega = 0f;
        body.FreePhysics = false;
    }

    /// <summary>
    /// Suspends the Left Shard physically from Skeletron Prime's mechanical claw grip point
    /// using a real damped spring + pendulum gravity torque so it genuinely hangs &amp; sways in hand!
    /// </summary>
    public void HoldLeftShardInHand(Vector2 targetGripWorldPos, float dt, Vector2? extraImpulse = null, float extraOmegaKick = 0f)
    {
        if (!IsActive) return;
        LeftShard.FreePhysics = false;

        // Grip point on the Left Shard: RIGHT ON THE REAL WIN11 WHITE TITLE BAR (~24% W, 15px from top edge!)
        Vector2 localGripRel = new Vector2(_visW * 0.24f, 15f) - LeftShard.LocalCenter;
        float c = MathF.Cos(LeftShard.Rot);
        float s = MathF.Sin(LeftShard.Rot);
        Vector2 r = new(localGripRel.X * c - localGripRel.Y * s, localGripRel.X * s + localGripRel.Y * c);
        Vector2 curGripPos = LeftShard.Pos + r;

        if (extraImpulse.HasValue)
            LeftShard.Vel += extraImpulse.Value;
        LeftShard.Omega += extraOmegaKick;

        // Spring pull from claw + gravity + natural pendulum torque from title-bar grip!
        Vector2 gripErr = targetGripWorldPos - curGripPos;
        Vector2 springF = gripErr * 260f - LeftShard.Vel * 16f;
        Vector2 gravF = new(0f, 1250f * LeftShard.Mass);

        LeftShard.Vel += (springF + gravF) * LeftShard.InvMass * dt;
        LeftShard.Pos += LeftShard.Vel * dt;

        // Torque = r x F_spring (pendulum hangs naturally from the title bar!)
        float torque = r.X * springF.Y - r.Y * springF.X;
        float wristTorque = (-0.12f - LeftShard.Rot) * LeftShard.Inertia * 20f - LeftShard.Omega * LeftShard.Inertia * 8.0f;
        LeftShard.Omega += (torque * 0.50f + wristTorque) * LeftShard.InvInertia * dt;
        LeftShard.Rot = Math.Clamp(LeftShard.Rot + LeftShard.Omega * dt, -0.36f, 0.30f);
    }

    /// <summary>
    /// Lifts &amp; suspends the Right Shard physically from Skeletron Prime's right steel claw (PrimeVice)
    /// gripping its Win11 title bar (~78% W, 15px) with real damped spring + pendulum sway &amp; violent rattle impulses!
    /// </summary>
    public void HoldRightShardInHand(Vector2 targetGripWorldPos, float dt, Vector2? extraImpulse = null, float extraOmegaKick = 0f)
    {
        if (!IsActive) return;
        RightShard.FreePhysics = false;

        Vector2 localGripRel = new Vector2(_visW * 0.78f, 15f) - RightShard.LocalCenter;
        float c = MathF.Cos(RightShard.Rot);
        float s = MathF.Sin(RightShard.Rot);
        Vector2 r = new(localGripRel.X * c - localGripRel.Y * s, localGripRel.X * s + localGripRel.Y * c);
        Vector2 curGripPos = RightShard.Pos + r;

        if (extraImpulse.HasValue)
            RightShard.Vel += extraImpulse.Value;
        RightShard.Omega += extraOmegaKick;

        Vector2 gripErr = targetGripWorldPos - curGripPos;
        Vector2 springF = gripErr * 230f - RightShard.Vel * 14f;
        Vector2 gravF = new(0f, 1250f * RightShard.Mass);

        RightShard.Vel += (springF + gravF) * RightShard.InvMass * dt;
        RightShard.Pos += RightShard.Vel * dt;

        float torque = r.X * springF.Y - r.Y * springF.X;
        float wristTorque = (0.10f - RightShard.Rot) * RightShard.Inertia * 22f - RightShard.Omega * RightShard.Inertia * 8.5f;
        RightShard.Omega += (torque * 0.45f + wristTorque) * RightShard.InvInertia * dt;
        RightShard.Rot = Math.Clamp(RightShard.Rot + RightShard.Omega * dt, -0.28f, 0.28f);
    }

    /// <summary>
    /// True unconstrained Newtonian pendulum/ragdoll WHIP physics for PrimeVice gripping the Broken Right Shard
    /// by its top-right corner! Zero upright wrist stiffness -> swings, tilts (+/-78 deg), whips &amp; slams realistically
    /// like grabbing a heavy glass sheet by one corner and whipping it across the desktop!
    /// </summary>
    public void HoldRightShardWhip(Vector2 targetClawWorldPos, float dt, Vector2? extraImpulse = null, float extraOmegaKick = 0f, float monW = 2560f, float monH = 1440f)
    {
        if (!IsActive) return;
        RightShard.FreePhysics = false;

        Vector2 localGripRel = new Vector2(_visW * 0.86f, 14f) - RightShard.LocalCenter;
        float c = MathF.Cos(RightShard.Rot);
        float s = MathF.Sin(RightShard.Rot);
        Vector2 r = new(localGripRel.X * c - localGripRel.Y * s, localGripRel.X * s + localGripRel.Y * c);
        Vector2 curGripPos = RightShard.Pos + r;

        if (extraImpulse.HasValue)
            RightShard.Vel += extraImpulse.Value;
        RightShard.Omega += extraOmegaKick;

        // Strong snappy arm pull + real gravity -> massive real centrifugal whip torque (r x F_spring)!
        Vector2 gripErr = targetClawWorldPos - curGripPos;
        Vector2 springF = gripErr * 340f - RightShard.Vel * 11.5f;
        Vector2 gravF = new(0f, 1650f * RightShard.Mass);

        RightShard.Vel += (springF + gravF) * RightShard.InvMass * dt;
        RightShard.Pos += RightShard.Vel * dt;

        // Pure rotational whip torque with light joint damping (NO upright lock!)
        float torque = r.X * springF.Y - r.Y * springF.X;
        float dampTorque = -RightShard.Omega * RightShard.Inertia * 2.4f;
        RightShard.Omega += (torque * 0.85f + dampTorque) * RightShard.InvInertia * dt;
        RightShard.Omega = Math.Clamp(RightShard.Omega, -12.5f, 12.5f);
        RightShard.Rot = Math.Clamp(RightShard.Rot + RightShard.Omega * dt, -1.38f, 1.38f);

        // Keep centroid cleanly inside monitor bounds (responsive on 1080p AND 1440p!) so the whipped shard never sinks off the bottom!
        float padX = MathF.Min(130f, _visW * 0.14f);
        float padBottom = MathF.Max(120f, MathF.Min(230f, _visH * 0.30f));
        RightShard.Pos = new Vector2(
            Math.Clamp(RightShard.Pos.X, padX, MathF.Max(padX + 40f, monW - padX)),
            Math.Clamp(RightShard.Pos.Y, 90f, MathF.Max(180f, monH - padBottom)));
    }

    public Vector2 GetRightCornerGripWorldPos() => RightShard.LocalToWorld(new Vector2(_visW * 0.86f, 14f));
    public Vector2 GetLeftHandGripWorldPos() => LeftShard.LocalToWorld(new Vector2(_visW * 0.24f, 15f));
    public Vector2 GetLeftLowerSupportWorldPos() => LeftShard.LocalToWorld(new Vector2(_visW * 0.03f, _visH * 0.56f));
    public Vector2 GetRightHandGripWorldPos() => RightShard.LocalToWorld(new Vector2(_visW * 0.78f, 15f));
    public Vector2 GetRightCutImpactWorldPos() => RightShard.LocalToWorld(new Vector2(_visW * 0.38f, _visH * 0.44f));

    public void ApplyLeftShardHitImpulse(Vector2 deltaVel, float deltaOmega)
    {
        if (!IsActive) return;
        LeftShard.Vel += deltaVel;
        LeftShard.Omega += deltaOmega;
    }

    /// <summary>
    /// Samples the normalized horizontal cut coordinate u = X/W at any normalized vertical coordinate v = Y/H.
    /// </summary>
    public static float SampleCutUAtV(float v)
    {
        v = Math.Clamp(v, 0f, 1f);
        for (int i = 0; i < CutCurveNorm.Length - 1; i++)
        {
            float v0 = CutCurveNorm[i].Y;
            float v1 = CutCurveNorm[i + 1].Y;
            if (v >= v0 && v <= v1)
            {
                float span = MathF.Max(1e-5f, v1 - v0);
                float t = (v - v0) / span;
                return CutCurveNorm[i].X + (CutCurveNorm[i + 1].X - CutCurveNorm[i].X) * t;
            }
        }
        return CutCurveNorm[^1].X;
    }

    /// <summary>
    /// Maps ANY unsplit overlay coordinate (such as Player position or in-game projectiles)
    /// onto its EXACT live transformed pixel position on whichever diagonal shard (Left or Right) contains it!
    /// </summary>
    public Vector2 MapOverlayPointToShard(Vector2 unsplitOvPt, out bool onRightShard, out float shardRot)
    {
        if (!IsActive || _visW <= 0 || _visH <= 0)
        {
            onRightShard = false;
            shardRot = 0f;
            return unsplitOvPt;
        }

        float localX = unsplitOvPt.X - (AnchorExtRect.Left - _ovX);
        float localY = unsplitOvPt.Y - (AnchorExtRect.Top - _ovY);
        float u = localX / _visW;
        float v = Math.Clamp(localY / _visH, 0f, 1f);
        float cutU = SampleCutUAtV(v);

        onRightShard = u >= cutU;
        ShardBody shard = onRightShard ? RightShard : LeftShard;
        shardRot = shard.Rot;
        return shard.LocalToWorld(new Vector2(localX, localY));
    }

    /// <summary>
    /// Maps a client-area pixel offset (e.g. calibrated HERO's Mod button relative to client origin)
    /// onto its EXACT live overlay coordinate on the broken Left or Right shard!
    /// </summary>
    public Vector2 GetShardPointForClientOffset(int relCliX, int relCliY, out bool onRightShard)
    {
        float localX = (AnchorClientOrigin.X - AnchorExtRect.Left) + relCliX;
        float localY = (AnchorClientOrigin.Y - AnchorExtRect.Top) + relCliY;
        float u = _visW > 0 ? (localX / _visW) : 0.5f;
        float v = _visH > 0 ? Math.Clamp(localY / _visH, 0f, 1f) : 0.95f;
        onRightShard = u >= SampleCutUAtV(v);
        ShardBody shard = onRightShard ? RightShard : LeftShard;
        return shard.LocalToWorld(new Vector2(localX, localY));
    }

    /// <summary>
    /// Applies a subtle realistic physics recoil jolt to the Right Shard (works both free-tumbling and held in Prime's claw!).
    /// </summary>
    public void ApplyRightShardHitImpulse(Vector2 deltaVel, float deltaOmega)
    {
        if (!IsActive) return;
        RightShard.Vel += deltaVel;
        RightShard.Omega += deltaOmega;
    }

    public float GetLeftShardMaxWorldX()
    {
        float cos = MathF.Cos(LeftShard.Rot);
        float sin = MathF.Sin(LeftShard.Rot);
        float maxX = LeftShard.Pos.X;
        for (int i = 0; i < LeftShard.LocalVerts.Length; i++)
        {
            Vector2 lv = LeftShard.LocalVerts[i];
            float wx = LeftShard.Pos.X + lv.X * cos - lv.Y * sin;
            if (wx > maxX) maxX = wx;
        }
        return maxX;
    }

    /// <summary>
    /// Sets Right Shard pose while PrimeVice is still briefly holding it right before the Cannon blasts it!
    /// </summary>
    public void SetRightShardHeldPose(float shiftX, float shiftY, float rotRad)
    {
        if (!IsActive || RightShard.FreePhysics) return;
        RightShard.Pos = RightShard.InitPos + new Vector2(shiftX, shiftY);
        RightShard.Rot = rotRad;
        RightShard.Vel = Vector2.Zero;
        RightShard.Omega = 0f;
    }

    /// <summary>
    /// Releases the Right Shard completely into FREE 2D rigid-body physics with an explosive off-center cannon blast!
    /// </summary>
    public void LaunchRightShardFreePhysics(float blastVx, float blastVy, float blastOmega)
    {
        if (!IsActive) return;
        RightShard.FreePhysics = true;
        RightShard.Vel = new Vector2(blastVx, blastVy);
        RightShard.Omega = blastOmega;
        _rightLaunchElapsed = 0;
    }

    /// <summary>
    /// Steps the Right Shard's real 2D rigid-body physics (gravity + exact polygon-corner impulses + friction + torque
    /// against the real monitor right/left walls and the Windows 11 taskbar floor), guaranteeing a dramatic sideways/flipped tumble
    /// even on 1920x1080 monitors!
    /// </summary>
    public void StepFreeRightShardPhysics(
        float dt,
        float monW,
        float taskbarFloorY,
        double now,
        Action<float, float, int, string> spawnBurst,
        Action<string> queueCmd,
        ref float shakeTime,
        ref float shakeAmp)
    {
        if (!IsActive || !RightShard.FreePhysics) return;

        var b = RightShard;
        _rightLaunchElapsed += dt;
        const int subSteps = 10;
        float subDt = dt / subSteps;

        // Leave generous rotational clearance on 1080p so the Right Shard NEVER wedges upright against the right wall!
        float minCorridor = MathF.Min(monW * 0.68f, MathF.Max(820f, _visW * 0.88f));
        float leftWall = MathF.Min(monW - minCorridor, MathF.Max(GetLeftShardMaxWorldX() + 12f, monW * 0.28f));
        float rightWall = monW - 4f;
        float ceilY = 4f;
        float floorY = MathF.Max(200f, taskbarFloorY);

        for (int s = 0; s < subSteps; s++)
        {
            // Gravity + subtle air damping
            b.Vel.Y += 1820f * subDt;
            b.Vel *= MathF.Pow(0.93f, subDt);
            b.Omega *= MathF.Pow(0.86f, subDt);

            // Guarantee dramatic comedy FLIP past 90 deg during the initial blast arc so it ALWAYS lands sideways/flipped over (never boring 0 deg upright)!
            if (_rightLaunchElapsed < 0.82 && b.Rot < 1.55f)
            {
                b.Omega += 6.2f * subDt;
            }

            b.Pos += b.Vel * subDt;
            b.Rot += b.Omega * subDt;

            ResolvePlaneCollision(b, new Vector2(-1f, 0f), rightWall, isXAxis: true, isMaxWall: true, now, spawnBurst, queueCmd, ref shakeTime, ref shakeAmp);
            ResolvePlaneCollision(b, new Vector2(1f, 0f), leftWall, isXAxis: true, isMaxWall: false, now, spawnBurst, queueCmd, ref shakeTime, ref shakeAmp);
            ResolvePlaneCollision(b, new Vector2(0f, -1f), floorY, isXAxis: false, isMaxWall: true, now, spawnBurst, queueCmd, ref shakeTime, ref shakeAmp);
            ResolvePlaneCollision(b, new Vector2(0f, 1f), ceilY, isXAxis: false, isMaxWall: false, now, spawnBurst, queueCmd, ref shakeTime, ref shakeAmp);
        }

        // Sleep micro-jitter once settled cleanly on taskbar/wall
        if (b.Vel.LengthSquared() < 16f && MathF.Abs(b.Omega) < 0.035f)
        {
            b.Vel *= 0.7f;
            b.Omega *= 0.7f;
        }
    }

    private void ResolvePlaneCollision(
        ShardBody b,
        Vector2 normal,
        float planeCoord,
        bool isXAxis,
        bool isMaxWall,
        double now,
        Action<float, float, int, string> spawnBurst,
        Action<string> queueCmd,
        ref float shakeTime,
        ref float shakeAmp)
    {
        float cos = MathF.Cos(b.Rot);
        float sin = MathF.Sin(b.Rot);

        // Find deepest penetrating polygon vertex (and average contact if flat edge hits flush!)
        float maxPen = 0f;
        for (int i = 0; i < b.LocalVerts.Length; i++)
        {
            Vector2 lv = b.LocalVerts[i];
            float wx = b.Pos.X + lv.X * cos - lv.Y * sin;
            float wy = b.Pos.Y + lv.X * sin + lv.Y * cos;
            float val = isXAxis ? wx : wy;
            float pen = isMaxWall ? (val - planeCoord) : (planeCoord - val);
            if (pen > maxPen) maxPen = pen;
        }
        if (maxPen <= 0f) return;

        // Collect all vertices within 2.5px of deepest penetration (enables realistic flat-edge resting without seesaw jitter!)
        Vector2 contactSum = Vector2.Zero;
        int contactCount = 0;
        for (int i = 0; i < b.LocalVerts.Length; i++)
        {
            Vector2 lv = b.LocalVerts[i];
            float wx = b.Pos.X + lv.X * cos - lv.Y * sin;
            float wy = b.Pos.Y + lv.X * sin + lv.Y * cos;
            float val = isXAxis ? wx : wy;
            float pen = isMaxWall ? (val - planeCoord) : (planeCoord - val);
            if (pen >= maxPen - 2.5f)
            {
                contactSum += new Vector2(wx, wy);
                contactCount++;
            }
        }
        Vector2 contactPt = contactCount > 0 ? contactSum / contactCount : b.Pos;

        // Positional depenetration so corners never sink through taskbar or screen edge
        b.Pos += normal * (maxPen * 0.92f);

        Vector2 r = contactPt - b.Pos;
        Vector2 vContact = new(b.Vel.X - b.Omega * r.Y, b.Vel.Y + b.Omega * r.X);
        float vn = Vector2.Dot(vContact, normal);
        if (vn >= 0f) return;

        float impactSpeed = -vn;
        float rCrossN = r.X * normal.Y - r.Y * normal.X;
        float invMassEff = b.InvMass + rCrossN * rCrossN * b.InvInertia;

        // Heavy realistic wall crunch (low horizontal bounce so it tumbles & tips over on the right side instead of rebounding left!)
        float restitution = impactSpeed > 180f ? (isXAxis ? 0.18f : 0.30f) : 0f;
        float jn = -(1f + restitution) * vn / invMassEff;

        b.Vel += normal * (jn * b.InvMass);
        b.Omega += rCrossN * jn * b.InvInertia;

        // Right-wall impact should tip the blasted Right Shard OVER clockwise instead of cancelling its spin back to upright!
        if (isXAxis && isMaxWall && _rightLaunchElapsed < 0.90 && b.Rot < 1.45f)
        {
            b.Omega = MathF.Max(b.Omega, 3.8f);
        }

        // Tangential Coulomb friction (creates realistic tipping & rolling torque on taskbar floor!)
        Vector2 tangent = new(-normal.Y, normal.X);
        Vector2 vAfterN = new(b.Vel.X - b.Omega * r.Y, b.Vel.Y + b.Omega * r.X);
        float vt = Vector2.Dot(vAfterN, tangent);
        float rCrossT = r.X * tangent.Y - r.Y * tangent.X;
        float invMassT = b.InvMass + rCrossT * rCrossT * b.InvInertia;
        float mu = isXAxis ? 0.32f : 0.52f;
        float jt = Math.Clamp(-vt / invMassT, -mu * jn, mu * jn);

        b.Vel += tangent * (jt * b.InvMass);
        b.Omega += rCrossT * jt * b.InvInertia;

        // Visual & audio slam impact feedback when smashing wall or floor!
        if (impactSpeed > 260f && now - _lastImpactSfxAt > 0.14)
        {
            _lastImpactSfxAt = now;
            spawnBurst(contactPt.X, contactPt.Y, isXAxis ? 28 : 20, "glass");
            spawnBurst(contactPt.X, contactPt.Y, 14, "purple");
            queueCmd("PRIME_HEAL_SFX");
            shakeTime = MathF.Max(shakeTime, isXAxis ? 0.22f : 0.14f);
            shakeAmp = MathF.Max(shakeAmp, MathF.Min(12f, impactSpeed * 0.012f));
        }
    }

    public void BeginHealCapture()
    {
        LeftShard.FreePhysics = false;
        RightShard.FreePhysics = false;
        LeftShard.HealStartPos = LeftShard.Pos;
        LeftShard.HealStartRot = LeftShard.Rot;
        RightShard.HealStartPos = RightShard.Pos;
        RightShard.HealStartRot = RightShard.Rot;
    }

    public void UpdateHealPose(float easedT)
    {
        LeftShard.Pos = Vector2.Lerp(LeftShard.HealStartPos, LeftShard.InitPos, easedT);
        LeftShard.Rot = LeftShard.HealStartRot * (1f - easedT);
        RightShard.Pos = Vector2.Lerp(RightShard.HealStartPos, RightShard.InitPos, easedT);
        RightShard.Rot = RightShard.HealStartRot * (1f - easedT);
    }

    /// <summary>
    /// Syncs the latest live-captured Terraria frame from the background PrintWindow thread to GPU
    /// and renders BOTH freely-rotating diagonal textured shards + drop shadows + molten cut seams!
    /// </summary>
    public void RenderShards(float moltenHeat, double now)
    {
        if (!IsActive || !_winTexLoaded) return;

        SyncLiveTextureToGpu();

        // Draw Right Shard first (tumbled/farther), then Left Shard (held in front by Prime's hand)
        DrawSingleShard(RightShard, _rightTriVerts, _rightOutlineLocal, moltenHeat, now, isLeft: false);
        DrawSingleShard(LeftShard, _leftTriVerts, _leftOutlineLocal, moltenHeat, now, isLeft: true);
    }

    private unsafe void SyncLiveTextureToGpu()
    {
        // Primary: OBS-grade 60fps WGC BGRA frame (zero CPU swizzle!)
        if (_wgc != null && _wgc.IsRunning)
        {
            byte[]? wgcFrame = _wgc.TryTakeLatestBgraFrame();
            if (wgcFrame != null && _winTexLoaded && _winTex.Id != 0)
            {
                fixed (byte* ptr = wgcFrame)
                {
                    Raylib.UpdateTexture(_winTex, ptr);
                }
                _texIsBgra = true;
                return;
            }

            // Safety watchdog: if WGC stalled after parking (< 4 frames in 0.65s), switch smoothly to DIB fallback!
            if (!_wgcFallbackTriggered && _wgc.SecondsSincePark > 0.65 && _wgc.FramesSincePark < 4)
            {
                _wgcFallbackTriggered = true;
                Console.WriteLine($"[SPLIT-WGC] Stalled after park (framesSincePark={_wgc.FramesSincePark}, total={_wgc.TotalFrames}) -> switching seamlessly to PrintWindow DIB fallback");
                _wgc.Dispose();
                _wgc = null;
                if (_printWindowLive)
                    StartLegacyDibFallback();
            }
            return;
        }

        // Fallback: legacy PrintWindow RGBA frame
        byte[]? fresh = null;
        lock (_bufLock)
        {
            if (_hasNewFrame && _readyBuf != null)
            {
                fresh = _readyBuf;
                _hasNewFrame = false;
            }
        }
        if (fresh != null && _winTexLoaded && _winTex.Id != 0)
        {
            fixed (byte* ptr = fresh)
            {
                Raylib.UpdateTexture(_winTex, ptr);
            }
            _texIsBgra = false;
        }
    }

    private void DrawSingleShard(ShardBody body, List<(Vector2 LocalPt, Vector2 Uv)> quadVerts, Vector2[] outlineLocal, float moltenHeat, double now, bool isLeft)
    {
        // 1. Soft drop shadow projected onto real Windows 11 desktop behind the rotating shard (CCW Quads = front-facing!)
        Rlgl.CheckRenderBatchLimit(quadVerts.Count);
        Rlgl.SetTexture(0);
        Rlgl.Begin((int)Raylib_cs.DrawMode.Quads);
        Rlgl.Color4ub(0, 0, 0, 110);
        Vector2 shOff = new(10f, 14f);
        for (int i = 0; i < quadVerts.Count; i++)
        {
            Vector2 wp = body.LocalToWorld(quadVerts[i].LocalPt) + shOff;
            Rlgl.Vertex2f(wp.X, wp.Y);
        }
        Rlgl.End();

        // 2. Textured live-animated Terraria diagonal polygon shard (native Raylib CCW RL_QUADS + 0ms GPU BGRA->RGBA & alpha=1.0 shader!)
        bool useShader = _shadersLoaded;
        if (useShader)
        {
            Rlgl.DrawRenderBatchActive();
            Raylib.BeginShaderMode(_texIsBgra ? _shaderBgra : _shaderRgba);
        }
        Rlgl.CheckRenderBatchLimit(quadVerts.Count);
        Rlgl.SetTexture(_winTex.Id);
        Rlgl.Begin((int)Raylib_cs.DrawMode.Quads);
        Rlgl.Color4ub(255, 255, 255, 255);
        for (int i = 0; i < quadVerts.Count; i++)
        {
            Vector2 wp = body.LocalToWorld(quadVerts[i].LocalPt);
            Vector2 uv = quadVerts[i].Uv;
            Rlgl.TexCoord2f(uv.X, uv.Y);
            Rlgl.Vertex2f(wp.X, wp.Y);
        }
        Rlgl.End();
        Rlgl.SetTexture(0);
        if (useShader)
        {
            Rlgl.DrawRenderBatchActive();
            Raylib.EndShaderMode();
        }

        // 3. Crisp subtle Win11 frame edge along outer borders
        for (int i = 0; i < outlineLocal.Length; i++)
        {
            Vector2 a = body.LocalToWorld(outlineLocal[i]);
            Vector2 b = body.LocalToWorld(outlineLocal[(i + 1) % outlineLocal.Length]);
            Raylib.DrawLineEx(a, b, 1.5f, new Color(35, 40, 52, 165));
        }

        // 4. Glowing molten jagged cut seam strictly along the rotated diagonal cut polyline!
        float flicker = 0.85f + 0.15f * MathF.Sin((float)now * 20f);
        byte emberA = (byte)Math.Clamp(moltenHeat * 230f * flicker, 0f, 255f);
        byte coreA = (byte)Math.Clamp(moltenHeat * 255f, 65f, 255f);

        for (int i = 0; i < _cutPtsLocal.Length - 1; i++)
        {
            Vector2 a = body.LocalToWorld(_cutPtsLocal[i]);
            Vector2 b = body.LocalToWorld(_cutPtsLocal[i + 1]);
            if (emberA > 10)
                Raylib.DrawLineEx(a, b, 9f, new Color((byte)255, (byte)88, (byte)22, (byte)(emberA / 2)));
            Raylib.DrawLineEx(a, b, 3.6f, new Color((byte)40, (byte)36, (byte)48, (byte)235));
            Raylib.DrawLineEx(a, b, 2.0f, new Color((byte)255, (byte)175, (byte)70, coreA));
        }
    }

    /// <summary>
    /// Ultra-fast zero-allocation Win32 DIBSection + Parallel 32-bit BGRA->RGBA swap streamer.
    /// Zero GDI+ Bitmap/Graphics/LockBits allocations per frame, BelowNormal priority, guaranteed >=16ms DWM breathing room
    /// so Terraria stays LIVE &amp; animated inside both rotating diagonal shards without choking tModLoader!
    /// </summary>
    private unsafe void CaptureLoopFastDib()
    {
        IntPtr memDc = Win32.CreateCompatibleDC(IntPtr.Zero);
        if (memDc == IntPtr.Zero) return;

        var bmi = new BITMAPINFOHEADER
        {
            biSize = (uint)Marshal.SizeOf<BITMAPINFOHEADER>(),
            biWidth = _winFullW,
            biHeight = -_winFullH, // Negative height = top-down DIB matching screen Y-down coordinates!
            biPlanes = 1,
            biBitCount = 32,
            biCompression = 0 // BI_RGB
        };

        IntPtr hDib = Win32.CreateDIBSection(memDc, ref bmi, 0, out IntPtr dibBits, IntPtr.Zero, 0);
        if (hDib == IntPtr.Zero || dibBits == IntPtr.Zero)
        {
            Win32.DeleteDC(memDc);
            return;
        }

        IntPtr oldObj = Win32.SelectObject(memDc, hDib);
        int cropX = Math.Clamp(_padLeft, 0, Math.Max(0, _winFullW - _visW));
        int cropY = Math.Clamp(_padTop, 0, Math.Max(0, _winFullH - _visH));
        int copyW = Math.Min(_visW, _winFullW - cropX);
        int copyH = Math.Min(_visH, _winFullH - cropY);
        int srcStridePixels = _winFullW;
        int dstStridePixels = _visW;

        var sw = System.Diagnostics.Stopwatch.StartNew();
        try
        {
            while (!_stopCapture && _tmlHwnd != IntPtr.Zero && Win32.IsWindow(_tmlHwnd))
            {
                sw.Restart();
                try
                {
                    byte[]? writeBuf;
                    lock (_bufLock)
                    {
                        writeBuf = (_readyBuf == _bufA) ? _bufB : _bufA;
                    }
                    if (writeBuf == null) break;

                    if (Win32.PrintWindow(_tmlHwnd, memDc, Win32.PW_RENDERFULLCONTENT) && copyW > 0 && copyH > 0)
                    {
                        uint* srcBaseU32 = (uint*)dibBits;
                        fixed (byte* dstBytes = writeBuf)
                        {
                            uint* dstBaseU32 = (uint*)dstBytes;
                            IntPtr srcPtrVal = (IntPtr)srcBaseU32;
                            IntPtr dstPtrVal = (IntPtr)dstBaseU32;

                            Parallel.For(0, copyH, y =>
                            {
                                uint* sp = (uint*)srcPtrVal + (cropY + y) * srcStridePixels + cropX;
                                uint* dp = (uint*)dstPtrVal + y * dstStridePixels;
                                for (int x = 0; x < copyW; x++)
                                {
                                    uint px = sp[x];
                                    // Fast single-instruction 32-bit BGRA -> RGBA (A=255) swap!
                                    dp[x] = (px & 0x0000FF00u) | ((px & 0x00FF0000u) >> 16) | ((px & 0x000000FFu) << 16) | 0xFF000000u;
                                }
                            });
                        }

                        if (HasVisiblePixels(writeBuf))
                        {
                            lock (_bufLock)
                            {
                                _readyBuf = writeBuf;
                                _hasNewFrame = true;
                            }
                        }
                    }
                }
                catch { }

                // Adaptive pacing (~25fps target) with guaranteed >=18ms idle window so tModLoader/DWM never stall!
                int spent = (int)sw.ElapsedMilliseconds;
                int sleepMs = Math.Max(18, 40 - spent);
                Thread.Sleep(sleepMs);
            }
        }
        finally
        {
            Win32.SelectObject(memDc, oldObj);
            Win32.DeleteObject(hDib);
            Win32.DeleteDC(memDc);
        }
    }

    private bool HasVisiblePixels(byte[] rgba)
    {
        int nonBlack = 0;
        for (int sy = 1; sy <= 5; sy++)
        {
            int py = (_visH * sy) / 6;
            for (int sx = 1; sx <= 5; sx++)
            {
                int px = (_visW * sx) / 6;
                int idx = (py * _visW + px) * 4;
                if (idx + 2 < rgba.Length && (rgba[idx] > 10 || rgba[idx + 1] > 10 || rgba[idx + 2] > 10))
                    nonBlack++;
            }
        }
        return nonBlack >= 2;
    }

    private bool CapturePrintWindowToRgba(IntPtr hwnd, byte[] dstRgba)
    {
        try
        {
            using var bmp = new Bitmap(_winFullW, _winFullH, System.Drawing.Imaging.PixelFormat.Format32bppArgb);
            if (!CapturePrintWindowWithBitmap(hwnd, bmp, dstRgba)) return false;
            return HasVisiblePixels(dstRgba);
        }
        catch { return false; }
    }

    private unsafe bool CapturePrintWindowWithBitmap(IntPtr hwnd, Bitmap bmp, byte[] dstRgba)
    {
        bool ok;
        using (var g = Graphics.FromImage(bmp))
        {
            IntPtr hdc = g.GetHdc();
            try
            {
                ok = Win32.PrintWindow(hwnd, hdc, Win32.PW_RENDERFULLCONTENT);
            }
            finally
            {
                g.ReleaseHdc(hdc);
            }
        }
        if (!ok) return false;

        int cropX = Math.Clamp(_padLeft, 0, Math.Max(0, bmp.Width - _visW));
        int cropY = Math.Clamp(_padTop, 0, Math.Max(0, bmp.Height - _visH));
        int copyW = Math.Min(_visW, bmp.Width - cropX);
        int copyH = Math.Min(_visH, bmp.Height - cropY);
        if (copyW <= 0 || copyH <= 0) return false;

        var rect = new System.Drawing.Rectangle(cropX, cropY, copyW, copyH);
        BitmapData bd = bmp.LockBits(rect, ImageLockMode.ReadOnly, System.Drawing.Imaging.PixelFormat.Format32bppArgb);
        try
        {
            int stride = bd.Stride;
            byte* srcBase = (byte*)bd.Scan0;
            fixed (byte* dstBase = dstRgba)
            {
                for (int y = 0; y < copyH; y++)
                {
                    byte* sp = srcBase + y * stride;
                    byte* dp = dstBase + y * _visW * 4;
                    for (int x = 0; x < copyW; x++)
                    {
                        dp[0] = sp[2];
                        dp[1] = sp[1];
                        dp[2] = sp[0];
                        dp[3] = 255;
                        sp += 4;
                        dp += 4;
                    }
                }
            }
        }
        finally
        {
            bmp.UnlockBits(bd);
        }
        return true;
    }

    private unsafe void CaptureScreenFallbackToRgba(IntPtr overlayHwnd, RECT extR, byte[] dstRgba)
    {
        bool hid = false;
        try
        {
            if (overlayHwnd != IntPtr.Zero && Win32.IsWindow(overlayHwnd))
            {
                Win32.ShowWindow(overlayHwnd, Win32.SW_HIDE);
                hid = true;
                Win32.DwmFlush();
                Win32.DwmFlush();
            }

            using var bmp = new Bitmap(_visW, _visH, System.Drawing.Imaging.PixelFormat.Format32bppArgb);
            using (var g = Graphics.FromImage(bmp))
            {
                g.CopyFromScreen(extR.Left, extR.Top, 0, 0, new Size(_visW, _visH), CopyPixelOperation.SourceCopy);
            }

            var rect = new System.Drawing.Rectangle(0, 0, _visW, _visH);
            BitmapData bd = bmp.LockBits(rect, ImageLockMode.ReadOnly, System.Drawing.Imaging.PixelFormat.Format32bppArgb);
            try
            {
                int stride = bd.Stride;
                byte* srcBase = (byte*)bd.Scan0;
                fixed (byte* dstBase = dstRgba)
                {
                    for (int y = 0; y < _visH; y++)
                    {
                        byte* sp = srcBase + y * stride;
                        byte* dp = dstBase + y * _visW * 4;
                        for (int x = 0; x < _visW; x++)
                        {
                            dp[0] = sp[2];
                            dp[1] = sp[1];
                            dp[2] = sp[0];
                            dp[3] = 255;
                            sp += 4;
                            dp += 4;
                        }
                    }
                }
            }
            finally
            {
                bmp.UnlockBits(bd);
            }
        }
        catch { }
        finally
        {
            if (hid && overlayHwnd != IntPtr.Zero && Win32.IsWindow(overlayHwnd))
            {
                Win32.ShowWindow(overlayHwnd, Win32.SW_SHOWNOACTIVATE);
                Win32.SetWindowPos(overlayHwnd, Win32.HWND_TOPMOST, 0, 0, 0, 0,
                    Win32.SWP_NOMOVE | Win32.SWP_NOSIZE | Win32.SWP_NOACTIVATE | Win32.SWP_SHOWWINDOW);
            }
        }
    }

    private void UnloadTextureSafe()
    {
        if (_winTexLoaded && _winTex.Id != 0)
        {
            if (Thread.CurrentThread.ManagedThreadId == _glThreadId)
            {
                try { Raylib.UnloadTexture(_winTex); } catch { }
            }
            _winTex = default;
            _winTexLoaded = false;
        }
    }

    public void Restore()
    {
        try { _wgc?.Dispose(); } catch { }
        _wgc = null;

        _stopCapture = true;
        if (_captureThread != null && _captureThread.IsAlive)
        {
            try { _captureThread.Join(160); } catch { }
        }
        _captureThread = null;

        if (_tmlMovedOffscreen && _tmlHwnd != IntPtr.Zero && Win32.IsWindow(_tmlHwnd))
        {
            Win32.SetWindowPos(_tmlHwnd, IntPtr.Zero,
                AnchorWinRect.Left, AnchorWinRect.Top, AnchorWinRect.Width, AnchorWinRect.Height,
                Win32.SWP_NOZORDER | Win32.SWP_NOACTIVATE | Win32.SWP_SHOWWINDOW);
            Win32.ForceForegroundWindow(_tmlHwnd);
            _tmlMovedOffscreen = false;
        }

        UnloadTextureSafe();
        _prewarmed = false;
        IsActive = false;
    }

    public void Dispose()
    {
        Restore();
        if (_shadersLoaded && Thread.CurrentThread.ManagedThreadId == _glThreadId)
        {
            try { if (_shaderBgra.Id != 0) Raylib.UnloadShader(_shaderBgra); } catch { }
            try { if (_shaderRgba.Id != 0) Raylib.UnloadShader(_shaderRgba); } catch { }
            _shaderBgra = default;
            _shaderRgba = default;
            _shadersLoaded = false;
        }
    }
}
