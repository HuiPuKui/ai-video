using System.Drawing;
using System.Drawing.Imaging;
using System.Numerics;
using System.Runtime.InteropServices;
using System.Text;
using Raylib_cs;
using Color = Raylib_cs.Color;
using Rectangle = Raylib_cs.Rectangle;
using RlImage = Raylib_cs.Image;
using RlPixelFormat = Raylib_cs.PixelFormat;

namespace DesktopOverlay;

/// <summary>
/// Captures &amp; physically rips the REAL Windows 11 Taskbar (supports BOTH primary Shell_TrayWnd and
/// secondary-monitor Shell_SecondaryTrayWnd!) off the bottom of the monitor:
///   1. Auto-detects real Win11 taskbar icons directly from the live captured RGBA pixels.
///   2. Plucks real icons out one-by-one into crisp throwable GPU textures, leaving real charred holes in the taskbar!
///   3. Visibly bends &amp; SNAPS the holey Win11 taskbar cleanly into jagged Left &amp; Right Halves that can be thrown straight at the player!
///   4. 100% auto-restored on HealSplit, Reset, Exit, or crash recovery.
/// </summary>
public sealed class TaskbarRipController : IDisposable
{
    private readonly string _recoveryFlagPath;
    private IntPtr _trayHwnd = IntPtr.Zero;
    private bool _trayHidden;
    private int _glThreadId;

    private Texture2D _trayTex;
    private bool _trayTexLoaded;
    private byte[]? _trayRgba;
    private int _texW;
    private int _texH;

    // Auto-detected real Win11 icon slots on the captured taskbar (local X from left edge, width, height)
    private readonly List<(int X, int W, int H)> _iconSlots = new();
    private readonly List<Texture2D> _pluckedIconTextures = new();

    // Jagged snapped Left & Right taskbar half textures & physics
    private Texture2D _leftHalfTex;
    private Texture2D _rightHalfTex;
    private bool _halvesLoaded;
    private int _leftHalfW;
    private int _rightHalfW;
    private int _splitMidX;
    private float _leftHalfGripLocalX;   // local X relative to left-half center
    private float _rightHalfGripLocalX;  // local X relative to right-half center

    public bool IsRipped { get; private set; }
    public bool IsFreePhysics { get; private set; }
    public bool IsBending { get; private set; }
    public bool IsSnapped { get; private set; }
    public RECT OrigTrayRect { get; private set; }
    public Vector2 OrigCenterOv { get; private set; }

    public Vector2 Pos { get; set; }
    public Vector2 Vel { get; set; }
    public float Rot { get; set; }
    public float Omega { get; set; }
    private float _bendRad;

    // Independent snapped half states (Left Half + Right Half)
    public Vector2 LeftHalfPos;
    public Vector2 LeftHalfVel;
    public float LeftHalfRot;
    public float LeftHalfOmega;
    public bool LeftHalfThrown;
    public bool LeftHalfTumbling;
    public bool LeftHalfHitPlayer;

    public Vector2 RightHalfPos;
    public Vector2 RightHalfVel;
    public float RightHalfRot;
    public float RightHalfOmega;
    public bool RightHalfThrown;
    public bool RightHalfTumbling;
    public bool RightHalfHitPlayer;

    // Grip offset in local bar coords (left hand grips slightly left of center icons so right hand can pluck!)
    private float _leftHoldGripLocalX;
    private Vector2 _healStartPos;
    private float _healStartRot;
    private Vector2 _healLeftStartPos;
    private float _healLeftStartRot;
    private Vector2 _healRightStartPos;
    private float _healRightStartRot;

    public int DetectedIconCount => _iconSlots.Count;

    public TaskbarRipController(string sharedAssetDir)
    {
        _recoveryFlagPath = Path.Combine(sharedAssetDir, "prime_hidden_taskbar.txt");
        RecoverIfCrashed();
    }

    private void RecoverIfCrashed()
    {
        try
        {
            if (File.Exists(_recoveryFlagPath))
            {
                string txt = File.ReadAllText(_recoveryFlagPath).Trim();
                if (long.TryParse(txt, out long raw) && raw != 0)
                {
                    IntPtr h = new(raw);
                    if (Win32.IsWindow(h))
                    {
                        Win32.ShowWindow(h, Win32.SW_SHOW);
                        Console.WriteLine($"[RECOVER] Auto-restored Windows Taskbar HWND=0x{raw:X}");
                    }
                }
                File.Delete(_recoveryFlagPath);
            }
        }
        catch { }
    }

    public static IntPtr FindTaskbarOnMonitor(RECT monR, out RECT trayRect)
    {
        IntPtr found = IntPtr.Zero;
        RECT foundR = default;
        var clsBuf = new StringBuilder(64);
        Win32.EnumWindows((h, _) =>
        {
            if (!Win32.IsWindowVisible(h)) return true;
            clsBuf.Clear();
            Win32.GetClassName(h, clsBuf, 64);
            string cls = clsBuf.ToString();
            if (cls != "Shell_TrayWnd" && cls != "Shell_SecondaryTrayWnd") return true;

            if (Win32.GetWindowRect(h, out RECT r) && r.Width >= 200 && r.Height >= 20)
            {
                int cx = (r.Left + r.Right) / 2;
                int cy = (r.Top + r.Bottom) / 2;
                if (cx >= monR.Left && cx <= monR.Right && cy >= monR.Top && cy <= monR.Bottom)
                {
                    found = h;
                    foundR = r;
                    return false;
                }
            }
            return true;
        }, IntPtr.Zero);

        trayRect = foundR;
        return found;
    }

    public unsafe bool BeginRip(RECT monitorR, IntPtr overlayHwnd, int ovX, int ovY)
    {
        if (IsRipped) return true;
        _glThreadId = Thread.CurrentThread.ManagedThreadId;

        IntPtr tray = FindTaskbarOnMonitor(monitorR, out RECT trayR);
        if (tray == IntPtr.Zero || trayR.Width < 200 || trayR.Height < 20)
            return false;

        int w = trayR.Width;
        int h = trayR.Height;
        byte[] rgba = new byte[w * h * 4];

        bool captured = CapturePrintWindowToRgba(tray, w, h, rgba);
        if (!captured)
            captured = CaptureScreenRectToRgba(overlayHwnd, trayR, rgba);
        if (!captured) return false;

        UnloadAllTexturesSafe();
        _trayRgba = rgba;
        _trayTex = UploadRgbaTexture(rgba, w, h);
        if (_trayTex.Id == 0) return false;

        _trayTexLoaded = true;
        _texW = w;
        _texH = h;
        _trayHwnd = tray;
        OrigTrayRect = trayR;
        OrigCenterOv = new Vector2((trayR.Left + trayR.Right) * 0.5f - ovX, (trayR.Top + trayR.Bottom) * 0.5f - ovY);
        Pos = OrigCenterOv;
        Vel = Vector2.Zero;
        Rot = 0f;
        Omega = 0f;
        IsFreePhysics = false;
        IsBending = false;
        IsSnapped = false;
        _bendRad = 0f;
        LeftHalfThrown = false;
        LeftHalfTumbling = false;
        LeftHalfHitPlayer = false;
        RightHalfThrown = false;
        RightHalfTumbling = false;
        RightHalfHitPlayer = false;

        DetectRealTaskbarIcons(rgba, w, h);

        // Left hand grips cleanly to the left of the detected icon cluster so right hand has full clearance to pluck icons!
        float minIconLocalX = _iconSlots.Count > 0 ? (_iconSlots.Min(s => s.X) - w * 0.5f) : (-w * 0.10f);
        _leftHoldGripLocalX = Math.Clamp(minIconLocalX - h * 1.45f, -w * 0.34f, -w * 0.12f);

        // Persist recovery handle BEFORE hiding real OS taskbar so even a hard kill recovers cleanly!
        try
        {
            Directory.CreateDirectory(Path.GetDirectoryName(_recoveryFlagPath)!);
            File.WriteAllText(_recoveryFlagPath, tray.ToInt64().ToString());
        }
        catch { }

        Win32.ShowWindow(tray, Win32.SW_HIDE);
        _trayHidden = true;
        IsRipped = true;
        Console.WriteLine($"[TASKBAR RIP!] 机械钳把真实 Win11 任务栏 ({w}x{h}) 硬拔下来了！自动识别到 {_iconSlots.Count} 个真实任务栏图标准备扣下来砸你！");
        return true;
    }

    private void DetectRealTaskbarIcons(byte[] rgba, int w, int h)
    {
        _iconSlots.Clear();

        // Estimate background taskbar color from sparse samples across empty horizontal spans
        long bgR = 0, bgG = 0, bgB = 0;
        int bgCnt = 0;
        for (int x = 8; x < w - 8; x += Math.Max(8, w / 80))
        {
            int idx = (Math.Clamp(3, 0, h - 1) * w + x) * 4;
            bgR += rgba[idx];
            bgG += rgba[idx + 1];
            bgB += rgba[idx + 2];
            bgCnt++;
        }
        float mR = bgCnt > 0 ? (float)bgR / bgCnt : 24f;
        float mG = bgCnt > 0 ? (float)bgG / bgCnt : 24f;
        float mB = bgCnt > 0 ? (float)bgB / bgCnt : 28f;

        int tile = Math.Clamp(h, 32, 68);
        int step = Math.Max(6, tile / 5);
        int maxScanX = (int)(w * 0.84f) - tile; // Skip far-right system clock/tray
        var scored = new List<(int X, float Score)>();

        for (int x = 8; x <= maxScanX; x += step)
        {
            float contrast = 0f;
            float chroma = 0f;
            int samples = 0;
            for (int sy = 5; sy < h - 5; sy += 2)
            {
                for (int sx = 4; sx < tile - 4; sx += 2)
                {
                    int idx = (sy * w + (x + sx)) * 4;
                    float r = rgba[idx], g = rgba[idx + 1], b = rgba[idx + 2];
                    float dr = MathF.Abs(r - mR) + MathF.Abs(g - mG) + MathF.Abs(b - mB);
                    float sat = MathF.Max(r, MathF.Max(g, b)) - MathF.Min(r, MathF.Min(g, b));
                    if (dr > 34f) contrast += dr;
                    if (sat > 28f) chroma += sat * 1.4f;
                    samples++;
                }
            }
            float score = samples > 0 ? (contrast + chroma) / samples : 0f;
            if (score > 14f)
                scored.Add((x, score));
        }

        // Pick top 3 non-overlapping richest real icons (Windows Start logo, browser, folder, Terraria, etc.)
        scored.Sort((a, b) => b.Score.CompareTo(a.Score));
        int minSep = (int)(tile * 1.18f);
        var chosen = new List<int>();
        foreach (var cand in scored)
        {
            if (chosen.All(cx => Math.Abs(cx - cand.X) >= minSep))
            {
                chosen.Add(cand.X);
                if (chosen.Count >= 3) break;
            }
        }

        // Fallback if taskbar has very few icons on a secondary monitor: pick 3 clean centered/left tiles
        if (chosen.Count < 3)
        {
            int[] fallbacks = { (int)(w * 0.44f), (int)(w * 0.50f), (int)(w * 0.56f) };
            foreach (int fx in fallbacks)
            {
                int cx = Math.Clamp(fx - tile / 2, 12, Math.Max(12, w - tile - 12));
                if (chosen.All(ex => Math.Abs(ex - cx) >= tile))
                {
                    chosen.Add(cx);
                    if (chosen.Count >= 3) break;
                }
            }
        }

        // Order right-to-left so PrimeVice (right claw) plucks closest icons first naturally!
        chosen.Sort((a, b) => b.CompareTo(a));
        foreach (int cx in chosen)
            _iconSlots.Add((cx, tile, h));
    }

    public Vector2 GetLeftHoldGripWorldPos()
    {
        float c = MathF.Cos(Rot);
        float s = MathF.Sin(Rot);
        return new Vector2(Pos.X + _leftHoldGripLocalX * c, Pos.Y + _leftHoldGripLocalX * s);
    }

    public Vector2 GetGripWorldPos() => GetLeftHoldGripWorldPos();

    public Vector2 GetIconWorldPos(int iconIdx)
    {
        if (!IsRipped || _iconSlots.Count == 0) return Pos;
        int idx = Math.Clamp(iconIdx, 0, _iconSlots.Count - 1);
        var slot = _iconSlots[idx];
        float localX = (slot.X + slot.W * 0.5f) - _texW * 0.5f;
        float c = MathF.Cos(Rot);
        float s = MathF.Sin(Rot);
        return new Vector2(Pos.X + localX * c, Pos.Y + localX * s);
    }

    /// <summary>
    /// Crops the REAL Windows 11 icon tile into a crisp throwable Texture2D and stamps a real jagged
    /// dark charred HOLE into the live held taskbar texture so viewers watch icons literally ripped off!
    /// </summary>
    public unsafe bool PluckIcon(int iconIdx, out Texture2D iconTex, out Vector2 worldPos)
    {
        iconTex = default;
        worldPos = Pos;
        if (!IsRipped || !_trayTexLoaded || _trayRgba == null || iconIdx < 0 || iconIdx >= _iconSlots.Count)
            return false;

        var slot = _iconSlots[iconIdx];
        worldPos = GetIconWorldPos(iconIdx);

        int sx0 = Math.Clamp(slot.X, 0, Math.Max(0, _texW - 4));
        int sw = Math.Clamp(slot.W, 4, _texW - sx0);
        int sh = Math.Clamp(slot.H, 4, _texH);
        byte[] iconRgba = new byte[sw * sh * 4];

        for (int y = 0; y < sh; y++)
        {
            Buffer.BlockCopy(_trayRgba, (y * _texW + sx0) * 4, iconRgba, y * sw * 4, sw * 4);
        }

        iconTex = UploadRgbaTexture(iconRgba, sw, sh);
        if (iconTex.Id != 0)
            _pluckedIconTextures.Add(iconTex);

        // Stamp a dramatic jagged dark ripped hole with cracked silver/orange torn edges right into _trayRgba!
        var rng = new Random(iconIdx * 97 + 13);
        for (int y = 0; y < sh; y++)
        {
            int jagL = rng.Next(1, 5);
            int jagR = rng.Next(1, 5);
            for (int x = jagL; x < sw - jagR; x++)
            {
                int gx = sx0 + x;
                int idx = (y * _texW + gx) * 4;
                bool isRim = (x <= jagL + 1 || x >= sw - jagR - 2 || y <= 2 || y >= sh - 3);
                if (isRim)
                {
                    _trayRgba[idx + 0] = 175;
                    _trayRgba[idx + 1] = 185;
                    _trayRgba[idx + 2] = 205;
                    _trayRgba[idx + 3] = 255;
                }
                else
                {
                    // Transparent ripped hole straight through the taskbar!
                    _trayRgba[idx + 0] = 8;
                    _trayRgba[idx + 1] = 8;
                    _trayRgba[idx + 2] = 12;
                    _trayRgba[idx + 3] = 38;
                }
            }
        }

        fixed (byte* ptr = _trayRgba)
        {
            Raylib.UpdateTexture(_trayTex, ptr);
        }

        return iconTex.Id != 0;
    }

    public void SetHeldByLeftHand(Vector2 gripWorldPos, float rotRad)
    {
        if (!IsRipped || IsSnapped) return;
        IsFreePhysics = false;
        IsBending = false;
        Rot = rotRad;
        float c = MathF.Cos(rotRad);
        float s = MathF.Sin(rotRad);
        Pos = new Vector2(gripWorldPos.X - _leftHoldGripLocalX * c, gripWorldPos.Y - _leftHoldGripLocalX * s);
        Vel = Vector2.Zero;
        Omega = 0f;
    }

    public void SetHeldByClaw(Vector2 gripWorldPos, float rotRad) => SetHeldByLeftHand(gripWorldPos, rotRad);

    /// <summary>
    /// Pre-slices the LIVE (already icon-plucked!) taskbar into jagged Left &amp; Right halves so it can
    /// visually bend in the middle under two-arm torque and then SNAP cleanly into two throwable steel halves!
    /// </summary>
    public void BeginBendAndPrepareHalves()
    {
        if (!IsRipped || _trayRgba == null) return;
        if (!_halvesLoaded)
        {
            BuildJaggedHalfTextures(_trayRgba, _texW, _texH);
        }
        IsFreePhysics = false;
        IsBending = true;
        IsSnapped = false;
        _bendRad = 0f;
    }

    private void BuildJaggedHalfTextures(byte[] srcRgba, int w, int h)
    {
        _splitMidX = w / 2;
        int jagAmp = Math.Clamp(h / 3, 10, 20);
        int[] cutOffsets = new int[h];
        for (int y = 0; y < h; y++)
        {
            float v = (float)y / Math.Max(1, h - 1);
            // Sharp jagged lightning-bolt fracture right down the middle of the Win11 taskbar!
            float z = v < 0.35f ? (v / 0.35f) : (v < 0.68f ? (1f - 2f * (v - 0.35f) / 0.33f) : (-1f + 1.8f * (v - 0.68f) / 0.32f));
            cutOffsets[y] = (int)MathF.Round(z * jagAmp);
        }

        int lw = Math.Min(w, _splitMidX + jagAmp + 4);
        int rStart = Math.Max(0, _splitMidX - jagAmp - 4);
        int rw = Math.Max(4, w - rStart);

        byte[] leftRgba = new byte[lw * h * 4];
        byte[] rightRgba = new byte[rw * h * 4];

        for (int y = 0; y < h; y++)
        {
            int cutX = Math.Clamp(_splitMidX + cutOffsets[y], 8, w - 8);
            for (int x = 0; x < lw; x++)
            {
                int dst = (y * lw + x) * 4;
                if (x <= cutX)
                {
                    int src = (y * w + x) * 4;
                    if (cutX - x <= 2)
                    {
                        leftRgba[dst + 0] = 240;
                        leftRgba[dst + 1] = 245;
                        leftRgba[dst + 2] = 255;
                        leftRgba[dst + 3] = 255;
                    }
                    else
                    {
                        leftRgba[dst + 0] = srcRgba[src + 0];
                        leftRgba[dst + 1] = srcRgba[src + 1];
                        leftRgba[dst + 2] = srcRgba[src + 2];
                        leftRgba[dst + 3] = srcRgba[src + 3];
                    }
                }
            }
            for (int x = 0; x < rw; x++)
            {
                int gx = rStart + x;
                int dst = (y * rw + x) * 4;
                if (gx > cutX)
                {
                    int src = (y * w + gx) * 4;
                    if (gx - cutX <= 3)
                    {
                        rightRgba[dst + 0] = 240;
                        rightRgba[dst + 1] = 245;
                        rightRgba[dst + 2] = 255;
                        rightRgba[dst + 3] = 255;
                    }
                    else
                    {
                        rightRgba[dst + 0] = srcRgba[src + 0];
                        rightRgba[dst + 1] = srcRgba[src + 1];
                        rightRgba[dst + 2] = srcRgba[src + 2];
                        rightRgba[dst + 3] = srcRgba[src + 3];
                    }
                }
            }
        }

        _leftHalfTex = UploadRgbaTexture(leftRgba, lw, h);
        _rightHalfTex = UploadRgbaTexture(rightRgba, rw, h);
        _leftHalfW = lw;
        _rightHalfW = rw;
        _leftHalfGripLocalX = lw * 0.16f;   // Near inner-left grip
        _rightHalfGripLocalX = -rw * 0.16f; // Near inner-right grip
        _halvesLoaded = _leftHalfTex.Id != 0 && _rightHalfTex.Id != 0;
    }

    public void SetBendPose(Vector2 hingeCenter, float bendRad, out Vector2 leftArmGrip, out Vector2 rightArmGrip)
    {
        Pos = hingeCenter;
        _bendRad = bendRad;
        float halfSpan = _texW * 0.24f;
        // Left half tilts UP-LEFT (-bendRad -> left side rises when bendRad > 0? Wait: for dx < 0, sin(+a)*dx < 0 -> UP!)
        float aL = +bendRad;
        float aR = -bendRad;
        LeftHalfRot = aL;
        RightHalfRot = aR;

        float lOff = _leftHalfW * 0.5f;
        float rOff = _rightHalfW * 0.5f;
        LeftHalfPos = hingeCenter + new Vector2(-lOff * MathF.Cos(aL), -lOff * MathF.Sin(aL));
        RightHalfPos = hingeCenter + new Vector2(+rOff * MathF.Cos(aR), +rOff * MathF.Sin(aR));

        leftArmGrip = hingeCenter + new Vector2(-halfSpan * MathF.Cos(aL), -halfSpan * MathF.Sin(aL));
        rightArmGrip = hingeCenter + new Vector2(+halfSpan * MathF.Cos(aR), +halfSpan * MathF.Sin(aR));
    }

    public void SnapInHalf()
    {
        if (!IsRipped) return;
        if (!_halvesLoaded && _trayRgba != null)
            BuildJaggedHalfTextures(_trayRgba, _texW, _texH);
        IsBending = false;
        IsSnapped = true;
        LeftHalfThrown = false;
        LeftHalfTumbling = false;
        LeftHalfHitPlayer = false;
        RightHalfThrown = false;
        RightHalfTumbling = false;
        RightHalfHitPlayer = false;
        Console.WriteLine("[TASKBAR SNAP!!] 咔嚓！！机械骷髅王双手把真实 Win11 任务栏硬生生掰成了两截！！");
    }

    public void SetLeftHalfHeld(Vector2 gripWorldPos, float rotRad)
    {
        if (!IsSnapped || LeftHalfThrown) return;
        LeftHalfRot = rotRad;
        float c = MathF.Cos(rotRad);
        float s = MathF.Sin(rotRad);
        LeftHalfPos = new Vector2(gripWorldPos.X - _leftHalfGripLocalX * c, gripWorldPos.Y - _leftHalfGripLocalX * s);
    }

    public void SetRightHalfHeld(Vector2 gripWorldPos, float rotRad)
    {
        if (!IsSnapped || RightHalfThrown) return;
        RightHalfRot = rotRad;
        float c = MathF.Cos(rotRad);
        float s = MathF.Sin(rotRad);
        RightHalfPos = new Vector2(gripWorldPos.X - _rightHalfGripLocalX * c, gripWorldPos.Y - _rightHalfGripLocalX * s);
    }

    public void LaunchRightHalfStraight(Vector2 straightVel, float spinOmega)
    {
        if (!IsSnapped || RightHalfThrown) return;
        RightHalfThrown = true;
        RightHalfTumbling = false;
        RightHalfVel = straightVel;
        RightHalfOmega = spinOmega;
    }

    public void LaunchLeftHalfStraight(Vector2 straightVel, float spinOmega)
    {
        if (!IsSnapped || LeftHalfThrown) return;
        LeftHalfThrown = true;
        LeftHalfTumbling = false;
        LeftHalfVel = straightVel;
        LeftHalfOmega = spinOmega;
    }

    public void DeflectHalfToTumble(bool isRight, Vector2 bounceVel, float omega)
    {
        if (isRight)
        {
            RightHalfTumbling = true;
            RightHalfVel = bounceVel;
            RightHalfOmega = omega;
        }
        else
        {
            LeftHalfTumbling = true;
            LeftHalfVel = bounceVel;
            LeftHalfOmega = omega;
        }
    }

    public void ReleaseToCrookedRest(Vector2 launchVel, float launchOmega)
    {
        if (!IsRipped) return;
        if (IsSnapped)
        {
            if (!RightHalfThrown) LaunchRightHalfStraight(new Vector2(-360f, 420f), 2.5f);
            if (!LeftHalfThrown) LaunchLeftHalfStraight(new Vector2(-420f, 380f), -2.5f);
            RightHalfTumbling = true;
            LeftHalfTumbling = true;
            return;
        }
        IsBending = false;
        IsFreePhysics = true;
        Vel = launchVel;
        Omega = launchOmega;
    }

    public void StepFreePhysics(float dt, float monW, float monH)
    {
        if (!IsRipped) return;

        if (IsSnapped)
        {
            StepOneHalf(ref LeftHalfPos, ref LeftHalfVel, ref LeftHalfRot, ref LeftHalfOmega, LeftHalfThrown, ref LeftHalfTumbling, dt, monW, monH, restXFrac: 0.16f, restAngle: 0.08f);
            StepOneHalf(ref RightHalfPos, ref RightHalfVel, ref RightHalfRot, ref RightHalfOmega, RightHalfThrown, ref RightHalfTumbling, dt, monW, monH, restXFrac: 0.34f, restAngle: -0.06f);
            return;
        }

        if (!IsFreePhysics) return;

        Vel = new Vector2(Vel.X * MathF.Pow(0.65f, dt), Vel.Y + 1950f * dt);
        Pos += Vel * dt;
        Rot += Omega * dt;
        Omega *= MathF.Pow(0.42f, dt);

        float targetFloorY = monH - _texH * 0.28f;
        if (Pos.Y > targetFloorY)
        {
            Pos = new Vector2(Pos.X, targetFloorY);
            if (Vel.Y > 180f)
            {
                Vel = new Vector2(Vel.X * 0.55f, -Vel.Y * 0.24f);
                Omega += (Vel.X >= 0f ? 0.35f : -0.35f);
            }
            else
            {
                Vel = new Vector2(Vel.X * 0.72f, 0f);
                float restAngle = 0.065f;
                Rot = Rot + (restAngle - Rot) * MathF.Min(1f, dt * 6f);
                Omega *= 0.65f;
            }
        }

        Pos = new Vector2(Math.Clamp(Pos.X, monW * 0.22f, monW * 0.44f), Pos.Y);
        Rot = Math.Clamp(Rot, -0.65f, 0.65f);
    }

    private void StepOneHalf(
        ref Vector2 pos, ref Vector2 vel, ref float rot, ref float omega,
        bool thrown, ref bool tumbling, float dt, float monW, float monH,
        float restXFrac, float restAngle)
    {
        if (!thrown) return;

        if (!tumbling)
        {
            // 100% pure straight-line dodgeable trajectory!
            pos += vel * dt;
            rot += omega * dt;
            if (pos.Y >= monH - 26f || pos.X <= -120f || pos.X >= monW + 120f)
            {
                tumbling = true;
                vel = new Vector2(Math.Clamp(-vel.X * 0.35f - 180f, -480f, 220f), -260f);
                omega *= 0.5f;
            }
        }
        else
        {
            vel = new Vector2(vel.X * MathF.Pow(0.55f, dt), vel.Y + 1850f * dt);
            pos += vel * dt;
            rot += omega * dt;
            omega *= MathF.Pow(0.35f, dt);

            // Settle crookedly along the bottom-left edge so HERO Godmode on bottom-right stays 100% clear!
            float floorY = monH - _texH * 0.26f;
            if (pos.Y > floorY)
            {
                pos = new Vector2(pos.X, floorY);
                if (vel.Y > 180f)
                    vel = new Vector2(vel.X * 0.5f, -vel.Y * 0.22f);
                else
                {
                    vel = new Vector2(vel.X * 0.68f, 0f);
                    rot = rot + (restAngle - rot) * MathF.Min(1f, dt * 7f);
                    omega *= 0.6f;
                }
            }
            // Gently drift toward bottom-left resting zone if sitting far right near HERO bar
            if (pos.Y >= floorY - 8f && pos.X > monW * 0.48f)
            {
                pos = new Vector2(pos.X + (monW * restXFrac - pos.X) * MathF.Min(1f, dt * 3.5f), pos.Y);
            }
        }
    }

    public void BeginHealCapture()
    {
        if (!IsRipped) return;
        IsFreePhysics = false;
        IsBending = false;
        _healStartPos = Pos;
        _healStartRot = Rot;
        _healLeftStartPos = LeftHalfPos;
        _healLeftStartRot = LeftHalfRot;
        _healRightStartPos = RightHalfPos;
        _healRightStartRot = RightHalfRot;
    }

    public void UpdateHealPose(float p)
    {
        if (!IsRipped) return;
        p = Math.Clamp(p, 0f, 1f);
        if (IsSnapped && _halvesLoaded)
        {
            Vector2 targetL = new(OrigCenterOv.X - _texW * 0.25f, OrigCenterOv.Y);
            Vector2 targetR = new(OrigCenterOv.X + _texW * 0.25f, OrigCenterOv.Y);
            LeftHalfPos = Vector2.Lerp(_healLeftStartPos, targetL, p);
            LeftHalfRot = _healLeftStartRot * (1f - p);
            RightHalfPos = Vector2.Lerp(_healRightStartPos, targetR, p);
            RightHalfRot = _healRightStartRot * (1f - p);
        }
        else
        {
            Pos = Vector2.Lerp(_healStartPos, OrigCenterOv, p);
            Rot = _healStartRot * (1f - p);
        }
    }

    public bool IsRestingBehindShards =>
        IsRipped && ((!IsSnapped && IsFreePhysics) || (IsSnapped && LeftHalfTumbling && RightHalfTumbling));

    public void Render(int ovW, int ovH)
    {
        if (!IsRipped || !_trayTexLoaded) return;

        // Subtle 3px dark bezel mask at bottom edge so 2px taskbar-tucked WGC tmlHwnd NEVER peeks while taskbar is gone!
        Raylib.DrawRectangle(0, Math.Max(0, ovH - 3), ovW, 4, new Color(6, 6, 10, 255));

        if ((IsBending || IsSnapped) && _halvesLoaded)
        {
            DrawHalf(_leftHalfTex, _leftHalfW, _texH, LeftHalfPos, LeftHalfRot);
            DrawHalf(_rightHalfTex, _rightHalfW, _texH, RightHalfPos, RightHalfRot);

            // Live glowing stress crack right at the hinge while bending!
            if (IsBending)
            {
                float pulse = 0.75f + 0.25f * MathF.Sin((float)Raylib.GetTime() * 60f);
                Raylib.DrawCircle((int)Pos.X, (int)Pos.Y, 22f * pulse, new Color((byte)255, (byte)150, (byte)35, (byte)165));
                Raylib.DrawCircle((int)Pos.X, (int)Pos.Y, 10f * pulse, new Color((byte)255, (byte)250, (byte)215, (byte)240));
            }
            return;
        }

        var src = new Rectangle(0, 0, _texW, _texH);
        var origin = new Vector2(_texW * 0.5f, _texH * 0.5f);
        float deg = Rot * (180f / MathF.PI);

        var shadowDst = new Rectangle(Pos.X + 10f, Pos.Y + 16f, _texW, _texH);
        Raylib.DrawTexturePro(_trayTex, src, shadowDst, origin, deg, new Color(0, 0, 0, 125));

        var dst = new Rectangle(Pos.X, Pos.Y, _texW, _texH);
        Raylib.DrawTexturePro(_trayTex, src, dst, origin, deg, Color.White);
    }

    private static void DrawHalf(Texture2D tex, int w, int h, Vector2 pos, float rotRad)
    {
        var src = new Rectangle(0, 0, w, h);
        var origin = new Vector2(w * 0.5f, h * 0.5f);
        float deg = rotRad * (180f / MathF.PI);
        Raylib.DrawTexturePro(tex, src, new Rectangle(pos.X + 9f, pos.Y + 14f, w, h), origin, deg, new Color(0, 0, 0, 125));
        Raylib.DrawTexturePro(tex, src, new Rectangle(pos.X, pos.Y, w, h), origin, deg, Color.White);
    }

    private static unsafe Texture2D UploadRgbaTexture(byte[] rgba, int w, int h)
    {
        fixed (byte* ptr = rgba)
        {
            var img = new RlImage
            {
                Data = ptr,
                Width = w,
                Height = h,
                Mipmaps = 1,
                Format = RlPixelFormat.UncompressedR8G8B8A8
            };
            Texture2D tex = Raylib.LoadTextureFromImage(img);
            if (tex.Id != 0) Raylib.SetTextureFilter(tex, TextureFilter.Bilinear);
            return tex;
        }
    }

    private static unsafe bool CapturePrintWindowToRgba(IntPtr hwnd, int w, int h, byte[] dstRgba)
    {
        try
        {
            using var bmp = new Bitmap(w, h, System.Drawing.Imaging.PixelFormat.Format32bppArgb);
            bool ok;
            using (var g = Graphics.FromImage(bmp))
            {
                IntPtr hdc = g.GetHdc();
                try { ok = Win32.PrintWindow(hwnd, hdc, Win32.PW_RENDERFULLCONTENT); }
                finally { g.ReleaseHdc(hdc); }
            }
            if (!ok) return false;

            CopyBitmapBgraToRgba(bmp, w, h, dstRgba);
            return HasVisiblePixels(dstRgba, w, h);
        }
        catch { return false; }
    }

    private static unsafe bool CaptureScreenRectToRgba(IntPtr overlayHwnd, RECT r, byte[] dstRgba)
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
            using var bmp = new Bitmap(r.Width, r.Height, System.Drawing.Imaging.PixelFormat.Format32bppArgb);
            using (var g = Graphics.FromImage(bmp))
            {
                g.CopyFromScreen(r.Left, r.Top, 0, 0, new Size(r.Width, r.Height), CopyPixelOperation.SourceCopy);
            }
            CopyBitmapBgraToRgba(bmp, r.Width, r.Height, dstRgba);
            return HasVisiblePixels(dstRgba, r.Width, r.Height);
        }
        catch { return false; }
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

    private static unsafe void CopyBitmapBgraToRgba(Bitmap bmp, int w, int h, byte[] dstRgba)
    {
        var rect = new System.Drawing.Rectangle(0, 0, w, h);
        BitmapData bd = bmp.LockBits(rect, ImageLockMode.ReadOnly, System.Drawing.Imaging.PixelFormat.Format32bppArgb);
        try
        {
            int stride = bd.Stride;
            byte* srcBase = (byte*)bd.Scan0;
            fixed (byte* dstBase = dstRgba)
            {
                for (int y = 0; y < h; y++)
                {
                    byte* sp = srcBase + y * stride;
                    byte* dp = dstBase + y * w * 4;
                    for (int x = 0; x < w; x++)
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

    private static bool HasVisiblePixels(byte[] rgba, int w, int h)
    {
        int nonBlack = 0;
        int[] rows = { Math.Max(0, h / 3), Math.Max(0, h / 2) };
        foreach (int py in rows)
        {
            for (int sx = 1; sx <= 48; sx++)
            {
                int px = Math.Clamp((w * sx) / 49, 0, w - 1);
                int idx = (py * w + px) * 4;
                if (idx + 2 < rgba.Length && (rgba[idx] > 14 || rgba[idx + 1] > 14 || rgba[idx + 2] > 14))
                    nonBlack++;
            }
        }
        return nonBlack >= 3;
    }

    private void UnloadAllTexturesSafe()
    {
        bool onGl = Thread.CurrentThread.ManagedThreadId == _glThreadId;
        if (_trayTexLoaded && _trayTex.Id != 0)
        {
            if (onGl) { try { Raylib.UnloadTexture(_trayTex); } catch { } }
            _trayTex = default;
            _trayTexLoaded = false;
        }
        if (_halvesLoaded)
        {
            if (onGl)
            {
                try { if (_leftHalfTex.Id != 0) Raylib.UnloadTexture(_leftHalfTex); } catch { }
                try { if (_rightHalfTex.Id != 0) Raylib.UnloadTexture(_rightHalfTex); } catch { }
            }
            _leftHalfTex = default;
            _rightHalfTex = default;
            _halvesLoaded = false;
        }
        if (onGl)
        {
            foreach (var t in _pluckedIconTextures)
            {
                try { if (t.Id != 0) Raylib.UnloadTexture(t); } catch { }
            }
        }
        _pluckedIconTextures.Clear();
        _iconSlots.Clear();
        _trayRgba = null;
    }

    public void Restore()
    {
        if (_trayHidden && _trayHwnd != IntPtr.Zero && Win32.IsWindow(_trayHwnd))
        {
            Win32.ShowWindow(_trayHwnd, Win32.SW_SHOW);
            Win32.SetWindowPos(_trayHwnd, Win32.HWND_TOPMOST, 0, 0, 0, 0,
                Win32.SWP_NOMOVE | Win32.SWP_NOSIZE | Win32.SWP_NOACTIVATE | Win32.SWP_SHOWWINDOW);
            _trayHidden = false;
            Console.WriteLine("[TASKBAR RESTORED] 已 100% 还原真实 Win11 任务栏！");
        }

        try { if (File.Exists(_recoveryFlagPath)) File.Delete(_recoveryFlagPath); } catch { }
        UnloadAllTexturesSafe();
        IsRipped = false;
        IsFreePhysics = false;
        IsBending = false;
        IsSnapped = false;
        LeftHalfThrown = false;
        RightHalfThrown = false;
    }

    public void Dispose()
    {
        Restore();
    }
}
