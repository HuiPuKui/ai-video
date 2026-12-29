using System.Collections.Concurrent;
using System.Diagnostics;
using System.Net;
using System.Net.Sockets;
using System.Numerics;
using System.Text.Json;
using Raylib_cs;
using Color = Raylib_cs.Color;
using Rectangle = Raylib_cs.Rectangle;

namespace DesktopOverlay;

enum OverlayPhase
{
    Idle,
    VanillaBreakout,    // F2 / Num 1: 100% authentic vanilla Skeletron AI + exact vanilla BoneArm + skull mirror + bullet bounce
    WindowSlam,         // Act 2: Both hands slam top Win11 title bar down 130px & snap back (foreshadow!)
    FileGrabAndThrow,   // F4 / Num 2: Single hand grabs 高数作业.txt & throws into Terraria (-88 dmg!)
    WindowShake,        // Act 4: Both hands grab left & right edges & shake entire real Win11 window 3x!
    DualFileThrow,      // F7 / Num 3: BOTH hands grab 神秘压缩包.zip & 毕业论文 simultaneously & throw sequentially (-120 -> -160!)
    RipCloseAndTug,     // Auto near X (or F11 / Num 4): 2 dodges teasing cursor -> 3rd pass rips real X button flying off!
    SideClampCrush,     // F3 / Num 6: Head to LEFT side, Top+Bottom claw, smooth 3-press elastic crush (-55 / -110 / KILL!)
    CrushedLocked,      // Flat 69px slit -> auto-restore; click Skeletron's skull (especially after Num 7!) to grab & ragdoll-slam!
    RagdollGrabbed,     // Mouse holding skull -> full 2D whip physics, smash Notepad & slam taskbar!
    RagdollFree,        // Released with momentum -> gravity + wall/floor/Notepad bounce slams!
    SkeletronShattered, // 3rd slam KILL -> 10 tumbling sliced skeleton pieces resting on taskbar + real Boss HP 0!
    Restoring
}

struct DebrisPiece
{
    public int Kind; // 0=HeadQuad, 1=Hand, 2=Bone
    public Rectangle SrcRect;
    public Vector2 Pos;
    public Vector2 Vel;
    public float Rot;
    public float RotVel;
    public float Scale;
    public bool FlipX;
}

struct PixelParticle
{
    public float X, Y, Vx, Vy, Size, Life, MaxLife;
    public Color Color;
    public float Gravity;
}

struct TrailFrame
{
    public Vector2 HeadPos;
    public float HeadRot;
    public Vector2 LeftHandPos;
    public float LeftHandRot;
    public Vector2 RightHandPos;
    public float RightHandRot;
}

struct FlyingPropSprite
{
    public bool Active;
    public Vector2 Pos;
    public Vector2 Vel;
    public float Rot;
    public float RotVel;
    public float Scale;
}

internal static class Program
{
    private const int PortTmlToOverlay = 27841;
    private const int PortOverlayToTml = 27842;

    private static readonly string SharedAssetDir = Path.Combine(Path.GetTempPath(), "TerrariaDesktopBreakout");
    private static readonly Random Rng = new();

    private static readonly List<PixelParticle> Particles = new();
    private static readonly Queue<TrailFrame> Trails = new();

    // Hotkey edge trackers (F1..F12 + Numpad 0..9 + Multiply/Decimal/Subtract/Add)
    private static bool _pF1, _pF2, _pF3, _pF4, _pF5, _pF6, _pF7, _pF8, _pF9, _pF10, _pF11, _pF12;
    private static bool _pN0, _pN1, _pN2, _pN3, _pN4, _pN5, _pN6, _pN7, _pN8, _pN9, _pNMul, _pNDot, _pNSub, _pNAdd, _pNDiv;

    private static bool IsKeyPressedEdge(int vk, ref bool prevDown)
    {
        bool down = (Win32.GetAsyncKeyState(vk) & 0x8000) != 0;
        bool edge = down && !prevDown;
        prevDown = down;
        return edge;
    }

    private static float Clamp(float v, float min, float max) => v < min ? min : (v > max ? max : v);
    private static float Lerp(float a, float b, float t) => a + (b - a) * Clamp(t, 0f, 1f);
    private static float EaseOutCubic(float t) { t = Clamp(t, 0f, 1f); return 1f - MathF.Pow(1f - t, 3f); }
    private static float EaseInCubic(float t) { t = Clamp(t, 0f, 1f); return t * t * t; }
    private static float EaseInOutCubic(float t) { t = Clamp(t, 0f, 1f); return t < 0.5f ? 4f * t * t * t : 1f - MathF.Pow(-2f * t + 2f, 3f) / 2f; }

    private static void SpawnBurst(float x, float y, int count, string palette = "bone")
    {
        for (int i = 0; i < count; i++)
        {
            float ang = (float)(Rng.NextDouble() * Math.PI * 2.0);
            float spd = 85f + (float)Rng.NextDouble() * (palette == "blood" ? 420f : 310f);
            Color col = palette switch
            {
                "blood" => Rng.Next(3) != 0
                    ? (Rng.Next(2) == 0 ? new Color(235, 35, 45, 255) : new Color(175, 18, 28, 255))
                    : new Color(240, 232, 210, 255),
                "glass" => Rng.Next(2) == 0
                    ? new Color(170, 240, 255, 255)
                    : new Color(255, 245, 170, 255),
                "paper" => Rng.Next(3) == 0
                    ? new Color(255, 220, 110, 255)
                    : new Color(250, 250, 252, 255),
                "purple" => Rng.Next(2) == 0
                    ? new Color(195, 95, 255, 255)
                    : new Color(255, 190, 90, 255),
                "laser" => Rng.Next(3) switch
                {
                    0 => new Color(185, 255, 80, 255),
                    1 => new Color(65, 255, 65, 255),
                    _ => new Color(235, 255, 195, 255)
                },
                _ => Rng.Next(3) switch
                {
                    0 => new Color(238, 232, 212, 255),
                    1 => new Color(195, 188, 172, 255),
                    _ => new Color(180, 238, 255, 255)
                }
            };

            float maxLife = 0.28f + (float)Rng.NextDouble() * 0.45f;
            Particles.Add(new PixelParticle
            {
                X = x + (float)(Rng.NextDouble() - 0.5) * 20f,
                Y = y + (float)(Rng.NextDouble() - 0.5) * 14f,
                Vx = MathF.Cos(ang) * spd,
                Vy = MathF.Sin(ang) * spd - (palette == "glass" ? 140f : 95f),
                Size = Rng.Next(2) == 0 ? 5f : 7f,
                Life = maxLife,
                MaxLife = maxLife,
                Color = col,
                Gravity = palette == "paper" ? 340f : 690f
            });
        }
    }

    private static unsafe void Main(string[] args)
    {
        if (args.Any(a => a.Equals("--cmd-takeover", StringComparison.OrdinalIgnoreCase)))
        {
            PrimeDesktopGags.RunCmdTakeoverMode(args);
            return;
        }

        bool launchPrime = args.Any(a => a.Equals("--prime", StringComparison.OrdinalIgnoreCase));
        bool launchWof = args.Any(a => a.Equals("--wof", StringComparison.OrdinalIgnoreCase));
        Win32.EnablePerMonitorDpi();
        Win32.timeBeginPeriod(1);

        Console.Title = launchWof
            ? "EP05 血肉墙 (Wall of Flesh) Desktop Breakout Director"
            : (launchPrime
                ? "EP03 机械骷髅王 Desktop Breakout Director"
                : "Terraria Desktop Breakout Director (EP01/EP02)");
        Console.WriteLine("================================================================");
        Console.WriteLine(launchWof
            ? "  EP05 血肉墙 (Wall of Flesh) — 真实窗口双向联动导演模式       "
            : (launchPrime
                ? "  EP03 机械骷髅王 (Skeletron Prime 4-Arm) — 独立启动模式        "
                : "  Terraria Desktop Breakout Director — Real Win11 Choreography  "));
        Console.WriteLine("================================================================");
        Console.WriteLine("Looking for running tModLoader window (SDL_app)...");

        IntPtr tmlHwnd = IntPtr.Zero;
        uint tmlPid = 0;
        string tmlTitle = "";

        while (tmlHwnd == IntPtr.Zero)
        {
            tmlHwnd = Win32.FindTModLoaderWindow(out tmlPid, out tmlTitle);
            if (tmlHwnd == IntPtr.Zero)
            {
                Console.WriteLine("  Waiting for tModLoader window... (Ctrl+C to cancel)");
                Thread.Sleep(1000);
            }
        }

        RECT mon = Win32.GetMonitorRectForWindow(tmlHwnd);
        int ovX = mon.Left;
        int ovY = mon.Top;
        int ovW = mon.Width;
        int ovH = Math.Max(100, mon.Height - 1); // -1px avoids Win11 fullscreen optimization black screen

        Console.WriteLine($"Found tModLoader: HWND=0x{tmlHwnd.ToInt64():X} PID={tmlPid} Title='{tmlTitle}'");
        Console.WriteLine($"Target Monitor  : ({mon.Left},{mon.Top}) {mon.Width}x{mon.Height} -> Overlay {ovW}x{ovH}");
        Console.WriteLine();
        if (launchWof)
        {
            Console.WriteLine("--- EP05 血肉墙（42 秒实机真窗口）拍前准备 & 快捷键 ---");
            Console.WriteLine("  [Num 8 / F9]  拍前准备：预开真实 Win11《Windows Defender 防火墙》窗口并停泊待命 + 导出人物贴图");
            Console.WriteLine("  [游戏内按 G]  揪起真向导胸前衣服举高高 -> 左键扔进岩浆 -> 血肉墙自动从屏幕最左侧破壁而出！");
            Console.WriteLine("  [Num 1 / F2]  手动触发：血肉墙从屏幕最左侧出场（窗内朝左开枪自动撞左边框弹回！）");
            Console.WriteLine("  [Num 2 / F4]  主角跳上真实 Win11 窗口顶部（A/D 走动，按住左键扫射肉山，命中 10 发自动出盾！）");
            Console.WriteLine("  [Num 3 / F7]  肉山拽出真实 Win11《Windows Defender 防火墙》窗口挡子弹！");
            Console.WriteLine("  [真鼠标拖左]  直接用鼠标抓住泰拉标题栏拖到肉山左侧绕后 -> 自动掉头偷袭 -> 1.3s 后肉山狂卷之舌甩回右边！");
            Console.WriteLine("  [Num 4 / F11] 手动辅助把泰拉窗口滑到肉山左边（或立刻触发甩回右边）");
            Console.WriteLine("  [Num 5 / F5]  触手把窗顶主角扣篮砸回游戏 + 横向挤压至系统最小宽度 -> 压死后肉山直接碾过离场！");
            Console.WriteLine("  [Num 6 / F3]  手动触发大结局：向导复活反抓主角扔岩浆（正常压死复活后也会自动触发；游戏内按 J 可单测）");
            Console.WriteLine("  [Num 0]       傻瓜一键顺序推演下一步 | [Num . / F12] 全部复位 | [Num - / F6] 安全退出");
            Console.WriteLine();
        }
        else if (launchPrime)
        {
            Console.WriteLine("--- 首次准备（只做一次，记住你底部 HERO 模组 3 个按钮位置）---");
            Console.WriteLine("  [Num 9 / F10] 依次按 3 下校准 HERO 模组：");
            Console.WriteLine("     1/3 鼠标悬停在【无敌模式(红心+)】图标上按 Num 9");
            Console.WriteLine("     2/3 鼠标悬停在【时间菜单】图标上按 Num 9");
            Console.WriteLine("     3/3 点开时间菜单，鼠标悬停在【白天/正午】按钮上按 Num 9");
            Console.WriteLine();
            Console.WriteLine("--- EP03 机械骷髅王 42秒终极整活版快捷键（拔任务栏扣图标掰断 + 20弹窗上层合窗 + 狂摔游戏窗报仇！）---");
            Console.WriteLine("  [Num * / F1]  一键全流程：4手破窗 -> 斜劈炮轰 -> 拔真Win11任务栏扣3个真图标直线砸你(可躲!) -> 掰断任务栏两截砸你 -> 点无敌爆20错乱弹窗(不消失!) -> 在弹窗最上层拍合窗口 -> 拎起游戏窗狂摔3次报骷髅王之仇 -> 戳关无敌&调白天精准贴脸狂暴秒杀 -> 撞碎「下个就是你」冲出屏幕！");
            Console.WriteLine("  [Num 1 / F2]  单段 Beat 1：4手破窗而出（原版 AI + 真实 BoneArm2）");
            Console.WriteLine("  [Num 2 / F4]  单段 Beat 2：斜劈两半 + 炮轰右窗 -> 拔任务栏扣 3 真图标 + 掰断扔两截（全直线可躲，命中真掉血！）");
            Console.WriteLine("  [Num 3 / F7]  手动在弹窗上层把裂开的两半窗口与任务栏拍合还原");
            Console.WriteLine("  [Num 4 / F11] 单段 Beat 3：蓝屏 + 20 全屏错乱弹窗(留底层不消失) -> 上层合窗 -> 狂摔游戏窗 3 次 -> 进大结局");
            Console.WriteLine("  [Num 5 / F5]  单段 Beat 4：戳 HERO 关无敌 -> 调白天精准贴脸狂暴撞死 -99999");
            Console.WriteLine("  [Num 6 / F3]  单段 Beat 5：终极裸眼 3D 冲出屏幕碎玻璃怼脸黑屏");
            Console.WriteLine("  [Num 7 / F8]  大结局连发（狂摔窗口 -> 关无敌调白天贴脸撞死 -> 弹「别看了，下个就是你」-> 直接撞碎弹窗冲出屏幕！）");
            Console.WriteLine("  [Num . / F12] 一键重置（还原完整窗口 + 100% 还原真实 Win11 任务栏 + 关弹窗 + 还原原壁纸 + 清 Boss）");
            Console.WriteLine("  [Num - / F6]  全部安全还原并退出");
            Console.WriteLine();
        }
        else
        {
            Console.WriteLine("--- ONE-TIME PREP (NumLock ON) ---");
            Console.WriteLine("  [Num + / Num 8 / F9]  Create/Restore 3 harmless dummy files on Desktop!");
            Console.WriteLine("  [Num 9 / F10]         Calibrate 3 file icons (press F10/Num9 while hovering each of 3 files)");
            Console.WriteLine();
            Console.WriteLine("--- AUTO DIRECTOR SCRIPT (PRESS [Num * / F1] ONCE — FULL 60s 9-ACT SHOW!) ---");
            Console.WriteLine("  [Num * / F1]  Start/Stop 60s script: Breakout -> Slam -> File1 -> Shake -> Dual -> 2-Dodge+RipX -> Crush -> Taunt!");
            Console.WriteLine();
            Console.WriteLine("--- DIRECT HOTKEYS ---");
            Console.WriteLine("  [Num 1..7] EP01/EP02 acts | [Num .] Reset | [Num /] Cycle EP01/EP02/EP03 | [Num -] Exit");
            Console.WriteLine();
        }

        using var udpRx = new UdpClient(PortTmlToOverlay);
        udpRx.Client.Blocking = false;
        udpRx.Client.ReceiveTimeout = 1;
        using var udpTx = new UdpClient();
        var tmlEp = new IPEndPoint(IPAddress.Loopback, PortOverlayToTml);

        Raylib.SetTraceLogLevel(TraceLogLevel.Warning);
        Raylib.SetConfigFlags(ConfigFlags.TransparentWindow | ConfigFlags.UndecoratedWindow | ConfigFlags.TopmostWindow | ConfigFlags.VSyncHint);
        Raylib.InitWindow(ovW, ovH, "TerrariaDesktopOverlay");
        Raylib.SetWindowPosition(ovX, ovY);
        Raylib.SetTargetFPS(60);
        Raylib.SetExitKey(KeyboardKey.Null);

        IntPtr overlayHwnd = (IntPtr)Raylib.GetWindowHandle();
        Win32.MakeOverlayClickThroughTopmost(overlayHwnd, ovX, ovY, ovW, ovH);

        using var props = new RealDesktopProps(SharedAssetDir);
        using var eocCtrl = new EocOverlayController(SharedAssetDir);
        using var splitCtrl = new WindowSplitController();
        using var primeGags = new PrimeDesktopGags(SharedAssetDir);
        using var primeCtrl = new PrimeOverlayController(SharedAssetDir);
        using var wofCtrl = new WofOverlayController(SharedAssetDir);
        Console.CancelKeyPress += (_, _) => { try { wofCtrl.Dispose(); primeCtrl.EmergencyRestoreAll(); splitCtrl.Restore(); primeGags.Dispose(); } catch { } };
        AppDomain.CurrentDomain.ProcessExit += (_, _) => { try { wofCtrl.Dispose(); primeCtrl.EmergencyRestoreAll(); splitCtrl.Restore(); primeGags.Dispose(); } catch { } };
        bool eocMode = false;
        bool primeMode = launchPrime && !launchWof; // run_prime_ep03.bat passes --prime; run_wof_ep05.bat passes --wof!
        bool wofMode = launchWof;
        int primeHeroCalStep = 0;
        int eocStep = 0;
        bool eocDirActive = false;
        int eocDirStage = 0;
        double eocDirElapsed = 0;
        double eocDirStageEnterAt = 0;
        bool eocDirSawState = false;
        double eocClearWait = 0;

        // Exported vanilla textures
        bool texLoaded = false;
        Texture2D texHead = default, texHand = default, texBone = default, texSkull = default;
        bool skullTexLoaded = false;
        double lastTexCheck = -10;

        // Baseline window geometry
        Win32.GetWindowRect(tmlHwnd, out RECT origWinRect);
        Win32.GetClientRect(tmlHwnd, out RECT origClientRect);
        int origChromeH = Math.Max(0, origWinRect.Height - origClientRect.Height);

        OverlayPhase phase = OverlayPhase.Idle;
        double phaseTime = 0;
        bool debugHud = false;

        // Act state trackers
        bool prevHeadInside = true;
        double lastBorderImpactTime = -10;

        int activeFileIdx = -1;
        bool activeFileGrabbed = false;
        bool activeFileThrown = false;
        bool activeUseRightHand = true;
        Vector2 activeFileHoldPos = Vector2.Zero;

        // Dual-hand throw trackers (assigns file1 & file2 to Left/Right hand cleanly by X position!)
        int dualLeftFileIdx = 1;
        int dualRightFileIdx = 2;
        bool dualGrabbed = false;
        bool dualFirstThrown = false;
        bool dualSecondThrown = false;
        bool dualLeftThrowsFirst = true;
        Vector2 dualLeftHoldPos = Vector2.Zero;
        Vector2 dualRightHoldPos = Vector2.Zero;

        bool xRipArmed = false;
        bool closeBtnRipped = false;
        bool xRipDidCapture = false;
        bool cursorTugActive = false;
        double cursorTugElapsed = 0;
        int dodgeStartX = 0, dodgeStartY = 0;
        int dodgeDirX = -1;
        POINT lockedCursorAnchor = new();
        FlyingPropSprite rippedCloseSprite = default;

        // Crush trackers
        RECT crushOrigWin = origWinRect;
        int crushStartWinLeft = origWinRect.Left;
        int crushWinLeft = origWinRect.Left;
        bool crushCapturedStart = false;
        Vector2 crushStartHeadOv = Vector2.Zero;
        Vector2 crushStartLeftOv = Vector2.Zero;
        Vector2 crushStartRightOv = Vector2.Zero;
        float crushStartLeftRot = 0f;
        float crushStartRightRot = 0f;
        float crushCenterY = origWinRect.Top + origWinRect.Height * 0.5f;
        int crushMinH = Math.Max(68, origChromeH + 30);
        int crushH1 = 420;
        int crushH1Pull = 500;
        int crushH2 = 220;
        int crushH2Pull = 310;
        int lockedCrushH = origWinRect.Height;
        bool crushHit1Fired = false;
        bool crushHit2Fired = false;
        bool crushHit3Fired = false;
        bool crushAutoHideDebug = false;

        // Physics Ragdoll & Revenge Slam trackers
        bool ragdollArmed = false;
        Vector2 ragHeadPos = Vector2.Zero;
        Vector2 ragHeadVel = Vector2.Zero;
        float ragHeadRot = 0f;
        float ragHeadRotVel = 0f;
        Vector2 ragLeftPos = Vector2.Zero;
        Vector2 ragLeftVel = Vector2.Zero;
        float ragLeftRot = 0f;
        Vector2 ragRightPos = Vector2.Zero;
        Vector2 ragRightVel = Vector2.Zero;
        float ragRightRot = 0f;
        Vector2 prevMouseOv = Vector2.Zero;
        Vector2 smoothMouseVel = Vector2.Zero;
        int slamCount = 0;
        double lastSlamTime = -10;
        float hitFlashTimer = 0f;
        bool shatterReopenStarted = false;
        int shatterStartH = 69;
        List<DebrisPiece> debris = new();

        // Calibration step: 0 = inactive, 1=file0 (.txt), 2=file1 (.zip), 3=file2 (.txt)
        int calStep = 0;

        // Single-key sequential director cursor for [Numpad 0]: 0..8
        int storyStep = 0;

        // WindowSlam / WindowShake state
        RECT slamWinOrig = origWinRect;
        bool slamImpactFired = false;
        RECT shakeWinOrig = origWinRect;
        int shakeImpulsesFired = 0;

        // 2-dodge tease + 3rd rip X state (NO cursor hijacking!)
        int ripDodgeStage = 0;
        bool prevDodgeLeft = false;
        int dodgeTargetX = origWinRect.Left;
        int dodgeTargetY = origWinRect.Top;

        // Z-order reassertion & dynamic X-patch tracking
        bool lastTmlFocused = true;
        double reassertOverlayAt = -1;

        // Real Notepad ragdoll knockback state
        Vector2 npKnockVel = Vector2.Zero;
        Vector2 npPos = Vector2.Zero;
        bool npPosInit = false;
        int npHitCount = 0;
        double npLastHitTime = -10;
        bool npClosingFlying = false;
        double npFlyTimer = 0;

        // Auto-Director timeline script state for [Num * / F1]
        bool directorActive = false;
        double directorElapsed = 0;
        int directorStage = 0;
        double directorNextAt = 0;
        bool directorRestoreSeen = false;
        double directorRipStageAt = 0;

        // Screen shake & hitstop feel
        float shakeTime = 0f;
        float shakeAmp = 0f;

        TmlToOverlayPacket? latestTml = null;
        double lastUdpRxTime = -99;
        long lastSeenEventId = 0;
        int rxCountSec = 0;
        int rxFpsDisplay = 0;
        double lastStatSec = 0;

        long txSeq = 0;
        int cmdId = 0;
        var cmdQueue = new ConcurrentQueue<(string cmd, int fileIdx, float throwVx, float throwVy, int dmg)>();
        string lastTxCmd = "";
        int lastTxCmdId = 0;
        int lastTxFileIdx = 0;
        float lastTxVx = 0, lastTxVy = 0;
        int lastTxDmg = 88;

        void QueueCommand(string cmd, int fileIdx = 0, float throwVx = 0, float throwVy = 0, int dmg = 88)
        {
            cmdQueue.Enqueue((cmd, fileIdx, throwVx, throwVy, dmg));
            if (cmd != "SOUND_TICK")
                Console.WriteLine($"[{DateTime.Now:HH:mm:ss}] -> CMD: {cmd}");
        }

        void ReassertOverlayTopmost()
        {
            if (overlayHwnd != IntPtr.Zero && Win32.IsWindow(overlayHwnd))
                Win32.SetWindowPos(overlayHwnd, Win32.HWND_TOPMOST, 0, 0, 0, 0, Win32.SWP_NOMOVE | Win32.SWP_NOSIZE | Win32.SWP_NOACTIVATE);
        }

        const uint SwpMoveResize = Win32.SWP_NOZORDER | Win32.SWP_NOACTIVATE;

        void FullReset(bool despawnBoss)
        {
            props.RestoreAllHiddenFiles();
            props.CloseTauntWindowAndCleanup();
            if (props.Config.Files.Any(f => f.SentToRecycleBin || !File.Exists(f.DesktopPath)))
            {
                props.CreateHarmlessDummyFiles();
            }
            cursorTugActive = false;
            closeBtnRipped = false;
            xRipArmed = false;
            xRipDidCapture = false;
            rippedCloseSprite.Active = false;
            activeFileIdx = -1;
            activeFileGrabbed = false;
            activeFileThrown = false;
            dualGrabbed = false;
            dualFirstThrown = false;
            dualSecondThrown = false;
            crushAutoHideDebug = false;
            ragdollArmed = false;
            slamCount = 0;
            hitFlashTimer = 0f;
            shatterReopenStarted = false;
            debris.Clear();
            storyStep = 0;
            slamImpactFired = false;
            shakeImpulsesFired = 0;
            ripDodgeStage = 0;
            prevDodgeLeft = false;
            reassertOverlayAt = -1;
            npKnockVel = Vector2.Zero;
            npPosInit = false;
            npHitCount = 0;
            npClosingFlying = false;
            npFlyTimer = 0;
            while (cmdQueue.TryDequeue(out _)) { }
            lastTxCmd = "";
            directorActive = false;
            directorElapsed = 0;
            directorStage = 0;
            directorNextAt = 0;
            directorRestoreSeen = false;
            directorRipStageAt = 0;
            debugHud = false;
            Trails.Clear();

            if (Win32.IsWindow(tmlHwnd))
            {
                if (!string.IsNullOrEmpty(tmlTitle))
                    Win32.SafeSetWindowText(tmlHwnd, tmlTitle);
                if (crushOrigWin.Width >= 200 && crushOrigWin.Height >= 200)
                    Win32.SetWindowPos(tmlHwnd, IntPtr.Zero, crushOrigWin.Left, crushOrigWin.Top, crushOrigWin.Width, crushOrigWin.Height, SwpMoveResize);
            }

            phase = despawnBoss ? OverlayPhase.Idle : OverlayPhase.VanillaBreakout;
            phaseTime = 0;
            QueueCommand(despawnBoss ? "DESPAWN" : "RESET");
        }

        var sw = Stopwatch.StartNew();
        double prevTime = 0;

        try
        {
            while (!Raylib.WindowShouldClose())
            {
                double now = sw.Elapsed.TotalSeconds;
                float dt = Clamp((float)(now - prevTime), 0.001f, 0.05f);
                prevTime = now;
                phaseTime += dt;

                if (!Win32.IsWindow(tmlHwnd))
                {
                    Console.WriteLine("[INFO] tModLoader window closed. Exiting.");
                    break;
                }

                // 1. Load exported vanilla textures
                eocCtrl.TryLoadTextures(now);
                primeCtrl.TryLoadTextures(now);
                wofCtrl.TryLoadTextures(now);
                if ((!texLoaded || !skullTexLoaded) && now - lastTexCheck > 0.5)
                {
                    lastTexCheck = now;
                    string headPath = Path.Combine(SharedAssetDir, "skeletron_head.png");
                    string handPath = Path.Combine(SharedAssetDir, "skeletron_hand.png");
                    string bonePath = Path.Combine(SharedAssetDir, "bone_arm.png");
                    string skullPath = Path.Combine(SharedAssetDir, "proj_skull.png");

                    if (!texLoaded && File.Exists(headPath) && File.Exists(handPath) && File.Exists(bonePath))
                    {
                        texHead = Raylib.LoadTexture(headPath);
                        texHand = Raylib.LoadTexture(handPath);
                        texBone = Raylib.LoadTexture(bonePath);
                        Raylib.SetTextureFilter(texHead, TextureFilter.Point);
                        Raylib.SetTextureFilter(texHand, TextureFilter.Point);
                        Raylib.SetTextureFilter(texBone, TextureFilter.Point);
                        texLoaded = texHead.Id != 0 && texHand.Id != 0 && texBone.Id != 0;
                        if (texLoaded)
                            Console.WriteLine($"[OK] Vanilla Skeletron PNGs loaded! Head={texHead.Width}x{texHead.Height}");
                    }
                    if (!skullTexLoaded && File.Exists(skullPath))
                    {
                        texSkull = Raylib.LoadTexture(skullPath);
                        Raylib.SetTextureFilter(texSkull, TextureFilter.Point);
                        skullTexLoaded = texSkull.Id != 0;
                    }
                }

                // 2. Receive latest UDP packet from tModLoader
                try
                {
                    while (udpRx.Available > 0)
                    {
                        IPEndPoint remote = new(IPAddress.Any, 0);
                        byte[] data = udpRx.Receive(ref remote);
                        var pkt = JsonSerializer.Deserialize<TmlToOverlayPacket>(data);
                        if (pkt != null)
                        {
                            latestTml = pkt;
                            lastUdpRxTime = now;
                            rxCountSec++;
                        }
                    }
                }
                catch (SocketException) { }
                catch { }

                if (now - lastStatSec >= 1.0)
                {
                    rxFpsDisplay = rxCountSec;
                    rxCountSec = 0;
                    lastStatSec = now;
                }

                // 3. Read live tModLoader window & client rects (anchored when DWM split hides real HWND offscreen!)
                RECT winR;
                RECT cliR;
                POINT cliOrigin = new() { X = 0, Y = 0 };
                if (splitCtrl.IsActive)
                {
                    winR = splitCtrl.AnchorWinRect;
                    cliR = splitCtrl.AnchorClientRect;
                    cliOrigin = splitCtrl.AnchorClientOrigin;
                }
                else
                {
                    Win32.GetWindowRect(tmlHwnd, out winR);
                    Win32.GetClientRect(tmlHwnd, out cliR);
                    Win32.ClientToScreen(tmlHwnd, ref cliOrigin);
                }

                if (!splitCtrl.IsActive && (phase == OverlayPhase.Idle || phase == OverlayPhase.VanillaBreakout) && !primeMode && !wofMode)
                {
                    if (shakeTime <= 0f && winR.Height >= 300)
                    {
                        origWinRect = winR;
                        crushOrigWin = winR;
                        origChromeH = Math.Max(0, winR.Height - cliR.Height);
                    }
                }
                else if (!splitCtrl.IsActive && wofMode && wofCtrl.Phase == WofPhase.Idle && shakeTime <= 0f && winR.Height >= 300)
                {
                    origWinRect = winR;
                    crushOrigWin = winR;
                    origChromeH = Math.Max(0, winR.Height - cliR.Height);
                }
                else if (!splitCtrl.IsActive && primeMode && (primeCtrl.Phase == PrimePhase.Idle || primeCtrl.Phase == PrimePhase.VanillaBreakout) && shakeTime <= 0f && winR.Height >= 300)
                {
                    origWinRect = winR;
                    crushOrigWin = winR;
                    origChromeH = Math.Max(0, winR.Height - cliR.Height);
                }

                // 4. Global Hotkeys (Numpad + F-keys; [Num * / F1] = Auto-Director script; [Num 0] = manual step)
                bool pDirector = IsKeyPressedEdge(0x6A, ref _pNMul) | IsKeyPressedEdge(0x70, ref _pF1);
                bool pNum0 = IsKeyPressedEdge(0x60, ref _pN0);
                bool trigPrep = IsKeyPressedEdge(0x78, ref _pF9) | IsKeyPressedEdge(0x68, ref _pN8) | IsKeyPressedEdge(0x6B, ref _pNAdd);
                bool trigCal = IsKeyPressedEdge(0x79, ref _pF10) | IsKeyPressedEdge(0x69, ref _pN9);
                bool trigBreakout = IsKeyPressedEdge(0x71, ref _pF2) | IsKeyPressedEdge(0x61, ref _pN1);
                bool trigFileThrow = IsKeyPressedEdge(0x73, ref _pF4) | IsKeyPressedEdge(0x62, ref _pN2);
                bool trigTrash = IsKeyPressedEdge(0x76, ref _pF7) | IsKeyPressedEdge(0x63, ref _pN3);
                bool trigRip = IsKeyPressedEdge(0x7A, ref _pF11) | IsKeyPressedEdge(0x64, ref _pN4);
                bool trigDebug = IsKeyPressedEdge(0x74, ref _pF5) | IsKeyPressedEdge(0x65, ref _pN5);
                bool trigCrush = IsKeyPressedEdge(0x72, ref _pF3) | IsKeyPressedEdge(0x66, ref _pN6);
                bool trigTaunt = IsKeyPressedEdge(0x77, ref _pF8) | IsKeyPressedEdge(0x67, ref _pN7);
                bool trigReset = IsKeyPressedEdge(0x7B, ref _pF12) | IsKeyPressedEdge(0x6E, ref _pNDot);
                bool trigExit = IsKeyPressedEdge(0x75, ref _pF6) | IsKeyPressedEdge(0x6D, ref _pNSub);
                bool trigToggleEoc = IsKeyPressedEdge(0x6F, ref _pNDiv);

                bool trigSlam = false;
                bool trigShake = false;

                if (trigToggleEoc)
                {
                    directorActive = false;
                    eocDirActive = false;
                    eocDirStage = 0;
                    eocStep = 0;
                    eocCtrl.ResetState();
                    if (splitCtrl.IsActive) splitCtrl.Restore();
                    if (primeMode) primeCtrl.ResetState(tmlHwnd, overlayHwnd, tmlTitle, splitCtrl, primeGags, cmd => QueueCommand(cmd), despawn: false);
                    if (wofMode) wofCtrl.ResetState(tmlHwnd, tmlTitle, mon, Win32.GetWorkAreaForWindow(tmlHwnd), props, (cmd, fi, vx, vy, dmg) => QueueCommand(cmd, fi, vx, vy, dmg), despawn: false);
                    primeHeroCalStep = 0;
                    if (!string.IsNullOrEmpty(tmlTitle))
                        Win32.SafeSetWindowText(tmlHwnd, tmlTitle);

                    // Cycle: EP05 WoF -> EP01 Skeletron -> EP02 EoC -> EP03 Prime -> EP05 WoF
                    if (wofMode)
                    {
                        wofMode = false;
                        primeMode = false;
                        eocMode = false;
                        Console.WriteLine("[MODE] Switched to EP01 Skeletron (骷髅王) Mode.");
                    }
                    else if (primeMode)
                    {
                        primeMode = false;
                        eocMode = false;
                        wofMode = true;
                        phase = OverlayPhase.Idle;
                        phaseTime = 0;
                        Console.WriteLine("============================================================");
                        Console.WriteLine("[MODE] EP05 Wall of Flesh (血肉墙真实窗口整活) ON!");
                        Console.WriteLine("  [Num 8 / F9] 预开真实 Win11 防火墙窗 | [Num 1..6] 分步控制 | [Num 0] 下一步");
                        Console.WriteLine("============================================================");
                    }
                    else if (!eocMode)
                    {
                        primeMode = false;
                        eocMode = true;
                        phase = OverlayPhase.Idle;
                        phaseTime = 0;
                        Console.WriteLine("============================================================");
                        Console.WriteLine("[MODE] EP02 Eye of Cthulhu (克苏鲁之眼) ON! — 一键连贯全流程");
                        Console.WriteLine("  [Num * / F1]  开演！(一阶段残血 -> 打进二阶段 -> 3秒自动咬弓!)");
                        Console.WriteLine("  [Num 0]       手动分步 (1/5 -> 5/5)   [Num /] 切到 EP03 机械骷髅王");
                        Console.WriteLine("============================================================");
                    }
                    else
                    {
                        QueueCommand("EOC_RESET");
                        eocMode = false;
                        primeMode = true;
                        phase = OverlayPhase.Idle;
                        phaseTime = 0;
                        Console.WriteLine("============================================================");
                        Console.WriteLine("[MODE] EP03 Skeletron Prime (机械骷髅王 4手升级版) ON!");
                        Console.WriteLine("  [Num * / F1]  一键演示：4 手破窗而出 -> 自动开锯把真窗口劈成两半！");
                        Console.WriteLine("  [Num 1 / F2]  破窗而出（原版 4 手 AI）");
                        Console.WriteLine("  [Num 2 / F4]  机械锯把真窗口一锯两半（DWM 60fps 双半窗裂开！）");
                        Console.WriteLine("  [Num 3 / F7]  机械双臂拍合还原窗口   [Num . / F12] 重置");
                        Console.WriteLine("============================================================");
                    }
                }
                else if (wofMode)
                {
                    RECT workR = Win32.GetWorkAreaForWindow(tmlHwnd);
                    if ((pDirector || pNum0 || trigBreakout || trigFileThrow || trigTrash || trigRip || trigDebug || trigCrush) && latestTml != null && !latestTml.WofAssetsExported)
                    {
                        Console.WriteLine("[WARN] 检测到 tModLoader 里的 TerrariaChaosLab 还是旧版（未导出血肉墙贴图）！请双击 sync_mod_to_tmodloader.bat 并在游戏里点 Build + Reload！");
                    }
                    if (trigPrep)
                    {
                        wofCtrl.PrepareFirewallAndAssets(tmlHwnd, mon, workR, (cmd, fi, vx, vy, dmg) => QueueCommand(cmd, fi, vx, vy, dmg));
                    }
                    if (pNum0)
                    {
                        float pOvX = (latestTml != null && latestTml.InWorld)
                            ? (cliOrigin.X - ovX) + (latestTml.PlayerVx / Math.Max(1, latestTml.ScreenW)) * cliR.Width
                            : float.NaN;
                        wofCtrl.TriggerNextStep(tmlHwnd, winR, mon, workR, ovX, ovY, pOvX, (cmd, fi, vx, vy, dmg) => QueueCommand(cmd, fi, vx, vy, dmg), SpawnBurst);
                    }
                    if (trigBreakout || pDirector)
                    {
                        wofCtrl.StartBreakoutFromLeft(tmlHwnd, winR, mon, workR, (cmd, fi, vx, vy, dmg) => QueueCommand(cmd, fi, vx, vy, dmg));
                    }
                    if (trigFileThrow)
                    {
                        float pOvX = (latestTml != null && latestTml.InWorld)
                            ? (cliOrigin.X - ovX) + (latestTml.PlayerVx / Math.Max(1, latestTml.ScreenW)) * cliR.Width
                            : float.NaN;
                        wofCtrl.StartPlayerRooftop(winR, ovX, pOvX, (cmd, fi, vx, vy, dmg) => QueueCommand(cmd, fi, vx, vy, dmg), SpawnBurst);
                    }
                    if (trigTrash)
                    {
                        wofCtrl.StartFirewallShield(tmlHwnd, mon, workR);
                    }
                    if (trigRip)
                    {
                        wofCtrl.TriggerDragLeftOrWhip(tmlHwnd, winR, mon, (cmd, fi, vx, vy, dmg) => QueueCommand(cmd, fi, vx, vy, dmg));
                    }
                    if (trigDebug)
                    {
                        wofCtrl.StartDunkAndHorizontalCrush(winR, mon, ovX, ovY);
                    }
                    if (trigCrush || trigTaunt)
                    {
                        wofCtrl.TriggerGuideRevengeManual((cmd, fi, vx, vy, dmg) => QueueCommand(cmd, fi, vx, vy, dmg));
                    }
                    if (trigReset)
                    {
                        wofCtrl.ResetState(tmlHwnd, tmlTitle, mon, workR, props, (cmd, fi, vx, vy, dmg) => QueueCommand(cmd, fi, vx, vy, dmg), despawn: true);
                        Console.WriteLine("[WOF RESET] 已关闭防火墙窗口、还原泰拉真窗口并重置血肉墙。");
                    }

                    pDirector = pNum0 = trigPrep = trigCal = false;
                    trigBreakout = trigFileThrow = trigTrash = trigRip = trigDebug = trigCrush = trigTaunt = trigReset = false;
                }
                else if (primeMode)
                {
                    if ((pDirector || trigBreakout || trigFileThrow || trigRip || trigDebug || trigCrush || trigTaunt) && !primeCtrl.TexturesLoaded)
                    {
                        Console.WriteLine("[WARN] 还没收到机械骷髅王贴图！请先在 tModLoader 里对 TerrariaChaosLab 点一次 Build + Reload，并进世界！");
                    }
                    if (pDirector)
                    {
                        primeCtrl.StartAutoBeat12(tmlHwnd, splitCtrl, cmd => QueueCommand(cmd));
                    }
                    if (trigBreakout)
                    {
                        primeCtrl.StartBreakout(tmlHwnd, splitCtrl, cmd => QueueCommand(cmd));
                    }
                    if (trigFileThrow)
                    {
                        primeCtrl.StartSawCutWindow(tmlHwnd, splitCtrl, latestTml, cmd => QueueCommand(cmd), autoBrokenFightAfter: true);
                    }
                    if (trigTrash)
                    {
                        primeCtrl.StartHealSplit(tmlHwnd, splitCtrl, cmd => QueueCommand(cmd));
                    }
                    if (trigRip)
                    {
                        primeCtrl.StartErrorCascadeAndWallpaper(tmlHwnd, splitCtrl, primeGags, mon, winR, latestTml, cmd => QueueCommand(cmd), autoChainBeat4: true);
                    }
                    if (trigDebug)
                    {
                        primeCtrl.StartHeroCheatAndEnrageKill(tmlHwnd, splitCtrl, primeGags, latestTml, cmd => QueueCommand(cmd), chainToBreakout: false);
                    }
                    if (trigCrush)
                    {
                        primeCtrl.StartScreenBreakoutFinale(tmlHwnd, overlayHwnd, splitCtrl, primeGags, mon);
                    }
                    if (trigTaunt)
                    {
                        primeCtrl.StartWindowSlamRevenge(tmlHwnd, splitCtrl, winR, cmd => QueueCommand(cmd), chainToBeat4: true, keepPopupsBehind: false);
                    }
                    if (trigCal)
                    {
                        Win32.GetCursorPos(out POINT hcp);
                        if (primeHeroCalStep == 0)
                        {
                            primeGags.HeroCal.GodmodeX = hcp.X;
                            primeGags.HeroCal.GodmodeY = hcp.Y;
                            primeGags.HeroCal.RelGodmodeX = hcp.X - cliOrigin.X;
                            primeGags.HeroCal.RelGodmodeY = hcp.Y - cliOrigin.Y;
                            primeHeroCalStep = 1;
                            Console.WriteLine($"[HERO 校准 1/3] 已记录【无敌模式】图标 = ({hcp.X}, {hcp.Y}) [窗口相对 {hcp.X - cliOrigin.X}, {hcp.Y - cliOrigin.Y}] -> 请把鼠标悬停到【时间菜单】图标再按 [Num 9]");
                        }
                        else if (primeHeroCalStep == 1)
                        {
                            primeGags.HeroCal.TimeBtnX = hcp.X;
                            primeGags.HeroCal.TimeBtnY = hcp.Y;
                            primeGags.HeroCal.RelTimeBtnX = hcp.X - cliOrigin.X;
                            primeGags.HeroCal.RelTimeBtnY = hcp.Y - cliOrigin.Y;
                            primeHeroCalStep = 2;
                            Console.WriteLine($"[HERO 校准 2/3] 已记录【时间菜单】图标 = ({hcp.X}, {hcp.Y}) [窗口相对 {hcp.X - cliOrigin.X}, {hcp.Y - cliOrigin.Y}] -> 请点开时间菜单，把鼠标悬停到【白天/正午】按钮再按 [Num 9]");
                        }
                        else
                        {
                            primeGags.HeroCal.DayBtnX = hcp.X;
                            primeGags.HeroCal.DayBtnY = hcp.Y;
                            primeGags.HeroCal.RelDayBtnX = hcp.X - cliOrigin.X;
                            primeGags.HeroCal.RelDayBtnY = hcp.Y - cliOrigin.Y;
                            primeGags.HeroCal.HasRelative = true;
                            primeGags.HeroCal.Calibrated = true;
                            primeGags.SaveCalibration();
                            primeHeroCalStep = 0;
                            Console.WriteLine($"[HERO 校准 3/3 完成!] 已记录【白天】按钮 = ({hcp.X}, {hcp.Y}) [相对偏移已永久保存，挪动窗口也依然精准！]");
                        }
                    }
                    if (trigReset)
                    {
                        primeHeroCalStep = 0;
                        primeCtrl.ResetState(tmlHwnd, overlayHwnd, tmlTitle, splitCtrl, primeGags, cmd => QueueCommand(cmd), despawn: true);
                        Console.WriteLine("[PRIME RESET] 已恢复完整窗口、关闭弹窗、还原桌面壁纸并清除机械骷髅王。");
                    }

                    pDirector = pNum0 = trigPrep = trigCal = false;
                    trigBreakout = trigFileThrow = trigTrash = trigRip = trigDebug = trigCrush = trigTaunt = trigReset = false;
                }
                else if (eocMode)
                {
                    if (pDirector)
                    {
                        if (eocDirActive)
                        {
                            eocDirActive = false;
                            Console.WriteLine("[EoC DIRECTOR] 已停止自动串联。");
                        }
                        else
                        {
                            eocCtrl.ResetState();
                            eocDirActive = true;
                            eocDirStage = 0;
                            eocDirElapsed = 0;
                            eocDirStageEnterAt = 0;
                            eocDirSawState = false;
                            eocClearWait = 0;
                            QueueCommand("EOC_RESET");
                            QueueCommand("EOC_SPAWN_PRE_PHASE2");
                            Console.WriteLine("============================================================");
                            Console.WriteLine("[EoC 00:00.0] 0/5 克眼已生成在二阶段前一点！打进二阶段后 3 秒自动去咬第 5 格弓！");
                            Console.WriteLine("============================================================");
                        }
                    }
                    else if (eocDirActive && latestTml != null && (now - lastUdpRxTime) < 0.5)
                    {
                        eocDirElapsed += dt;
                        double inStage = eocDirElapsed - eocDirStageEnterAt;
                        string ts = $"{(int)(eocDirElapsed / 60):00}:{eocDirElapsed % 60:00.0}";
                        string st = latestTml!.Eoc.ActionState;

                        if (eocDirStage == 0)
                        {
                            // Wait for player to beat EoC into Phase 2, then 3.0s later bite hotbar slot 5 (no waiting for Servants)!
                            if (latestTml.Eoc.Active && latestTml.Eoc.Phase2)
                            {
                                eocDirSawState = true;
                                eocClearWait += dt;

                                if (eocClearWait >= 3.0)
                                {
                                    eocDirStage = 1;
                                    eocDirStageEnterAt = eocDirElapsed;
                                    eocDirSawState = false;
                                    eocClearWait = 0;
                                    QueueCommand("EOC_EAT_WEAPON");
                                    Console.WriteLine($"[EoC {ts}] 1/5 进入二阶段已满 3 秒！克眼直接去咬第 5 格弓并掉落！");
                                }
                            }
                            else
                            {
                                eocClearWait = 0;
                            }
                        }
                        else if (eocDirStage == 1)
                        {
                            if (st == "EatWeaponApproach" || st == "EatWeaponClang") eocDirSawState = true;
                            else if ((eocDirSawState && inStage > 1.2) || inStage > 3.6)
                            {
                                eocDirStage = 2;
                                eocDirStageEnterAt = eocDirElapsed;
                                eocDirSawState = false;
                                QueueCommand("EOC_MANA_SEQUENCE");
                                Console.WriteLine($"[EoC {ts}] 2/5 蓝星气泡 -> 吃 3 蓝星 -> 间隔连吐 3 发！（你准备左右躲）");
                            }
                        }
                        else if (eocDirStage == 2)
                        {
                            if (st == "ThinkHeartBubble" || st == "EatManaBurstApproach" || st == "EatManaBurstChomp" || st == "SpitManaBurst") eocDirSawState = true;
                            else if ((eocDirSawState && inStage > 2.5) || inStage > 8.5)
                            {
                                eocDirStage = 3;
                                eocDirStageEnterAt = eocDirElapsed;
                                eocDirSawState = false;
                                QueueCommand("EOC_SPIT_SERVANTS");
                                Console.WriteLine($"[EoC {ts}] 3/5 出窗外（不出屏幕）吐 4 只真原版小克眼！正常攻击可打死！");
                            }
                        }
                        else if (eocDirStage == 3)
                        {
                            if (st == "SpitServants") eocDirSawState = true;
                            if (inStage >= 4.2 || (eocDirSawState && st != "SpitServants" && inStage >= 3.0))
                            {
                                eocDirStage = 4;
                                eocDirStageEnterAt = eocDirElapsed;
                                eocDirSawState = false;
                                QueueCommand("EOC_HEART_DASHES");
                                Console.WriteLine($"[EoC {ts}] 4/5 红心气泡 -> 多角度冲吃红心（掉血+受击音效）！-> 你抓住晃2下松手，变绿一口吐一半两口全吐光！");
                            }
                        }
                        else if (eocDirStage == 4)
                        {
                            if (st == "Retching" || st == "Confused" || st == "DashWindup" || st == "Dashing")
                            {
                                if (inStage > 2.0)
                                {
                                    eocDirStage = 5;
                                    eocDirActive = false;
                                    Console.WriteLine("============================================================");
                                    Console.WriteLine($"[EoC {ts}] 5/5 终局自由抓阶段！前3次 ?→??→???，第4次起无眩晕半秒连冲，最后拖进桌面真实回收站（生成 克苏鲁之眼.png）！");
                                    Console.WriteLine("============================================================");
                                }
                            }
                        }
                    }

                    if (pNum0)
                    {
                        switch (eocStep)
                        {
                            case 0:
                                QueueCommand("EOC_EAT_WEAPON");
                                Console.WriteLine("[EoC 1/5] 咬第 5 格弓！手里武器消失并从第 5 格掉出来 -> 完了按 Num 0");
                                break;
                            case 1:
                                QueueCommand("EOC_MANA_SEQUENCE");
                                Console.WriteLine("[EoC 2/5] 蓝星思考气泡 -> 吃 3 颗蓝星 -> 间隔朝你发射 3 发！-> 闪完按 Num 0");
                                break;
                            case 2:
                                QueueCommand("EOC_SPIT_SERVANTS");
                                Console.WriteLine("[EoC 3/5] 飞出窗外释放 4 只真原版小克眼（会进窗正常攻击，可打死）！-> 按 Num 0");
                                break;
                            case 3:
                                QueueCommand("EOC_HEART_DASHES");
                                Console.WriteLine("[EoC 4/5] 红心思考气泡 -> 多角度冲出窗外吃红心！-> 抓住晃2下松手，变绿低头向下吐心！");
                                break;
                            case 4:
                                QueueCommand("EOC_DASH_PLAYER");
                                Console.WriteLine("[EoC 5/5] 降速好抓直线冲刺！-> 连抓几次看 ?→??→???，最后拖进真实回收站（生成 克苏鲁之眼.png）！");
                                break;
                            default:
                                Console.WriteLine("[EoC] 已到 5/5！拖进回收站，或按 [Num .] 重置从 1/5 开始！");
                                break;
                        }
                        if (eocStep < 5) eocStep++;
                    }
                    if (trigBreakout) QueueCommand("EOC_EAT_WEAPON");
                    if (trigFileThrow) QueueCommand("EOC_MANA_SEQUENCE");
                    if (trigTrash) QueueCommand("EOC_SPIT_SERVANTS");
                    if (trigRip) QueueCommand("EOC_HEART_DASHES");
                    if (trigDebug) QueueCommand("EOC_DASH_PLAYER");
                    if (trigCrush) QueueCommand("EOC_RETCH");
                    if (trigTaunt) QueueCommand("EOC_BORDER_RAM");
                    if (trigPrep)
                    {
                        eocCtrl.SendEocPngToRealRecycleBin();
                        QueueCommand("EOC_RECYCLE_BIN");
                    }
                    if (trigCal)
                    {
                        Win32.GetCursorPos(out POINT rcp);
                        props.Config.RecycleBinX = rcp.X;
                        props.Config.RecycleBinY = rcp.Y;
                        props.SaveConfig();
                        Console.WriteLine($"[EoC CAL] Saved Recycle Bin position = ({rcp.X}, {rcp.Y})");
                    }
                    if (trigReset)
                    {
                        eocStep = 0;
                        eocDirActive = false;
                        eocDirStage = 0;
                        eocCtrl.ResetState();
                        if (!string.IsNullOrEmpty(tmlTitle))
                            Win32.SafeSetWindowText(tmlHwnd, tmlTitle);
                        QueueCommand("EOC_RESET");
                    }

                    pDirector = pNum0 = trigPrep = trigCal = false;
                    trigBreakout = trigFileThrow = trigTrash = trigRip = trigDebug = trigCrush = trigTaunt = trigReset = false;
                }

                if (pDirector)
                {
                    if (directorActive)
                    {
                        directorActive = false;
                        Console.WriteLine("[DIRECTOR] Stopped manually. (Press [Num * / F1] to restart or [Num .] to reset)");
                    }
                    else
                    {
                        props.RestoreAllHiddenFiles();
                        props.CloseTauntWindowAndCleanup();
                        if (props.Config.Files.Any(f => !File.Exists(f.DesktopPath)))
                            props.CreateHarmlessDummyFiles();
                        closeBtnRipped = false;
                        xRipArmed = false;
                        xRipDidCapture = false;
                        ripDodgeStage = 0;
                        rippedCloseSprite.Active = false;
                        ragdollArmed = false;
                        slamCount = 0;
                        npHitCount = 0;
                        npPosInit = false;
                        npClosingFlying = false;
                        debris.Clear();
                        debugHud = false;
                        crushAutoHideDebug = false;
                        storyStep = 0;

                        directorActive = true;
                        directorElapsed = 0;
                        directorStage = 1;
                        directorNextAt = 6.0;
                        directorRestoreSeen = false;
                        directorRipStageAt = 0;
                        trigBreakout = true;
                        Console.WriteLine("============================================================");
                        Console.WriteLine("[DIRECTOR 00:00.0] START! (Tight ~45s 8-act ALL-REAL show!)");
                        Console.WriteLine("  1/8 破窗而出！-> 你：朝顶栏开枪（专家难度下还会吐原版诅咒头骨）");
                        Console.WriteLine("============================================================");
                    }
                }
                else if (directorActive)
                {
                    if (pNum0 || trigReset || trigExit)
                    {
                        directorActive = false;
                    }
                    else
                    {
                        directorElapsed += dt;
                        string ts = $"{(int)(directorElapsed / 60):00}:{directorElapsed % 60:00.0}";

                        if (directorStage == 1 && directorElapsed >= directorNextAt)
                        {
                            trigFileThrow = true;
                            directorStage = 2;
                            directorNextAt = directorElapsed + 3.5;
                            Console.WriteLine($"[DIRECTOR {ts}] 2/8 单手抓 高数作业.txt (-88)！");
                        }
                        else if (directorStage == 2 && directorElapsed >= directorNextAt)
                        {
                            trigShake = true;
                            directorStage = 3;
                            directorNextAt = directorElapsed + 4.6;
                            Console.WriteLine($"[DIRECTOR {ts}] 3/8 摇骰盅：双手左右狂晃整个真窗口！");
                        }
                        else if (directorStage == 3 && directorElapsed >= directorNextAt)
                        {
                            trigTrash = true;
                            directorStage = 4;
                            directorNextAt = directorElapsed + 3.8;
                            Console.WriteLine($"[DIRECTOR {ts}] 4/8 双手连砸 神秘压缩包.zip (-120) + 毕业论文 (-160)！");
                            Console.WriteLine("  -> 你：砸完追着右上角 × 移鼠标（骷髅王会亲手拽窗躲 2 次，第 3 次扯飞 ×）！");
                        }
                        else if (directorStage == 4)
                        {
                            if (closeBtnRipped)
                            {
                                directorStage = 5;
                                directorNextAt = directorElapsed + 2.2;
                                Console.WriteLine($"[DIRECTOR {ts}] 5/8 完成！× 已被扯飞！2.2s 后绕左三段挤压");
                            }
                            else if (phase == OverlayPhase.RipCloseAndTug)
                            {
                                directorRipStageAt = directorElapsed + 1.8;
                            }
                            else if (directorElapsed >= directorNextAt && (directorRipStageAt == 0 || directorElapsed >= directorRipStageAt))
                            {
                                trigRip = true;
                                directorRipStageAt = directorElapsed + 1.9;
                                Console.WriteLine($"[DIRECTOR {ts}] 5/8 拽窗躲鼠标阶段 {Math.Min(3, ripDodgeStage + 1)}/3！");
                            }
                        }
                        else if (directorStage == 5 && directorElapsed >= directorNextAt)
                        {
                            trigCrush = true;
                            directorStage = 6;
                            directorRestoreSeen = false;
                            Console.WriteLine($"[DIRECTOR {ts}] 6/8 绕左外侧滑翔 + 三段弹性挤压（-55 / -110 / 69px 夹死 -> 自动恢复）！");
                        }
                        else if (directorStage == 6)
                        {
                            if (phase == OverlayPhase.CrushedLocked && phaseTime >= 1.35 && !directorRestoreSeen)
                            {
                                directorRestoreSeen = true;
                                directorNextAt = directorElapsed + 1.6;
                                Console.WriteLine($"[DIRECTOR {ts}] 窗口已恢复，展示墓碑 1.6s 后右上弹出 菜就多练.txt（避开骷髅王）...");
                            }
                            else if (directorRestoreSeen && directorElapsed >= directorNextAt)
                            {
                                trigTaunt = true;
                                directorStage = 7;
                                directorActive = false;
                                Console.WriteLine("============================================================");
                                Console.WriteLine($"[DIRECTOR {ts}] 7-8/8 右上真记事本 菜就多练.txt 弹出并解锁布偶！交棒反杀！");
                                Console.WriteLine("  -> 你：从左侧拎起骷髅头甩向右侧记事本撞飞，再往底部任务栏狠摔 3 下散架！");
                                Console.WriteLine("============================================================");
                            }
                        }
                    }
                }

                if (pNum0)
                {
                    switch (storyStep)
                    {
                        case 0:
                            trigBreakout = true;
                            Console.WriteLine("[Num 0 -> Act 1/7] BREAKOUT!");
                            break;
                        case 1:
                            trigFileThrow = true;
                            Console.WriteLine("[Num 0 -> Act 2/7] SINGLE THROW 高数作业.txt (-88)!");
                            break;
                        case 2:
                            trigShake = true;
                            Console.WriteLine("[Num 0 -> Act 3/7] WINDOW SHAKE (摇骰盅)!");
                            break;
                        case 3:
                            trigTrash = true;
                            Console.WriteLine("[Num 0 -> Act 4/7] DUAL THROW 神秘压缩包.zip (-120) + 毕业论文 (-160)!");
                            break;
                        case 4:
                            trigRip = true;
                            Console.WriteLine($"[Num 0 -> Act 5/7] DRAG-DODGE + RIP X (pass {Math.Min(3, ripDodgeStage + 1)}/3)!");
                            if (ripDodgeStage < 2) storyStep--;
                            break;
                        case 5:
                            trigCrush = true;
                            Console.WriteLine("[Num 0 -> Act 6/7] SMOOTH 3-PRESS CLAW CRUSH (-55 / -110 / KILL -> Restore)!");
                            break;
                        case 6:
                            trigTaunt = true;
                            Console.WriteLine("[Num 0 -> Act 7/7] Right-side 菜就多练.txt! Grab skull -> smash Notepad & slam bottom 3x!");
                            break;
                        default:
                            Console.WriteLine("[Num 0] Grab Skeletron's skull with your MOUSE! ([Num .] to reset)");
                            break;
                    }
                    if (storyStep < 7) storyStep++;
                }

                if (trigPrep) // F9 / Num 8 / Num +: Create/recreate harmless dummy files anytime!
                {
                    props.CreateHarmlessDummyFiles();
                    activeFileGrabbed = false;
                    activeFileThrown = false;
                    dualGrabbed = false;
                    dualFirstThrown = false;
                    dualSecondThrown = false;
                }

                if (trigCal) // F10 / Num 9: 4-press calibration for 3 real desktop files (NO Recycle Bin!)
                {
                    Win32.GetCursorPos(out POINT cp);
                    if (calStep == 0)
                    {
                        calStep = 1;
                        Console.WriteLine($"[CAL 1/3] Hover over '{props.Config.Files[0].FileName}' (DO NOT CLICK) and press Num 9 / F10!");
                    }
                    else if (calStep >= 1 && calStep <= 3)
                    {
                        int fi = calStep - 1;
                        props.Config.Files[fi].ScreenX = cp.X;
                        props.Config.Files[fi].ScreenY = cp.Y;
                        Console.WriteLine($"  Saved [{calStep}/3] {props.Config.Files[fi].FileName} = ({cp.X},{cp.Y})");
                        if (calStep < 3)
                        {
                            calStep++;
                            Console.WriteLine($"[CAL {calStep}/3] Hover over '{props.Config.Files[calStep - 1].FileName}' and press Num 9 / F10!");
                        }
                        else
                        {
                            props.Config.Calibrated = true;
                            props.SaveConfig();
                            calStep = 0;
                            Console.WriteLine("  [DONE] All 3 desktop file positions saved to real_files.json!");
                        }
                    }
                }

                if (trigBreakout) // F2 / Num 1: Spawn & Breakout (100% vanilla Skeletron AI!)
                {
                    if (phase == OverlayPhase.SideClampCrush || phase == OverlayPhase.CrushedLocked || phase == OverlayPhase.RagdollGrabbed || phase == OverlayPhase.RagdollFree || phase == OverlayPhase.SkeletronShattered)
                        Win32.SetWindowPos(tmlHwnd, IntPtr.Zero, crushOrigWin.Left, crushOrigWin.Top, crushOrigWin.Width, crushOrigWin.Height, SwpMoveResize);

                    phase = OverlayPhase.VanillaBreakout;
                    phaseTime = 0;
                    prevHeadInside = true;
                    debris.Clear();
                    slamCount = 0;
                    Trails.Clear();
                    Win32.SafeSetWindowText(tmlHwnd, "泰拉瑞亚：别想关我！");
                    QueueCommand("SPAWN_BREAKOUT");
                }

                // trigSlam removed (Act 2 打不到吧.txt popup canceled per user request)

                if (trigShake && phase != OverlayPhase.Idle)
                {
                    shakeWinOrig = winR;
                    shakeImpulsesFired = 0;
                    Win32.SafeSetWindowText(tmlHwnd, "泰拉瑞亚：摇晕你！");
                    phase = OverlayPhase.WindowShake;
                    phaseTime = 0;
                }

                if (trigFileThrow) // F4 / Num 2: Single-hand grab & throw 高数作业.txt (-88)!
                {
                    if (phase != OverlayPhase.Idle)
                    {
                        activeFileIdx = 0;
                        activeFileGrabbed = false;
                        activeFileThrown = false;
                        props.EnsureTexturesBuilt();

                        int fx = props.Config.Files[0].ScreenX;
                        activeUseRightHand = fx >= (winR.Left + winR.Right) * 0.5f;
                        Win32.SafeSetWindowText(tmlHwnd, "泰拉瑞亚：这作业归我了");

                        phase = OverlayPhase.FileGrabAndThrow;
                        phaseTime = 0;
                    }
                }

                if (trigTrash) // F7 / Num 3: DUAL-hand grab 神秘压缩包.zip & 毕业论文, throw sequentially (-120 -> -160)!
                {
                    if (phase != OverlayPhase.Idle)
                    {
                        props.EnsureTexturesBuilt();
                        int f1x = props.Config.Files[1].ScreenX;
                        int f2x = props.Config.Files[2].ScreenX;
                        // Assign left-most file to Left hand, right-most file to Right hand (never crosses!)
                        if (f1x <= f2x)
                        {
                            dualLeftFileIdx = 1; dualRightFileIdx = 2;
                            dualLeftThrowsFirst = true;
                        }
                        else
                        {
                            dualLeftFileIdx = 2; dualRightFileIdx = 1;
                            dualLeftThrowsFirst = false;
                        }
                        dualGrabbed = false;
                        dualFirstThrown = false;
                        dualSecondThrown = false;
                        Win32.SafeSetWindowText(tmlHwnd, "泰拉瑞亚：论文也归我了");

                        phase = OverlayPhase.DualFileThrow;
                        phaseTime = 0;
                    }
                }

                void TriggerRipCloseAndTug()
                {
                    if (phase == OverlayPhase.Idle || phase == OverlayPhase.RipCloseAndTug || phase == OverlayPhase.CrushedLocked || closeBtnRipped) return;
                    if (!xRipDidCapture)
                    {
                        xRipDidCapture = true;
                        props.CaptureRealCloseButton(winR);
                    }
                    xRipArmed = false;
                    cursorTugActive = false;
                    cursorTugElapsed = 0;
                    dodgeStartX = winR.Left;
                    dodgeStartY = winR.Top;

                    if (ripDodgeStage == 0)
                    {
                        int leftRoom = winR.Left - ovX;
                        int rightRoom = (ovX + ovW) - winR.Right;
                        int dir = leftRoom >= rightRoom ? -1 : 1;
                        prevDodgeLeft = dir < 0;
                        dodgeTargetX = Math.Clamp(winR.Left + dir * 185, ovX + 20, ovX + ovW - winR.Width - 20);
                        dodgeTargetY = winR.Top;
                        Win32.SafeSetWindowText(tmlHwnd, "泰拉瑞亚：想关游戏？");
                        Console.WriteLine("[BEAT 6-1/3] Dodge #1 away from cursor! Chase X again!");
                    }
                    else if (ripDodgeStage == 1)
                    {
                        // ALWAYS dodge strictly OPPOSITE of Dodge #1!
                        int dir = prevDodgeLeft ? 1 : -1;
                        dodgeTargetX = Math.Clamp(winR.Left + dir * 230, ovX + 20, ovX + ovW - winR.Width - 20);
                        dodgeTargetY = Math.Clamp(winR.Top + 38, ovY + 40, ovY + ovH - winR.Height - 56);
                        Win32.SafeSetWindowText(tmlHwnd, "泰拉瑞亚：又扑空了哈哈");
                        Console.WriteLine("[BEAT 6-2/3] Dodge #2 OPPOSITE side! Chase X one more time!");
                    }
                    else
                    {
                        dodgeTargetX = winR.Left;
                        dodgeTargetY = winR.Top;
                        Win32.SafeSetWindowText(tmlHwnd, "泰拉瑞亚：关闭键？没了 :)");
                        Console.WriteLine("[BEAT 6-3/3] NO more dodging — RIGHT hand rips real X off!");
                    }

                    phase = OverlayPhase.RipCloseAndTug;
                    phaseTime = 0;
                }

                if (trigRip) // F11 / Num 4: Beat 4 manual trigger
                {
                    TriggerRipCloseAndTug();
                }

                if (trigDebug) // F5 / Num 5: Debug HUD toggle
                {
                    debugHud = !debugHud;
                    Console.WriteLine($"[Debug HUD] = {debugHud}");
                    if (debugHud)
                    {
                        Console.WriteLine($"     Ov=({ovX},{ovY}) {ovW}x{ovH} | CliOrigin=({cliOrigin.X},{cliOrigin.Y}) {cliR.Width}x{cliR.Height} | TmlScreen={latestTml?.ScreenW}x{latestTml?.ScreenH} Zoom={latestTml?.ZoomX:F2}x | HeadV=({latestTml?.HeadVx:F1},{latestTml?.HeadVy:F1})");
                    }
                }

                if (trigCrush) // F3 / Num 6: Smooth LEFT-CLAW 3-Press Elastic Crush (-55 -> pull -> -110 -> pull -> 69px KILL!)
                {
                    if (phase != OverlayPhase.SideClampCrush && phase != OverlayPhase.CrushedLocked)
                    {
                        cursorTugActive = false;
                        crushOrigWin = winR;
                        origWinRect = winR;
                        origChromeH = Math.Max(0, crushOrigWin.Height - cliR.Height);
                        crushCenterY = crushOrigWin.Top + crushOrigWin.Height * 0.5f;
                        crushMinH = Math.Max(68, origChromeH + 30);

                        int h0 = crushOrigWin.Height;
                        crushH1 = Math.Max(crushMinH + 140, (int)(h0 * 0.54f));
                        crushH1Pull = Math.Max(crushH1 + 60, (int)(h0 * 0.67f));
                        crushH2 = Math.Max(crushMinH + 55, (int)(h0 * 0.27f));
                        crushH2Pull = Math.Max(crushH2 + 60, (int)(h0 * 0.42f));

                        // Leave generous room on the LEFT outside the window so skull + curved claw arms never clip off-screen!
                        crushWinLeft = Math.Max(ovX + 315, crushOrigWin.Left);
                        if (crushWinLeft + crushOrigWin.Width > ovX + ovW - 18)
                            crushWinLeft = Math.Max(ovX + 240, ovX + ovW - crushOrigWin.Width - 18);

                        lockedCrushH = h0;
                        crushStartWinLeft = crushOrigWin.Left;
                        crushCapturedStart = false;
                        crushHit1Fired = false;
                        crushHit2Fired = false;
                        crushHit3Fired = false;

                        phase = OverlayPhase.SideClampCrush;
                        phaseTime = 0;
                        Console.WriteLine($"[CLAW CRUSH] Head LEFT + Top/Bottom claw! {h0} -> {crushH1} -> {crushH1Pull} -> {crushH2} -> {crushH2Pull} -> {crushMinH}px KILL!");
                    }
                }

                if (trigTaunt) // F8 / Num 7: Create REAL Desktop\菜就多练.txt strictly RIGHT of Skeletron (zero overlap!) + arm Ragdoll!
                {
                    int skeleRightScreenX = Math.Max(winR.Left + 80, ovX + (int)Clamp((winR.Left - ovX) - 135f, 90f, ovW - 90f) + 210);
                    Console.WriteLine($"[Beat 7] Creating real 菜就多练.txt strictly right of X={skeleRightScreenX} (ZERO overlap with Skeletron!)");
                    props.CreateTauntFileAndOpenNotepad(new RECT { Left = ovX, Top = ovY, Right = ovX + ovW, Bottom = ovY + ovH }, skeleRightScreenX, () => QueueCommand("SOUND_TICK"));
                    ragdollArmed = true;
                    slamCount = 0;
                    npHitCount = 0;
                    npKnockVel = Vector2.Zero;
                    npPosInit = false;
                    npClosingFlying = false;
                    npFlyTimer = 0;
                    reassertOverlayAt = now + 1.05; // Reassert overlay HWND_TOPMOST AFTER Notepad opens so skull renders IN FRONT of Notepad!
                    debris.Clear();
                    shatterReopenStarted = false;
                }

                if (trigReset) // F12 / Num . : Global Reset / Emergency Escape!
                {
                    Console.WriteLine("[RESET] Global reset complete (Num 0 back to Step 1/8)!");
                    FullReset(despawnBoss: false);
                }

                if (trigExit) // F6 / Num - : Restore & Exit
                {
                    Console.WriteLine("[EXIT] Restoring everything & exiting Overlay!");
                    if (primeMode)
                    {
                        primeCtrl.ResetState(tmlHwnd, overlayHwnd, tmlTitle, splitCtrl, primeGags, cmd => QueueCommand(cmd), despawn: true);
                    }
                    else if (eocMode)
                    {
                        eocCtrl.ResetState();
                        QueueCommand("EOC_DESPAWN");
                    }
                    else
                    {
                        FullReset(despawnBoss: true);
                    }
                    break;
                }

                // Auto-trigger Beat 6 dodges & rip when mouse approaches real Win11 X close button (<95px)!
                if (xRipArmed && !closeBtnRipped && phase == OverlayPhase.VanillaBreakout)
                {
                    Win32.GetCursorPos(out POINT mpCheck);
                    float bx = winR.Right - 30f;
                    float by = winR.Top + 16f;
                    if (Vector2.Distance(new Vector2(mpCheck.X, mpCheck.Y), new Vector2(bx, by)) < 95f)
                    {
                        TriggerRipCloseAndTug();
                    }
                }

                // 5. Refresh live window rect helpers
                void RefreshWinRects()
                {
                    Win32.GetWindowRect(tmlHwnd, out winR);
                    Win32.GetClientRect(tmlHwnd, out cliR);
                    cliOrigin = new POINT { X = 0, Y = 0 };
                    Win32.ClientToScreen(tmlHwnd, ref cliOrigin);
                }

                // 6. Screen shake & hit flash update
                if (hitFlashTimer > 0f) hitFlashTimer -= dt;

                // Track global mouse velocity (for whipping/spinning Skeletron ragdoll!)
                Win32.GetCursorPos(out POINT rawMp);
                Vector2 mouseOv = new(rawMp.X - ovX, rawMp.Y - ovY);
                Vector2 instMouseVel = (mouseOv - prevMouseOv) / MathF.Max(dt, 0.001f);
                prevMouseOv = mouseOv;
                smoothMouseVel = Vector2.Lerp(smoothMouseVel, instMouseVel, 0.42f);
                bool mouseDown = (Win32.GetAsyncKeyState(0x01) & 0x8000) != 0; // VK_LBUTTON

                if (shakeTime > 0f && !splitCtrl.IsActive && !wofMode)
                {
                    shakeTime -= dt;
                    int sx = shakeTime > 0f ? (int)MathF.Round((float)(Rng.NextDouble() * 2.0 - 1.0) * shakeAmp * MathF.Min(1f, shakeTime / 0.22f)) : 0;
                    int sy = shakeTime > 0f ? (int)MathF.Round((float)(Rng.NextDouble() * 2.0 - 1.0) * shakeAmp * 0.6f * MathF.Min(1f, shakeTime / 0.22f)) : 0;

                    if (phase == OverlayPhase.SideClampCrush || phase == OverlayPhase.CrushedLocked || phase == OverlayPhase.RagdollGrabbed || phase == OverlayPhase.RagdollFree)
                    {
                        int curTop = (int)MathF.Round(crushCenterY - lockedCrushH * 0.5f);
                        Win32.SetWindowPos(tmlHwnd, IntPtr.Zero, crushWinLeft + sx, curTop, crushOrigWin.Width, lockedCrushH, SwpMoveResize);
                    }
                    else if (phase != OverlayPhase.RipCloseAndTug && phase != OverlayPhase.WindowShake && phase != OverlayPhase.WindowSlam && phase != OverlayPhase.SkeletronShattered)
                    {
                        Win32.SetWindowPos(tmlHwnd, IntPtr.Zero, origWinRect.Left + sx, origWinRect.Top + sy, origWinRect.Width, origWinRect.Height, SwpMoveResize);
                    }
                    RefreshWinRects();
                }
                else if (splitCtrl.IsActive || wofMode)
                {
                    // Never let Skeletron's origWinRect shake snapback fight EP03 split or EP05 Wall of Flesh window control!
                    if (shakeTime > 0f) shakeTime = MathF.Max(0f, shakeTime - dt);
                }

                // 7. Compute coordinate transforms
                float winLeft = winR.Left - ovX;
                float winTop = winR.Top - ovY;
                float winRight = winR.Right - ovX;
                float winBottom = winR.Bottom - ovY;
                float winCenterX = (winLeft + winRight) * 0.5f;

                float clientCenterX = (cliOrigin.X + cliR.Width * 0.5f) - ovX;
                float clientCenterY = (cliOrigin.Y + cliR.Height * 0.5f) - ovY;

                int screenW = latestTml?.ScreenW > 0 ? latestTml.ScreenW : Math.Max(1, cliR.Width);
                int screenH = latestTml?.ScreenH > 0 ? latestTml.ScreenH : Math.Max(1, cliR.Height);
                float zoomX = latestTml?.ZoomX > 0.1f ? latestTml.ZoomX : 1.0f;
                float clientScaleX = screenW > 0 ? (float)cliR.Width / screenW : 1.0f;
                float clientScaleY = screenH > 0 ? (float)cliR.Height / screenH : 1.0f;

                Vector2 ViewportToOverlay(float vx, float vy) =>
                    new(clientCenterX + (vx - screenW * 0.5f) * clientScaleX,
                        clientCenterY + (vy - screenH * 0.5f) * clientScaleY);

                Vector2 OverlayToViewport(float sx, float sy) =>
                    new((sx - clientCenterX) / clientScaleX + screenW * 0.5f,
                        (sy - clientCenterY) / clientScaleY + screenH * 0.5f);

                bool hasFreshTml = latestTml != null && (now - lastUdpRxTime) < 0.5;

                // 8. Consume incoming tML border/hit events -> crisp external VFX!
                if (hasFreshTml && latestTml!.Events.Count > 0)
                {
                    foreach (var ev in latestTml.Events)
                    {
                        if (ev.EventId <= lastSeenEventId) continue;
                        lastSeenEventId = ev.EventId;
                        Vector2 ep = ViewportToOverlay(ev.Vx, ev.Vy);
                        switch (ev.Kind)
                        {
                            case "glass_bounce":
                                SpawnBurst(ep.X, winTop + 4f, 10, "glass");
                                break;
                            case "skull_fire":
                                SpawnBurst(ep.X, ep.Y, 16, "purple");
                                break;
                            case "file_hit":
                                SpawnBurst(ep.X, ep.Y, 44, "paper");
                                SpawnBurst(ep.X, ep.Y, 22, "blood");
                                shakeTime = 0.22f;
                                shakeAmp = ev.FileIndex == 1 ? 14f : 10f;
                                break;
                            default:
                                if (ev.Kind == "eoc_bite_title")
                                {
                                    string baseTitle = string.IsNullOrEmpty(tmlTitle) ? "泰拉瑞亚：别想关我！" : tmlTitle;
                                    int keep = ev.FileIndex switch
                                    {
                                        1 => Math.Max(4, (int)MathF.Ceiling(baseTitle.Length * 0.62f)),
                                        2 => Math.Max(2, (int)MathF.Ceiling(baseTitle.Length * 0.30f)),
                                        _ => 0
                                    };
                                    Win32.SafeSetWindowText(tmlHwnd, keep > 0 ? baseTitle[..Math.Min(keep, baseTitle.Length)] : " ");
                                }
                                if (ev.Kind.StartsWith("eoc_", StringComparison.Ordinal))
                                    eocCtrl.HandleBorderEvent(ev, ep, SpawnBurst, ref shakeTime, ref shakeAmp);
                                if (wofMode && ev.Kind.StartsWith("wof_", StringComparison.Ordinal))
                                    wofCtrl.HandleBorderEvent(ev, ep, tmlHwnd, winR, mon, Win32.GetWorkAreaForWindow(tmlHwnd), (cmd, fi, vx, vy, dmg) => QueueCommand(cmd, fi, vx, vy, dmg), SpawnBurst, ref shakeTime, ref shakeAmp);
                                break;
                        }
                    }
                }

                // 9. Advance active choreography phase & compute Boss target coordinates
                bool breakoutMode = phase != OverlayPhase.Idle;
                bool bossTakeover = false;
                bool headSpin = false;
                bool crushLockActive = false;
                int crushStage = 0;

                float desiredHoverOvY = Clamp(winTop - 105f, 75f, ovH - 120f);
                Vector2 targetHeadOv = new(winCenterX, desiredHoverOvY);
                Vector2 targetLeftOv = new(winCenterX - 180f, winTop - 10f);
                Vector2 targetRightOv = new(winCenterX + 180f, winTop - 10f);
                float targetLeftRot = 0.15f;
                float targetRightRot = -0.15f;

                if (phase == OverlayPhase.VanillaBreakout)
                {
                    // Detect head breaking UP through real Win11 title bar
                    if (hasFreshTml && latestTml!.HeadActive)
                    {
                        Vector2 headScreen = ViewportToOverlay(latestTml.HeadVx, latestTml.HeadVy);
                        bool headInside = headScreen.Y > winTop + 15f;
                        if (prevHeadInside && !headInside && (now - lastBorderImpactTime) > 1.2)
                        {
                            lastBorderImpactTime = now;
                            QueueCommand("IMPACT_TITLEBAR");
                            shakeTime = 0.26f;
                            shakeAmp = 12f;
                            SpawnBurst(headScreen.X, winTop + 4f, 52, "bone");
                            SpawnBurst(headScreen.X, winTop + 4f, 20, "glass");
                        }
                        prevHeadInside = headInside;
                    }
                }
                else if (phase == OverlayPhase.WindowSlam)
                {
                    bossTakeover = true;
                    int origH = slamWinOrig.Height;
                    int origBottom = slamWinOrig.Bottom;
                    int slamDrop = Math.Min(135, Math.Max(70, origH - 260));
                    int desiredH = origH;

                    // 0.00-0.45s: Both hands raise up over the Win11 title bar; 0.45-0.68s: SLAM DOWN 135px!;
                    // 0.68-0.84s: Impact hold; 0.84-1.40s: Elastic bounce back up; 2.15s: Resume vanilla combat!
                    if (phaseTime < 0.45)
                    {
                        float k = EaseOutCubic((float)(phaseTime / 0.45));
                        targetHeadOv = new Vector2(winCenterX, desiredHoverOvY - 38f * k);
                        targetLeftOv = new Vector2(winCenterX - 185f, winTop - 10f - 95f * k);
                        targetRightOv = new Vector2(winCenterX + 185f, winTop - 10f - 95f * k);
                        targetLeftRot = -0.35f * k;
                        targetRightRot = 0.35f * k;
                    }
                    else if (phaseTime < 0.68)
                    {
                        float k = EaseInCubic((float)((phaseTime - 0.45) / 0.23));
                        desiredH = (int)MathF.Round(Lerp(origH, origH - slamDrop, k));
                        targetHeadOv = new Vector2(winCenterX, desiredHoverOvY + slamDrop * 0.45f * k);
                        targetLeftOv = new Vector2(winCenterX - 175f, winTop - 6f);
                        targetRightOv = new Vector2(winCenterX + 175f, winTop - 6f);
                        targetLeftRot = 0.12f;
                        targetRightRot = -0.12f;
                    }
                    else if (phaseTime < 0.84)
                    {
                        desiredH = origH - slamDrop;
                        if (!slamImpactFired)
                        {
                            slamImpactFired = true;
                            QueueCommand("WINDOW_IMPULSE", 0, 0f, 8.5f);
                            shakeTime = 0.26f;
                            shakeAmp = 14f;
                            SpawnBurst(winCenterX - 165f, winTop + 4f, 22, "glass");
                            SpawnBurst(winCenterX + 165f, winTop + 4f, 22, "glass");
                            SpawnBurst(winCenterX, winTop + 6f, 24, "bone");
                        }
                        targetHeadOv = new Vector2(winCenterX, winTop - 75f);
                        targetLeftOv = new Vector2(winCenterX - 175f, winTop - 6f);
                        targetRightOv = new Vector2(winCenterX + 175f, winTop - 6f);
                    }
                    else if (phaseTime < 1.40)
                    {
                        float k = EaseOutCubic((float)((phaseTime - 0.84) / 0.56));
                        float bounce = MathF.Sin(k * MathF.PI * 2f) * (1f - k) * 18f;
                        desiredH = (int)MathF.Round(Clamp(Lerp(origH - slamDrop, origH, k) + bounce, 220f, origH + 12f));
                        targetHeadOv = new Vector2(winCenterX, Lerp(winTop - 75f, desiredHoverOvY, k));
                        targetLeftOv = new Vector2(winCenterX - 180f, winTop - 12f);
                        targetRightOv = new Vector2(winCenterX + 180f, winTop - 12f);
                    }
                    else
                    {
                        desiredH = origH;
                        if (phaseTime >= 2.10)
                        {
                            phase = OverlayPhase.VanillaBreakout;
                            phaseTime = 0;
                        }
                    }

                    int newTop = origBottom - desiredH;
                    Win32.SetWindowPos(tmlHwnd, IntPtr.Zero, slamWinOrig.Left, newTop, slamWinOrig.Width, desiredH, SwpMoveResize);
                    RefreshWinRects();
                    origWinRect = winR;
                    crushOrigWin = winR;
                    winLeft = winR.Left - ovX; winTop = winR.Top - ovY;
                    winRight = winR.Right - ovX; winBottom = winR.Bottom - ovY;
                    winCenterX = (winLeft + winRight) * 0.5f;
                }
                else if (phase == OverlayPhase.WindowShake)
                {
                    bossTakeover = true;
                    headSpin = phaseTime >= 0.45 && phaseTime < 2.85;
                    int newLeft = shakeWinOrig.Left;

                    if (phaseTime < 0.45)
                    {
                        // Hands sweep out to grip the LEFT and RIGHT edges of the real Win11 window!
                        float k = EaseOutCubic((float)(phaseTime / 0.45));
                        targetLeftOv = Vector2.Lerp(new Vector2(winCenterX - 180f, winTop - 12f), new Vector2(winLeft - 8f, winTop + winR.Height * 0.42f), k);
                        targetRightOv = Vector2.Lerp(new Vector2(winCenterX + 180f, winTop - 12f), new Vector2(winRight + 8f, winTop + winR.Height * 0.42f), k);
                        targetHeadOv = new Vector2(winCenterX, desiredHoverOvY);
                        targetLeftRot = Lerp(0f, -1.45f, k);
                        targetRightRot = Lerp(0f, 1.45f, k);
                    }
                    else if (phaseTime < 2.85)
                    {
                        // Shake ENTIRE real Win11 window left/right like a maraca! (3 full cycles)
                        float t = (float)(phaseTime - 0.45);
                        float envelope = MathF.Sin(Clamp(t / 2.4f, 0f, 1f) * MathF.PI);
                        float offset = MathF.Sin(t * 9.8f) * 125f * (0.45f + 0.55f * envelope);
                        newLeft = Math.Clamp(shakeWinOrig.Left + (int)MathF.Round(offset), ovX + 20, ovX + ovW - shakeWinOrig.Width - 20);

                        // Sync player inertial impulse EXACTLY to sin(t * 9.8f) half-cycle reversals!
                        float halfPeriod = MathF.PI / 9.8f;
                        int wantStep = (int)(t / halfPeriod);
                        if (wantStep > shakeImpulsesFired && wantStep <= 6)
                        {
                            shakeImpulsesFired = wantStep;
                            float dirSign = (wantStep % 2 == 1) ? -1f : 1f;
                            QueueCommand("WINDOW_IMPULSE", 0, dirSign * 12.5f, -3.0f);
                            SpawnBurst(dirSign < 0 ? winLeft : winRight, winTop + winR.Height * 0.45f, 14, "glass");
                        }

                        targetHeadOv = new Vector2(winCenterX, desiredHoverOvY - 12f);
                        targetLeftOv = new Vector2(winLeft - 8f, winTop + winR.Height * 0.42f);
                        targetRightOv = new Vector2(winRight + 8f, winTop + winR.Height * 0.42f);
                        targetLeftRot = -1.45f;
                        targetRightRot = 1.45f;
                    }
                    else
                    {
                        float k = EaseOutCubic((float)((phaseTime - 2.85) / 0.50));
                        newLeft = (int)MathF.Round(Lerp(winR.Left, shakeWinOrig.Left, k));
                        targetHeadOv = new Vector2(winCenterX, desiredHoverOvY);
                        targetLeftOv = Vector2.Lerp(new Vector2(winLeft - 8f, winTop + winR.Height * 0.42f), new Vector2(winCenterX - 180f, winTop - 12f), k);
                        targetRightOv = Vector2.Lerp(new Vector2(winRight + 8f, winTop + winR.Height * 0.42f), new Vector2(winCenterX + 180f, winTop - 12f), k);
                        targetLeftRot = Lerp(-1.45f, 0f, k);
                        targetRightRot = Lerp(1.45f, 0f, k);
                        if (phaseTime >= 3.35)
                        {
                            Win32.SetWindowPos(tmlHwnd, IntPtr.Zero, shakeWinOrig.Left, shakeWinOrig.Top, shakeWinOrig.Width, shakeWinOrig.Height, SwpMoveResize);
                            RefreshWinRects();
                            origWinRect = winR;
                            crushOrigWin = winR;
                            phase = OverlayPhase.VanillaBreakout;
                            phaseTime = 0;
                        }
                    }

                    Win32.SetWindowPos(tmlHwnd, IntPtr.Zero, newLeft, shakeWinOrig.Top, shakeWinOrig.Width, shakeWinOrig.Height, SwpMoveResize);
                    RefreshWinRects();
                    origWinRect = winR;
                    crushOrigWin = winR;
                    winLeft = winR.Left - ovX; winTop = winR.Top - ovY;
                    winRight = winR.Right - ovX; winBottom = winR.Bottom - ovY;
                    winCenterX = (winLeft + winRight) * 0.5f;
                }
                else if (phase == OverlayPhase.FileGrabAndThrow && activeFileIdx >= 0 && activeFileIdx < RealDesktopProps.FileCount)
                {
                    bossTakeover = true;
                    var slot = props.Config.Files[activeFileIdx];
                    Vector2 fileOv = new(Clamp(slot.ScreenX - ovX, 60f, ovW - 60f), Clamp(slot.ScreenY - ovY, 60f, ovH - 80f));
                    Vector2 windupOv = new(Clamp(fileOv.X + (activeUseRightHand ? 80f : -80f), 95f, ovW - 95f), Clamp(fileOv.Y - 90f, 80f, ovH - 120f));
                    Vector2 releaseOv = new(winCenterX + (activeUseRightHand ? 90f : -90f), winTop - 16f);

                    targetHeadOv = new Vector2(Lerp(winCenterX, fileOv.X, 0.35f), desiredHoverOvY);
                    Vector2 idleHandOv = activeUseRightHand
                        ? new Vector2(winCenterX - 180f, winTop - 12f)
                        : new Vector2(winCenterX + 180f, winTop - 12f);

                    Vector2 grabHandOv;
                    float grabRot;
                    if (phaseTime < 0.42)
                    {
                        float k = EaseOutCubic((float)(phaseTime / 0.42));
                        grabHandOv = Vector2.Lerp(idleHandOv, fileOv, k);
                        grabRot = 0.25f * MathF.Sin((float)phaseTime * 10f);
                    }
                    else if (phaseTime < 0.85)
                    {
                        if (!activeFileGrabbed)
                        {
                            activeFileGrabbed = true;
                            props.GrabRealFileFromDesktop(activeFileIdx);
                            QueueCommand("GRAB_FILE", activeFileIdx);
                            SpawnBurst(fileOv.X, fileOv.Y, 18, "paper");
                        }
                        float k = EaseOutCubic((float)((phaseTime - 0.42) / 0.43));
                        grabHandOv = Vector2.Lerp(fileOv, windupOv, k);
                        grabRot = activeUseRightHand ? -0.55f : 0.55f;
                        activeFileHoldPos = grabHandOv;
                    }
                    else if (phaseTime < 1.05)
                    {
                        float k = EaseInCubic((float)((phaseTime - 0.85) / 0.20));
                        grabHandOv = Vector2.Lerp(windupOv, releaseOv, k);
                        grabRot = activeUseRightHand ? 0.65f : -0.65f;
                        activeFileHoldPos = grabHandOv;
                    }
                    else
                    {
                        if (!activeFileThrown)
                        {
                            activeFileThrown = true;
                            Vector2 throwVp = OverlayToViewport(releaseOv.X, releaseOv.Y + 24f);
                            QueueCommand("THROW_FILE", activeFileIdx, throwVp.X, throwVp.Y, slot.Damage);
                            shakeTime = 0.16f;
                            shakeAmp = 7f;
                            SpawnBurst(releaseOv.X, winTop + 6f, 16, "glass");
                        }
                        grabHandOv = releaseOv;
                        grabRot = 0f;
                        if (phaseTime >= 1.35)
                        {
                            phase = OverlayPhase.VanillaBreakout;
                            phaseTime = 0;
                        }
                    }

                    if (activeUseRightHand)
                    {
                        targetLeftOv = idleHandOv; targetRightOv = grabHandOv;
                        targetLeftRot = 0.2f; targetRightRot = grabRot;
                    }
                    else
                    {
                        targetRightOv = idleHandOv; targetLeftOv = grabHandOv;
                        targetRightRot = -0.2f; targetLeftRot = grabRot;
                    }
                }
                else if (phase == OverlayPhase.DualFileThrow)
                {
                    bossTakeover = true;
                    var leftSlot = props.Config.Files[dualLeftFileIdx];
                    var rightSlot = props.Config.Files[dualRightFileIdx];

                    Vector2 lFileOv = new(Clamp(leftSlot.ScreenX - ovX, 65f, ovW - 65f), Clamp(leftSlot.ScreenY - ovY, 65f, ovH - 80f));
                    Vector2 rFileOv = new(Clamp(rightSlot.ScreenX - ovX, 65f, ovW - 65f), Clamp(rightSlot.ScreenY - ovY, 65f, ovH - 80f));
                    Vector2 lLiftOv = new(Clamp(lFileOv.X - 30f, 95f, ovW - 95f), Clamp(lFileOv.Y - 95f, 80f, ovH - 120f));
                    Vector2 rLiftOv = new(Clamp(rFileOv.X + 30f, 95f, ovW - 95f), Clamp(rFileOv.Y - 95f, 80f, ovH - 120f));
                    Vector2 lReleaseOv = new(winCenterX - 95f, winTop - 16f);
                    Vector2 rReleaseOv = new(winCenterX + 95f, winTop - 16f);

                    Vector2 lStartOv = new(winCenterX - 180f, winTop - 12f);
                    Vector2 rStartOv = new(winCenterX + 180f, winTop - 12f);

                    // Head watches between the two grabbed files, grinning!
                    targetHeadOv = new Vector2(Lerp(winCenterX, (lFileOv.X + rFileOv.X) * 0.5f, 0.28f), desiredHoverOvY);

                    if (phaseTime < 0.45)
                    {
                        // 0.00-0.45s: Both hands shoot out together to grab both real desktop files!
                        float k = EaseOutCubic((float)(phaseTime / 0.45));
                        targetLeftOv = Vector2.Lerp(lStartOv, lFileOv, k);
                        targetRightOv = Vector2.Lerp(rStartOv, rFileOv, k);
                        targetLeftRot = 0.25f * MathF.Sin((float)phaseTime * 10f);
                        targetRightRot = -0.25f * MathF.Sin((float)phaseTime * 10f);
                    }
                    else if (phaseTime < 1.30)
                    {
                        // 0.45-1.30s (0.85s hold!): Both real icons vanish off Desktop; hold both up clearly for mobile readers!
                        if (!dualGrabbed)
                        {
                            dualGrabbed = true;
                            props.GrabRealFileFromDesktop(dualLeftFileIdx);
                            props.GrabRealFileFromDesktop(dualRightFileIdx);
                            QueueCommand("GRAB_FILE", dualLeftFileIdx);
                            SpawnBurst(lFileOv.X, lFileOv.Y, 18, "paper");
                            SpawnBurst(rFileOv.X, rFileOv.Y, 18, "paper");
                        }
                        float k = EaseOutCubic((float)Math.Min(1.0, (phaseTime - 0.45) / 0.45));
                        float wob = MathF.Sin((float)phaseTime * 30f) * 5f;
                        targetLeftOv = Vector2.Lerp(lFileOv, lLiftOv, k) + new Vector2(wob, 0f);
                        targetRightOv = Vector2.Lerp(rFileOv, rLiftOv, k) + new Vector2(-wob, 0f);
                        dualLeftHoldPos = targetLeftOv;
                        dualRightHoldPos = targetRightOv;
                        targetLeftRot = 0.45f;
                        targetRightRot = -0.45f;
                    }
                    else if (phaseTime < 1.54)
                    {
                        // 1.30-1.54s: First hand whips 神秘压缩包.zip straight into window!
                        float k = EaseInCubic((float)((phaseTime - 1.30) / 0.24));
                        if (dualLeftThrowsFirst)
                        {
                            targetLeftOv = Vector2.Lerp(lLiftOv, lReleaseOv, k);
                            targetRightOv = rLiftOv + new Vector2(0f, MathF.Sin((float)phaseTime * 20f) * 6f);
                            targetLeftRot = -0.55f; targetRightRot = -0.45f;
                        }
                        else
                        {
                            targetRightOv = Vector2.Lerp(rLiftOv, rReleaseOv, k);
                            targetLeftOv = lLiftOv + new Vector2(0f, MathF.Sin((float)phaseTime * 20f) * 6f);
                            targetRightRot = 0.55f; targetLeftRot = 0.45f;
                        }
                        dualLeftHoldPos = targetLeftOv;
                        dualRightHoldPos = targetRightOv;
                    }
                    else if (phaseTime < 1.86)
                    {
                        // Release throw #1 (神秘压缩包.zip -> -120!)
                        if (!dualFirstThrown)
                        {
                            dualFirstThrown = true;
                            int fIdx = dualLeftThrowsFirst ? dualLeftFileIdx : dualRightFileIdx;
                            Vector2 rel = dualLeftThrowsFirst ? lReleaseOv : rReleaseOv;
                            Vector2 vp = OverlayToViewport(rel.X, rel.Y + 24f);
                            QueueCommand("THROW_FILE", fIdx, vp.X, vp.Y, fIdx == 1 ? 120 : 160);
                            shakeTime = 0.18f; shakeAmp = 9f;
                            SpawnBurst(rel.X, winTop + 6f, 18, "glass");
                        }
                        // Second hand winds & whips 毕业论文 straight into window!
                        float k = EaseInCubic((float)((phaseTime - 1.62) / 0.24));
                        if (dualLeftThrowsFirst)
                        {
                            targetLeftOv = lReleaseOv;
                            targetRightOv = Vector2.Lerp(rLiftOv, rReleaseOv, Math.Max(0f, k));
                            targetLeftRot = 0f; targetRightRot = 0.60f;
                        }
                        else
                        {
                            targetRightOv = rReleaseOv;
                            targetLeftOv = Vector2.Lerp(lLiftOv, lReleaseOv, Math.Max(0f, k));
                            targetRightRot = 0f; targetLeftRot = -0.60f;
                        }
                        dualLeftHoldPos = targetLeftOv;
                        dualRightHoldPos = targetRightOv;
                    }
                    else
                    {
                        // Release throw #2 (毕业论文 -> -160!)
                        if (!dualSecondThrown)
                        {
                            dualSecondThrown = true;
                            int fIdx = dualLeftThrowsFirst ? dualRightFileIdx : dualLeftFileIdx;
                            Vector2 rel = dualLeftThrowsFirst ? rReleaseOv : lReleaseOv;
                            Vector2 vp = OverlayToViewport(rel.X, rel.Y + 24f);
                            QueueCommand("THROW_FILE", fIdx, vp.X, vp.Y, fIdx == 2 ? 160 : 120);
                            shakeTime = 0.22f; shakeAmp = 12f;
                            SpawnBurst(rel.X, winTop + 6f, 24, "glass");
                        }
                        targetLeftOv = lReleaseOv;
                        targetRightOv = rReleaseOv;
                        targetLeftRot = 0f;
                        targetRightRot = 0f;

                        if (phaseTime >= 2.25)
                        {
                            xRipArmed = true;
                            Console.WriteLine("[READY] Both files thrown! Chase X close button 3x (or wait for Auto-Director)!");
                            phase = OverlayPhase.VanillaBreakout;
                            phaseTime = 0;
                        }
                    }
                }
                else if (phase == OverlayPhase.RipCloseAndTug)
                {
                    bossTakeover = true;
                    cursorTugActive = false;

                    if (ripDodgeStage < 2)
                    {
                        // Tease #1 and #2: Skeletron physically GRABS the window border & YANKS the real Win11 window away from cursor!
                        bool dodgeLeft = dodgeTargetX < dodgeStartX;
                        headSpin = false;

                        if (phaseTime >= 0.14)
                        {
                            float k = EaseOutCubic((float)Math.Min(1.0, (phaseTime - 0.14) / 0.38));
                            int newX = (int)MathF.Round(Lerp(dodgeStartX, dodgeTargetX, k));
                            int newY = (int)MathF.Round(Lerp(dodgeStartY, dodgeTargetY, k));
                            Win32.SetWindowPos(tmlHwnd, IntPtr.Zero, newX, newY, winR.Width, winR.Height, SwpMoveResize);
                            RefreshWinRects();
                            origWinRect = winR;
                            crushOrigWin = winR;
                            winLeft = winR.Left - ovX; winTop = winR.Top - ovY;
                            winRight = winR.Right - ovX; winBottom = winR.Bottom - ovY;
                            winCenterX = (winLeft + winRight) * 0.5f;

                            if (phaseTime < 0.42 && Rng.NextDouble() < 0.45)
                            {
                                SpawnBurst(dodgeLeft ? winRight : winLeft, winTop + 26f, 2, "glass");
                            }
                        }

                        if (phaseTime < 0.54)
                        {
                            // Pulling hand grips side edge & leans skull hard in yank direction; brace hand grips top border!
                            if (dodgeLeft)
                            {
                                targetHeadOv = new Vector2(Clamp(winLeft + 95f, 110f, ovW - 110f), desiredHoverOvY + 12f);
                                targetLeftOv = new Vector2(winLeft - 8f, winTop + winR.Height * 0.36f);
                                targetRightOv = new Vector2(winLeft + 210f, winTop - 6f);
                                targetLeftRot = -1.45f;
                                targetRightRot = 0.28f;
                            }
                            else
                            {
                                targetHeadOv = new Vector2(Clamp(winRight - 95f, 110f, ovW - 110f), desiredHoverOvY + 12f);
                                targetRightOv = new Vector2(winRight + 8f, winTop + winR.Height * 0.36f);
                                targetLeftOv = new Vector2(winRight - 210f, winTop - 6f);
                                targetRightRot = 1.45f;
                                targetLeftRot = -0.28f;
                            }
                        }
                        else
                        {
                            // Quick smug release back above window waiting for user to chase X again!
                            float rk = EaseOutCubic((float)Math.Min(1.0, (phaseTime - 0.54) / 0.20));
                            targetHeadOv = new Vector2(Lerp(dodgeLeft ? winLeft + 95f : winRight - 95f, winCenterX, rk), desiredHoverOvY);
                            targetLeftOv = new Vector2(winCenterX - 185f, winTop - 10f);
                            targetRightOv = new Vector2(winCenterX + 185f, winTop - 10f);
                            targetLeftRot = -0.18f;
                            targetRightRot = 0.18f;
                        }

                        if (phaseTime >= 0.74)
                        {
                            ripDodgeStage++;
                            xRipArmed = true;
                            phase = OverlayPhase.VanillaBreakout;
                            phaseTime = 0;
                        }
                    }
                    else
                    {
                        // Pass #3: NO more dodging — RIGHT hand rips the REAL X close button flying off!
                        headSpin = phaseTime < 0.9;
                        Vector2 closeBtnOv = new(winRight - 30f, winTop + 16f);
                        if (!closeBtnRipped && phaseTime >= 0.48)
                        {
                            closeBtnRipped = true;
                            QueueCommand("RIP_CLOSE_BTN");
                            SpawnBurst(closeBtnOv.X, closeBtnOv.Y, 34, "glass");
                            shakeTime = 0.22f;
                            shakeAmp = 10f;
                            rippedCloseSprite = new FlyingPropSprite
                            {
                                Active = true,
                                Pos = closeBtnOv,
                                Vel = new Vector2(460f, -340f),
                                Rot = 0f,
                                RotVel = 16f,
                                Scale = 1.45f
                            };
                        }

                        targetHeadOv = new Vector2(winCenterX, desiredHoverOvY);
                        targetLeftOv = new Vector2(winCenterX - 185f, winTop - 10f + MathF.Sin((float)phaseTime * 7f) * 14f);
                        if (phaseTime < 1.35)
                        {
                            targetRightOv = closeBtnRipped ? closeBtnOv + new Vector2(18f, -42f) : closeBtnOv;
                            targetRightRot = closeBtnRipped ? 0.55f : 0.28f;
                        }
                        else
                        {
                            float rk = EaseOutCubic((float)((phaseTime - 1.35) / 0.85));
                            Vector2 rightHome = new(winCenterX + 185f, winTop - 10f);
                            targetRightOv = Vector2.Lerp(closeBtnOv + new Vector2(18f, -42f), rightHome, rk);
                            targetRightRot = Lerp(0.55f, 0f, rk);
                        }
                        targetLeftRot = -0.18f;

                        if (phaseTime >= 2.20)
                        {
                            ripDodgeStage = 3;
                            phase = OverlayPhase.VanillaBreakout;
                            phaseTime = 0;
                        }
                    }
                }
                else if (phase == OverlayPhase.SideClampCrush)
                {
                    bossTakeover = true;
                    crushLockActive = true;

                    if (!crushCapturedStart)
                    {
                        crushCapturedStart = true;
                        if (hasFreshTml && latestTml != null && latestTml.HeadActive)
                        {
                            crushStartHeadOv = ViewportToOverlay(latestTml.HeadVx, latestTml.HeadVy);
                            crushStartLeftOv = latestTml.LeftHand.Active
                                ? ViewportToOverlay(latestTml.LeftHand.Vx, latestTml.LeftHand.Vy)
                                : new Vector2(winCenterX - 180f, winTop - 10f);
                            crushStartRightOv = latestTml.RightHand.Active
                                ? ViewportToOverlay(latestTml.RightHand.Vx, latestTml.RightHand.Vy)
                                : new Vector2(winCenterX + 180f, winTop - 10f);
                            crushStartLeftRot = latestTml.LeftHand.Rot;
                            crushStartRightRot = latestTml.RightHand.Rot;
                        }
                        else
                        {
                            crushStartHeadOv = new Vector2(winCenterX, desiredHoverOvY);
                            crushStartLeftOv = new Vector2(winCenterX - 180f, winTop - 10f);
                            crushStartRightOv = new Vector2(winCenterX + 180f, winTop - 10f);
                            crushStartLeftRot = 0f;
                            crushStartRightRot = 0f;
                        }
                    }

                    int h0 = crushOrigWin.Height;
                    int h3 = crushMinH;
                    int desiredH = h0;
                    int curWinLeft = crushWinLeft;

                    // Smooth approach + lock-on pause + elastic 3-press sequence:
                    //   0.00-0.95s : Head & both claws fly smoothly around LEFT side (NO teleport!) + window slides gently
                    //   0.95-1.15s : Brief ominous lock-on clamp pause before Press #1
                    //   1.15-1.39s : Press #1 (h0 -> 54%) -> -55 real dmg!
                    //   1.39-1.71s : Pull back #1 (54% -> 67%)
                    //   1.71-1.97s : Press #2 (67% -> 27%) -> -110 real dmg!
                    //   1.97-2.29s : Pull back #2 (27% -> 42%)
                    //   2.29-2.55s : Press #3 (42% -> 69px slit) -> REAL GORE + TOMBSTONE + AUTO-RESTORE!
                    if (phaseTime < 0.95)
                    {
                        crushStage = 1;
                        desiredH = h0;
                        float ak = (float)(phaseTime / 0.95);
                        float ease = ak < 0.5f ? 4f * ak * ak * ak : 1f - MathF.Pow(-2f * ak + 2f, 3f) * 0.5f;
                        curWinLeft = (int)MathF.Round(Lerp(crushStartWinLeft, crushWinLeft, ease));
                    }
                    else if (phaseTime < 1.15)
                    {
                        crushStage = 1;
                        desiredH = h0;
                    }
                    else if (phaseTime < 1.39)
                    {
                        crushStage = 1;
                        float k = EaseInCubic((float)((phaseTime - 1.15) / 0.24));
                        desiredH = (int)MathF.Round(Lerp(h0, crushH1, k));
                    }
                    else if (phaseTime < 1.71)
                    {
                        crushStage = 1;
                        if (!crushHit1Fired)
                        {
                            crushHit1Fired = true;
                            QueueCommand("CRUSH_HIT_1");
                            shakeTime = 0.20f; shakeAmp = 10f;
                            SpawnBurst(winLeft + 150f, winTop, 20, "bone");
                            SpawnBurst(winLeft + 150f, winBottom, 20, "bone");
                        }
                        float k = EaseInOutCubic((float)((phaseTime - 1.39) / 0.32));
                        desiredH = (int)MathF.Round(Lerp(crushH1, crushH1Pull, k));
                    }
                    else if (phaseTime < 1.97)
                    {
                        crushStage = 2;
                        float k = EaseInCubic((float)((phaseTime - 1.71) / 0.26));
                        desiredH = (int)MathF.Round(Lerp(crushH1Pull, crushH2, k));
                    }
                    else if (phaseTime < 2.29)
                    {
                        crushStage = 2;
                        if (crushAutoHideDebug && debugHud)
                        {
                            debugHud = false;
                            crushAutoHideDebug = false;
                        }
                        if (!crushHit2Fired)
                        {
                            crushHit2Fired = true;
                            QueueCommand("CRUSH_HIT_2");
                            shakeTime = 0.24f; shakeAmp = 14f;
                            SpawnBurst(winLeft + 150f, winTop, 28, "bone");
                            SpawnBurst(winLeft + 150f, winBottom, 28, "bone");
                        }
                        float k = EaseInOutCubic((float)((phaseTime - 1.97) / 0.32));
                        desiredH = (int)MathF.Round(Lerp(crushH2, crushH2Pull, k));
                    }
                    else if (phaseTime < 2.55)
                    {
                        crushStage = 3;
                        headSpin = true;
                        float k = EaseInCubic((float)((phaseTime - 2.29) / 0.26));
                        desiredH = (int)MathF.Round(Lerp(crushH2Pull, h3, k));
                    }
                    else
                    {
                        crushStage = 3;
                        desiredH = h3;
                        if (!crushHit3Fired)
                        {
                            crushHit3Fired = true;
                            QueueCommand("CRUSH_HIT_3");
                            Win32.SafeSetWindowText(tmlHwnd, "泰拉瑞亚：就这？菜");
                            shakeTime = 0.34f; shakeAmp = 22f;
                            SpawnBurst(winCenterX, crushCenterY - ovY, 95, "blood");
                            SpawnBurst(winLeft + 150f, crushCenterY - ovY, 36, "glass");
                        }
                        phase = OverlayPhase.CrushedLocked;
                        phaseTime = 0;
                    }

                    desiredH = (int)Clamp(desiredH, crushMinH, crushOrigWin.Height);
                    lockedCrushH = desiredH;
                    int newTop = (int)MathF.Round(crushCenterY - desiredH * 0.5f);
                    Win32.SetWindowPos(tmlHwnd, IntPtr.Zero, curWinLeft, newTop, crushOrigWin.Width, desiredH, SwpMoveResize);
                    RefreshWinRects();
                    winLeft = winR.Left - ovX; winTop = winR.Top - ovY;
                    winRight = winR.Right - ovX; winBottom = winR.Bottom - ovY;
                    winCenterX = (winLeft + winRight) * 0.5f;

                    Vector2 finalHeadOv = new(Clamp(winLeft - 108f, 118f, ovW - 118f), crushCenterY - ovY);
                    Vector2 finalLeftOv = new(winLeft + 148f, winTop - 10f);
                    Vector2 finalRightOv = new(winLeft + 148f, winBottom + 12f);

                    if (phaseTime < 0.95)
                    {
                        // Smooth quadratic Bezier swoosh around the outside-left of the window (NO cutting through player / NO teleport!)
                        float t = (float)(phaseTime / 0.95);
                        float e = t < 0.5f ? 4f * t * t * t : 1f - MathF.Pow(-2f * t + 2f, 3f) * 0.5f;
                        float inv = 1f - e;

                        Vector2 headCtrl = new(MathF.Min(crushStartHeadOv.X, finalHeadOv.X) - 70f, MathF.Min(crushStartHeadOv.Y, finalHeadOv.Y) - 80f);
                        targetHeadOv = inv * inv * crushStartHeadOv + 2f * inv * e * headCtrl + e * e * finalHeadOv;

                        Vector2 leftCtrl = new(Lerp(crushStartLeftOv.X, finalLeftOv.X, 0.5f) - 40f, MathF.Min(crushStartLeftOv.Y, finalLeftOv.Y) - 65f);
                        targetLeftOv = inv * inv * crushStartLeftOv + 2f * inv * e * leftCtrl + e * e * finalLeftOv;

                        Vector2 rightCtrl = new(MathF.Min(crushStartRightOv.X, winLeft - 120f), crushCenterY - ovY);
                        targetRightOv = inv * inv * crushStartRightOv + 2f * inv * e * rightCtrl + e * e * finalRightOv;

                        targetLeftRot = Lerp(crushStartLeftRot, 0.12f, e);
                        targetRightRot = Lerp(crushStartRightRot, MathF.PI - 0.12f, e);
                    }
                    else
                    {
                        float shiver = phaseTime < 1.15 ? MathF.Sin((float)phaseTime * 68f) * 3.5f : 0f;
                        targetHeadOv = finalHeadOv + new Vector2(shiver, 0f);
                        targetLeftOv = finalLeftOv + new Vector2(0f, shiver * 0.6f);
                        targetRightOv = finalRightOv + new Vector2(0f, -shiver * 0.6f);
                        targetLeftRot = 0.12f;              // Fingers pressing DOWN on top Win11 title bar
                        targetRightRot = MathF.PI - 0.12f;  // Fingers pressing UP on bottom border
                    }
                }
                else if (phase == OverlayPhase.CrushedLocked)
                {
                    bossTakeover = true;
                    crushLockActive = phaseTime < 0.85;
                    crushStage = 3;
                    // ragdollArmed is ONLY turned on by Act 8 (trigTaunt) so early clicks can't reset slamCount!

                    // Hold the brutal 69px crushed slit for 0.85s, then smoothly reopen real Terraria window
                    // so viewers clearly see the player's corpse, coins, and vanilla Tombstone!
                    int targetWinH;
                    if (phaseTime < 0.85)
                    {
                        targetWinH = crushMinH;
                    }
                    else if (phaseTime < 1.30)
                    {
                        float k = EaseOutCubic((float)((phaseTime - 0.85) / 0.45));
                        targetWinH = (int)MathF.Round(Lerp(crushMinH, crushOrigWin.Height, k));
                    }
                    else
                    {
                        targetWinH = crushOrigWin.Height;
                    }

                    lockedCrushH = targetWinH;
                    if (Math.Abs(winR.Height - targetWinH) > 2 || Math.Abs(winR.Width - crushOrigWin.Width) > 4)
                    {
                        int newTop = (int)MathF.Round(crushCenterY - targetWinH * 0.5f);
                        Win32.SetWindowPos(tmlHwnd, IntPtr.Zero, crushWinLeft, newTop, crushOrigWin.Width, targetWinH, SwpMoveResize);
                        RefreshWinRects();
                    }
                    winLeft = winR.Left - ovX; winTop = winR.Top - ovY;
                    winRight = winR.Right - ovX; winBottom = winR.Bottom - ovY;
                    winCenterX = (winLeft + winRight) * 0.5f;

                    if (phaseTime < 0.85)
                    {
                        // Keep claws clamping the flat slit during the dramatic 0.85s kill hold
                        targetHeadOv = new Vector2(Clamp(winLeft - 108f, 118f, ovW - 118f), crushCenterY - ovY + MathF.Sin((float)now * 3.0f) * 6f);
                        targetLeftOv = new Vector2(winLeft + 148f, winTop - 10f);
                        targetRightOv = new Vector2(winLeft + 148f, winBottom + 12f);
                        targetLeftRot = 0.12f;
                        targetRightRot = MathF.PI - 0.12f;
                    }
                    else
                    {
                        // Step back smugly on the LEFT side of the restored full window, hands cleanly apart!
                        targetHeadOv = new Vector2(Clamp(winLeft - 135f, 90f, ovW - 90f), winTop + 140f + MathF.Sin((float)now * 2.6f) * 10f);
                        targetLeftOv = new Vector2(targetHeadOv.X - 78f, targetHeadOv.Y + 130f + MathF.Sin((float)now * 3.2f) * 10f);
                        targetRightOv = new Vector2(targetHeadOv.X + 78f, targetHeadOv.Y + 130f + MathF.Cos((float)now * 3.2f) * 10f);
                        targetLeftRot = 0.18f;
                        targetRightRot = -0.18f;
                    }

                    // Click near Skeletron's skull to grab him into 2D physics ragdoll!
                    if (ragdollArmed && mouseDown && Vector2.Distance(mouseOv, targetHeadOv) < 105f)
                    {
                        ragHeadPos = targetHeadOv;
                        ragHeadVel = Vector2.Zero;
                        ragHeadRot = 0f;
                        ragHeadRotVel = 0f;
                        ragLeftPos = ragHeadPos + new Vector2(-95f, 135f);
                        ragLeftVel = Vector2.Zero;
                        ragRightPos = ragHeadPos + new Vector2(95f, 135f);
                        ragRightVel = Vector2.Zero;
                        phase = OverlayPhase.RagdollGrabbed;
                        phaseTime = 0;
                        ReassertOverlayTopmost(); // Guarantee skull & particles stay ABOVE Notepad!
                        QueueCommand("GRAB_FILE");
                        SpawnBurst(ragHeadPos.X, ragHeadPos.Y, 16, "bone");
                        Console.WriteLine("[RAGDOLL] GRABBED SKELETRON! Spin & SLAM him down to the bottom 3 times!");
                    }
                }
                else if (phase == OverlayPhase.RagdollGrabbed || phase == OverlayPhase.RagdollFree)
                {
                    bossTakeover = true;
                    crushLockActive = true;
                    crushStage = 3;

                    float drawScaleRag = zoomX * clientScaleX * ((latestTml?.HeadScale ?? 1f) > 0.1f ? latestTml!.HeadScale : 1f);
                    RECT workR = Win32.GetWorkAreaForWindow(tmlHwnd);
                    float taskbarTopOv = (workR.Height > 200) ? MathF.Min(ovH - 10f, workR.Bottom - ovY) : (ovH - 56f);
                    float floorY = taskbarTopOv - 42f;
                    float leftWall = 44f;
                    float rightWall = ovW - 44f;
                    float ceilY = 44f;

                    // Keep Terraria window restored once opened so player sees Tombstone & Boss defeat chat clearly
                    if (phase == OverlayPhase.RagdollGrabbed || phase == OverlayPhase.RagdollFree)
                    {
                        lockedCrushH = crushOrigWin.Height;
                        if (Math.Abs(winR.Height - crushOrigWin.Height) > 4)
                        {
                            int newTop = (int)MathF.Round(crushCenterY - crushOrigWin.Height * 0.5f);
                            Win32.SetWindowPos(tmlHwnd, IntPtr.Zero, crushWinLeft, newTop, crushOrigWin.Width, crushOrigWin.Height, SwpMoveResize);
                            RefreshWinRects();
                        }
                    }

                    // Helper to register floor/wall slams cleanly (max 3 slams -> SHATTER!)
                    void HandleRagdollSlam(float impactSpeed, Vector2 impactPos, bool isFloor)
                    {
                        if (impactSpeed < 440f || (now - lastSlamTime) < 0.28) return;
                        lastSlamTime = now;
                        hitFlashTimer = 0.18f;
                        slamCount++;

                        if (slamCount < 3)
                        {
                            QueueCommand("RAGDOLL_SLAM");
                            Win32.SafeSetWindowText(tmlHwnd, "泰拉瑞亚：呜呜呜别摔了…");
                            shakeTime = 0.26f;
                            shakeAmp = 14f + slamCount * 4f;
                            SpawnBurst(impactPos.X, impactPos.Y, 36, "bone");
                            SpawnBurst(impactPos.X, impactPos.Y, 18, "glass");
                            Console.WriteLine($"[RAGDOLL SLAM {slamCount}/3] Impact={impactSpeed:F0} px/s -> REAL Boss HP reduced!");
                        }
                        else
                        {
                            QueueCommand("RAGDOLL_KILL");
                            shakeTime = 0.42f;
                            shakeAmp = 24f;
                            SpawnBurst(impactPos.X, impactPos.Y, 95, "bone");
                            SpawnBurst(impactPos.X, impactPos.Y, 45, "blood");
                            SpawnBurst(impactPos.X, impactPos.Y, 28, "paper");
                            Console.WriteLine("[RAGDOLL SLAM 3/3] SHATTERED SKELETRON!! Boss HP -> 0!");

                            // Slice real texHead into 4 jagged tumbling skull chunks + 2 hands + 6 bone segments!
                            debris.Clear();
                            if (texLoaded)
                            {
                                int hw = texHead.Width / 2;
                                int hh = texHead.Height / 2;
                                Rectangle[] quads =
                                {
                                    new(0, 0, hw, hh),
                                    new(hw, 0, texHead.Width - hw, hh),
                                    new(0, hh, hw, texHead.Height - hh),
                                    new(hw, hh, texHead.Width - hw, texHead.Height - hh)
                                };
                                for (int qi = 0; qi < quads.Length; qi++)
                                {
                                    float qx = (qi % 2 == 0 ? -1f : 1f) * (140f + (float)Rng.NextDouble() * 260f);
                                    float qy = -320f - (float)Rng.NextDouble() * 380f;
                                    debris.Add(new DebrisPiece
                                    {
                                        Kind = 0, SrcRect = quads[qi],
                                        Pos = ragHeadPos + new Vector2((qi % 2 == 0 ? -18f : 18f), (qi < 2 ? -18f : 18f)),
                                        Vel = new Vector2(qx, qy),
                                        Rot = ragHeadRot,
                                        RotVel = (qi % 2 == 0 ? -1f : 1f) * (8f + (float)Rng.NextDouble() * 10f),
                                        Scale = drawScaleRag
                                    });
                                }

                                // 2 Hands tumbling outward
                                debris.Add(new DebrisPiece
                                {
                                    Kind = 1, SrcRect = new Rectangle(0, 0, texHand.Width, texHand.Height),
                                    Pos = ragLeftPos, Vel = new Vector2(-360f - (float)Rng.NextDouble() * 180f, -420f - (float)Rng.NextDouble() * 240f),
                                    Rot = ragLeftRot, RotVel = -12f, Scale = drawScaleRag, FlipX = false
                                });
                                debris.Add(new DebrisPiece
                                {
                                    Kind = 1, SrcRect = new Rectangle(0, 0, texHand.Width, texHand.Height),
                                    Pos = ragRightPos, Vel = new Vector2(360f + (float)Rng.NextDouble() * 180f, -420f - (float)Rng.NextDouble() * 240f),
                                    Rot = ragRightRot, RotVel = 12f, Scale = drawScaleRag, FlipX = true
                                });

                                // 4 BoneArm segments (EXACTLY 2 per arm!) scattered across taskbar!
                                for (int bi = 0; bi < 4; bi++)
                                {
                                    Vector2 bp = bi < 2 ? Vector2.Lerp(ragHeadPos, ragLeftPos, (bi + 1) / 3f) : Vector2.Lerp(ragHeadPos, ragRightPos, (bi - 1) / 3f);
                                    debris.Add(new DebrisPiece
                                    {
                                        Kind = 2, SrcRect = new Rectangle(0, 0, texBone.Width, texBone.Height),
                                        Pos = bp,
                                        Vel = new Vector2((float)(Rng.NextDouble() * 2 - 1) * 520f, -260f - (float)Rng.NextDouble() * 440f),
                                        Rot = (float)(Rng.NextDouble() * Math.PI * 2),
                                        RotVel = (float)(Rng.NextDouble() * 2 - 1) * 18f,
                                        Scale = drawScaleRag
                                    });
                                }
                            }

                            shatterStartH = winR.Height;
                            shatterReopenStarted = false;
                            phase = OverlayPhase.SkeletronShattered;
                            phaseTime = 0;
                        }
                    }

                    if (phase == OverlayPhase.RagdollGrabbed)
                    {
                        if (!mouseDown)
                        {
                            // Launch with crisp whipped momentum!
                            ragHeadVel = Vector2.Clamp(smoothMouseVel * 1.15f, new Vector2(-2400f, -2400f), new Vector2(2400f, 2400f));
                            phase = OverlayPhase.RagdollFree;
                            phaseTime = 0;
                        }
                        else
                        {
                            // Spring-locked head follows cursor smoothly with spin inertia!
                            Vector2 spring = (mouseOv - ragHeadPos) * 26f;
                            ragHeadVel = Vector2.Lerp(ragHeadVel, spring, 0.55f);
                            ragHeadPos += ragHeadVel * dt;
                            ragHeadRotVel = Lerp(ragHeadRotVel, Clamp(smoothMouseVel.X * 0.008f, -14f, 14f), 0.25f);
                            ragHeadRot += ragHeadRotVel * dt;

                            // Slam directly while STILL holding LMB too!
                            if (ragHeadPos.Y >= floorY)
                            {
                                ragHeadPos.Y = floorY;
                                float vyImpact = MathF.Max(smoothMouseVel.Y, MathF.Abs(ragHeadVel.Y));
                                HandleRagdollSlam(vyImpact, new Vector2(ragHeadPos.X, floorY + 26f), isFloor: true);
                            }
                            else if (ragHeadPos.X <= leftWall || ragHeadPos.X >= rightWall)
                            {
                                ragHeadPos.X = Clamp(ragHeadPos.X, leftWall, rightWall);
                                if (MathF.Abs(smoothMouseVel.X) > 950f)
                                    HandleRagdollSlam(MathF.Abs(smoothMouseVel.X), ragHeadPos, isFloor: false);
                            }
                        }
                    }
                    else if (phase == OverlayPhase.RagdollFree)
                    {
                        ragHeadVel.Y += 2100f * dt; // Heavy gravity slam!
                        ragHeadPos += ragHeadVel * dt;
                        ragHeadRot += ragHeadRotVel * dt;
                        ragHeadRotVel *= 0.992f;

                        // Bottom screen floor collision (Windows taskbar!)
                        if (ragHeadPos.Y >= floorY)
                        {
                            float impact = MathF.Abs(ragHeadVel.Y);
                            ragHeadPos.Y = floorY;
                            ragHeadVel.Y = -impact * 0.62f;
                            ragHeadVel.X *= 0.84f;
                            ragHeadRotVel += Clamp(ragHeadVel.X * 0.01f, -12f, 12f);
                            HandleRagdollSlam(impact, new Vector2(ragHeadPos.X, floorY + 26f), isFloor: true);
                        }
                        if (ragHeadPos.Y < ceilY)
                        {
                            ragHeadPos.Y = ceilY;
                            ragHeadVel.Y = MathF.Abs(ragHeadVel.Y) * 0.55f;
                        }
                        if (ragHeadPos.X < leftWall)
                        {
                            float impact = MathF.Abs(ragHeadVel.X);
                            ragHeadPos.X = leftWall;
                            ragHeadVel.X = impact * 0.68f;
                            if (impact > 900f) HandleRagdollSlam(impact, ragHeadPos, isFloor: false);
                        }
                        if (ragHeadPos.X > rightWall)
                        {
                            float impact = MathF.Abs(ragHeadVel.X);
                            ragHeadPos.X = rightWall;
                            ragHeadVel.X = -impact * 0.68f;
                            if (impact > 900f) HandleRagdollSlam(impact, ragHeadPos, isFloor: false);
                        }

                        // Allow re-grabbing mid-air or resting on the floor!
                        if (phase == OverlayPhase.RagdollFree && mouseDown && Vector2.Distance(mouseOv, ragHeadPos) < 110f)
                        {
                            phase = OverlayPhase.RagdollGrabbed;
                            phaseTime = 0;
                        }
                    }

                    // Simulate two floppy pendulum arms on LEFT & RIGHT sides (never overlapping under chin!)
                    float maxArmLen = 195f * drawScaleRag;
                    void UpdateDanglingHand(ref Vector2 hp, ref Vector2 hv, ref float hrot, float sideSign)
                    {
                        Vector2 shoulder = ragHeadPos + new Vector2(sideSign * 30f * drawScaleRag, 20f * drawScaleRag);
                        float desiredSideX = shoulder.X + sideSign * 105f * drawScaleRag;
                        hv.Y += 1550f * dt;
                        // Gentle outward side spring keeps Left hand on left & Right hand on right with crisp gap
                        hv.X += (desiredSideX - hp.X) * 16f * dt;
                        hv *= 0.962f;
                        hp += hv * dt;

                        Vector2 d = hp - shoulder;
                        float len = d.Length();
                        if (len > maxArmLen && len > 0.001f)
                        {
                            Vector2 dir = d / len;
                            Vector2 clamped = shoulder + dir * maxArmLen;
                            hv += (clamped - hp) * 18f;
                            hp = clamped;
                        }
                        if (hp.Y > floorY + 14f)
                        {
                            hp.Y = floorY + 14f;
                            if (hv.Y > 0f) hv.Y = -hv.Y * 0.45f;
                            hv.X *= 0.8f;
                        }
                        hrot = MathF.Atan2(hp.Y - shoulder.Y, hp.X - shoulder.X) - MathF.PI * 0.5f;
                    }

                    UpdateDanglingHand(ref ragLeftPos, ref ragLeftVel, ref ragLeftRot, -1f);
                    UpdateDanglingHand(ref ragRightPos, ref ragRightVel, ref ragRightRot, +1f);

                    // Enforce clean minimum gap between the two hands so they NEVER overlap!
                    float minHandGap = 135f * drawScaleRag;
                    float curGap = ragRightPos.X - ragLeftPos.X;
                    if (curGap < minHandGap)
                    {
                        float push = (minHandGap - curGap) * 0.5f;
                        ragLeftPos.X -= push;
                        ragRightPos.X += push;
                        ragLeftVel.X -= push * 4f;
                        ragRightVel.X += push * 4f;
                    }

                    targetHeadOv = ragHeadPos;
                    targetLeftOv = ragLeftPos;
                    targetRightOv = ragRightPos;
                    targetLeftRot = ragLeftRot;
                    targetRightRot = ragRightRot;

                    // Live Ragdoll-vs-Real-Notepad collision! Smash the 菜就多练.txt Notepad sideways & yeet it shut!
                    IntPtr npH = props.OpenedNotepadHwnd;
                    if (npH != IntPtr.Zero && Win32.IsWindow(npH) && Win32.IsWindowVisible(npH))
                    {
                        Win32.GetWindowRect(npH, out RECT npR);
                        if (!npPosInit)
                        {
                            npPos = new Vector2(npR.Left, npR.Top);
                            npPosInit = true;
                        }
                        if (!npClosingFlying)
                        {
                            float npL = npR.Left - ovX, npT = npR.Top - ovY, npRi = npR.Right - ovX, npB = npR.Bottom - ovY;
                            bool hitNp = ragHeadPos.X + 48f >= npL && ragHeadPos.X - 48f <= npRi && ragHeadPos.Y + 48f >= npT && ragHeadPos.Y - 48f <= npB;
                            Vector2 slamVel = phase == OverlayPhase.RagdollGrabbed ? smoothMouseVel : ragHeadVel;
                            float spd = slamVel.Length();
                            if (hitNp && spd > 360f && (now - npLastHitTime) > 0.28)
                            {
                                npLastHitTime = now;
                                npHitCount++;
                                npKnockVel = slamVel * 0.72f + new Vector2(slamVel.X >= 0 ? 220f : -220f, -140f);
                                shakeTime = 0.20f; shakeAmp = 12f;
                                SpawnBurst(ragHeadPos.X, ragHeadPos.Y, 34, "paper");
                                SpawnBurst(ragHeadPos.X, ragHeadPos.Y, 16, "glass");
                                QueueCommand("WINDOW_IMPULSE", 0, Clamp(slamVel.X * 0.008f, -6f, 6f), -2.5f);
                                if (npHitCount >= 2 || spd > 1100f)
                                {
                                    props.CancelTauntSequence(); // Stop typing/focus stealing immediately to avoid Save dialog!
                                    npClosingFlying = true;
                                    npFlyTimer = 0;
                                    npKnockVel = new Vector2(slamVel.X >= 0 ? 1950f : -1950f, -320f);
                                    Console.WriteLine("[RAGDOLL] SMASHED 菜就多练.txt Notepad flying off-screen & CLOSING it!!");
                                }
                                else
                                {
                                    Console.WriteLine("[RAGDOLL] Knocked 菜就多练.txt Notepad! Hit again to smash it off-screen!");
                                }
                            }
                        }
                    }
                }
                else if (phase == OverlayPhase.SkeletronShattered)
                {
                    // Update tumbling bone pieces so EVERY piece rests cleanly ON TOP of the Windows taskbar!
                    RECT workR = Win32.GetWorkAreaForWindow(tmlHwnd);
                    float taskbarTopOv = (workR.Height > 200) ? MathF.Min(ovH - 10f, workR.Bottom - ovY) : (ovH - 56f);
                    for (int i = 0; i < debris.Count; i++)
                    {
                        var dp = debris[i];
                        dp.Vel.Y += 1680f * dt;
                        dp.Pos += dp.Vel * dt;
                        dp.Rot += dp.RotVel * dt;
                        float hw = MathF.Abs(dp.SrcRect.Width) * dp.Scale * 0.5f;
                        float hh = dp.SrcRect.Height * dp.Scale * 0.5f;
                        float halfExtentY = MathF.Abs(MathF.Sin(dp.Rot)) * hw + MathF.Abs(MathF.Cos(dp.Rot)) * hh;
                        float pieceFloorY = taskbarTopOv - halfExtentY - 2f;
                        if (dp.Pos.Y >= pieceFloorY)
                        {
                            dp.Pos.Y = pieceFloorY;
                            if (MathF.Abs(dp.Vel.Y) > 90f)
                            {
                                dp.Vel.Y = -MathF.Abs(dp.Vel.Y) * 0.48f;
                                dp.Vel.X *= 0.78f;
                                dp.RotVel *= 0.76f;
                            }
                            else
                            {
                                dp.Vel.Y = 0f;
                                dp.Vel.X *= 0.86f;
                                dp.RotVel *= 0.80f;
                            }
                        }
                        if (dp.Pos.X < 24f) { dp.Pos.X = 24f; dp.Vel.X = MathF.Abs(dp.Vel.X) * 0.6f; }
                        if (dp.Pos.X > ovW - 24f) { dp.Pos.X = ovW - 24f; dp.Vel.X = -MathF.Abs(dp.Vel.X) * 0.6f; }
                        debris[i] = dp;
                    }

                    // Smoothly pop Terraria window back open 0.55s after kill so viewers see "骷髅王 被你狠狠摔散架了！" + Boss HP gone!
                    if (phaseTime >= 0.55 && phaseTime <= 0.90)
                    {
                        shatterReopenStarted = true;
                        float k = EaseOutCubic((float)((phaseTime - 0.55) / 0.35));
                        int desiredH = (int)MathF.Round(Lerp(shatterStartH, crushOrigWin.Height, k));
                        int newTop = (int)MathF.Round(crushCenterY - desiredH * 0.5f);
                        Win32.SetWindowPos(tmlHwnd, IntPtr.Zero, crushWinLeft, newTop, crushOrigWin.Width, desiredH, SwpMoveResize);
                        RefreshWinRects();
                    }
                    else if (phaseTime > 0.90 && shatterReopenStarted)
                    {
                        shatterReopenStarted = false;
                        Win32.SetWindowPos(tmlHwnd, IntPtr.Zero, crushWinLeft, (int)MathF.Round(crushCenterY - crushOrigWin.Height * 0.5f), crushOrigWin.Width, crushOrigWin.Height, SwpMoveResize);
                        RefreshWinRects();
                    }
                }

                // 9.4 Reassert Overlay HWND_TOPMOST after Notepad spawns so skull & particles stay IN FRONT of Notepad!
                if (reassertOverlayAt > 0 && now >= reassertOverlayAt)
                {
                    reassertOverlayAt = -1;
                    ReassertOverlayTopmost();
                }

                // 9.5 Update real 菜就多练.txt Notepad window knockback / flying close physics
                IntPtr liveNp = props.OpenedNotepadHwnd;
                if (liveNp != IntPtr.Zero && Win32.IsWindow(liveNp))
                {
                    if (npClosingFlying)
                    {
                        npFlyTimer += dt;
                        npPos += npKnockVel * dt;
                        npKnockVel.Y += 980f * dt;
                        Win32.GetWindowRect(liveNp, out RECT npRf);
                        Win32.SetWindowPos(liveNp, IntPtr.Zero, (int)MathF.Round(npPos.X), (int)MathF.Round(npPos.Y), 0, 0, Win32.SWP_NOSIZE | Win32.SWP_NOZORDER | Win32.SWP_NOACTIVATE);
                        bool offScreen = npPos.X + npRf.Width < ovX - 40f || npPos.X > ovX + ovW + 40f || npPos.Y > ovY + ovH + 40f;
                        if (offScreen || npFlyTimer >= 0.90)
                        {
                            Win32.PostMessage(liveNp, Win32.WM_CLOSE, IntPtr.Zero, IntPtr.Zero);
                            props.ClearOpenedNotepadHwnd();
                            npClosingFlying = false;
                            npPosInit = false;
                            npKnockVel = Vector2.Zero;
                        }
                    }
                    else if (npKnockVel.LengthSquared() > 25f && npPosInit)
                    {
                        npPos += npKnockVel * dt;
                        npKnockVel *= MathF.Pow(0.06f, dt); // Crisp friction slide
                        Win32.GetWindowRect(liveNp, out RECT npR2);
                        npPos.X = Clamp(npPos.X, ovX + 10f, ovX + ovW - npR2.Width - 10f);
                        npPos.Y = Clamp(npPos.Y, ovY + 10f, ovY + ovH - npR2.Height - 60f);
                        Win32.SetWindowPos(liveNp, IntPtr.Zero, (int)MathF.Round(npPos.X), (int)MathF.Round(npPos.Y), 0, 0, Win32.SWP_NOSIZE | Win32.SWP_NOZORDER | Win32.SWP_NOACTIVATE);
                    }
                }

                // 10. Update flying ripped X button
                if (rippedCloseSprite.Active)
                {
                    rippedCloseSprite.Vel.Y += 980f * dt;
                    rippedCloseSprite.Pos += rippedCloseSprite.Vel * dt;
                    rippedCloseSprite.Rot += rippedCloseSprite.RotVel * dt;
                    if (rippedCloseSprite.Pos.Y > ovH + 120f || rippedCloseSprite.Pos.X > ovW + 160f)
                        rippedCloseSprite.Active = false;
                }

                // 10.5 Update Eye of Cthulhu global out-of-window drag, fling & Recycle Bin drop
                eocCtrl.Update(
                    eocMode,
                    hasFreshTml,
                    latestTml,
                    mouseOv,
                    smoothMouseVel,
                    mouseDown,
                    dt,
                    ovX,
                    ovY,
                    clientScaleX,
                    clientScaleY,
                    props.Config.RecycleBinX,
                    props.Config.RecycleBinY,
                    ViewportToOverlay,
                    OverlayToViewport,
                    cmd => QueueCommand(cmd),
                    SpawnBurst);

                // 10.6 Update Skeletron Prime (EP03) breakout, DWM split/blast, Win11 taskbar pluck/snap, 20 popups, window-slam revenge, HERO clicks & 3D finale
                primeCtrl.Update(
                    primeMode,
                    hasFreshTml,
                    latestTml,
                    tmlHwnd,
                    overlayHwnd,
                    mon,
                    winR,
                    cliOrigin,
                    ovX,
                    ovY,
                    dt,
                    now,
                    splitCtrl,
                    primeGags,
                    ViewportToOverlay,
                    cmd => QueueCommand(cmd),
                    (cmd, vx, vy) => QueueCommand(cmd, 0, vx, vy),
                    SpawnBurst,
                    ref shakeTime,
                    ref shakeAmp);

                // 10.7 Update Wall of Flesh (EP05) real-desktop breakout, rooftop gunplay, real Win11 Firewall shield, drag-behind whip & horizontal squeeze!
                float wofGameScale = zoomX * clientScaleX;
                if (wofMode)
                {
                    wofCtrl.Update(
                        dt,
                        now,
                        tmlHwnd,
                        overlayHwnd,
                        tmlTitle,
                        winR,
                        mon,
                        Win32.GetWorkAreaForWindow(tmlHwnd),
                        ovX,
                        ovY,
                        ovW,
                        ovH,
                        wofGameScale,
                        hasFreshTml ? latestTml!.Wof : null,
                        props,
                        (cmd, fi, vx, vy, dmg) => QueueCommand(cmd, fi, vx, vy, dmg),
                        SpawnBurst,
                        ref shakeTime,
                        ref shakeAmp);
                }

                // 11. Send UDP control packet back to tModLoader (60Hz)
                Vector2 headVp = OverlayToViewport(targetHeadOv.X, targetHeadOv.Y);
                Vector2 leftVp = OverlayToViewport(targetLeftOv.X, targetLeftOv.Y);
                Vector2 rightVp = OverlayToViewport(targetRightOv.X, targetRightOv.Y);
                Vector2 primeHeadVp = OverlayToViewport(primeCtrl.TargetHeadOv.X, primeCtrl.TargetHeadOv.Y);
                var primeArmVx = new float[4];
                var primeArmVy = new float[4];
                var primeArmRot = new float[4];
                for (int k = 0; k < 4; k++)
                {
                    Vector2 avp = OverlayToViewport(primeCtrl.TargetArmOv[k].X, primeCtrl.TargetArmOv[k].Y);
                    primeArmVx[k] = avp.X;
                    primeArmVy[k] = avp.Y;
                    primeArmRot[k] = primeCtrl.TargetArmRot[k];
                }

                if (cmdQueue.TryDequeue(out var nextCmd))
                {
                    lastTxCmd = nextCmd.cmd;
                    lastTxCmdId = ++cmdId;
                    lastTxFileIdx = nextCmd.fileIdx;
                    lastTxVx = nextCmd.throwVx;
                    lastTxVy = nextCmd.throwVy;
                    lastTxDmg = nextCmd.dmg;
                }

                var txPkt = new OverlayToTmlPacket
                {
                    Seq = ++txSeq,
                    Command = lastTxCmd,
                    CommandId = lastTxCmdId,
                    BreakoutMode = breakoutMode,
                    BossTakeover = bossTakeover,
                    OverlayOwnsDraw = breakoutMode || eocMode || (primeMode && primeCtrl.PrimeBreakoutMode && primeCtrl.TexturesLoaded),
                    HeadSpin = headSpin,
                    CrushLockActive = crushLockActive,
                    CrushStage = crushStage,
                    FileIndex = lastTxFileIdx,
                    ThrowFileVx = lastTxVx,
                    ThrowFileVy = lastTxVy,
                    ThrowFileDamage = lastTxDmg,
                    BreakoutHoverVy = OverlayToViewport(winCenterX, desiredHoverOvY).Y,
                    TargetHeadVx = headVp.X,
                    TargetHeadVy = headVp.Y,
                    TargetLeftHandVx = leftVp.X,
                    TargetLeftHandVy = leftVp.Y,
                    TargetRightHandVx = rightVp.X,
                    TargetRightHandVy = rightVp.Y,
                    TargetLeftHandRot = targetLeftRot,
                    TargetRightHandRot = targetRightRot,
                    EocTakeover = false,
                    EocMouseGrabbed = eocCtrl.MouseGrabbed,
                    TargetEocVx = eocCtrl.TargetViewport.X,
                    TargetEocVy = eocCtrl.TargetViewport.Y,
                    TargetEocVelVx = eocCtrl.TargetVelViewport.X,
                    TargetEocVelVy = eocCtrl.TargetVelViewport.Y,
                    EocSuppressBounce = eocCtrl.SuppressInnerBounce,
                    PrimeBreakoutMode = primeMode && primeCtrl.PrimeBreakoutMode,
                    PrimeTakeover = primeMode && primeCtrl.PrimeTakeover,
                    PrimeHeadSpin = primeMode && primeCtrl.PrimeHeadSpin,
                    TargetPrimeHeadVx = primeHeadVp.X,
                    TargetPrimeHeadVy = primeHeadVp.Y,
                    TargetPrimeArmVx = primeArmVx,
                    TargetPrimeArmVy = primeArmVy,
                    TargetPrimeArmRot = primeArmRot,
                    WofBreakoutMode = wofMode && wofCtrl.WofBreakoutMode,
                    WofOverlayOwnsDraw = wofMode && wofCtrl.WofOverlayOwnsDraw && wofCtrl.TexturesLoaded,
                    WofRooftopActive = wofMode && wofCtrl.WofRooftopActive,
                    WofLeftBounceActive = wofMode && wofCtrl.WofLeftBounceActive,
                    WofHorizontalCrushActive = wofMode && wofCtrl.WofHorizontalCrushActive,
                    WofCrushStage = wofMode ? wofCtrl.WofCrushStage : 0,
                    WofFrontVx = wofMode ? OverlayToViewport(wofCtrl.WofFrontOvX, ovH * 0.5f).X : 0f,
                    WofRooftopFacing = wofMode ? wofCtrl.WofRooftopFacing : -1,
                    WofRooftopMoveSpeed = wofMode ? wofCtrl.WofRooftopMoveSpeed : 0f,
                    WofRooftopVelY = wofMode ? wofCtrl.WofRooftopVelY : 0f,
                    WofRooftopShooting = wofMode && wofCtrl.WofRooftopShooting,
                    WofRooftopAimAngle = wofMode ? wofCtrl.WofRooftopAimAngle : MathF.PI
                };

                try
                {
                    byte[] bytes = JsonSerializer.SerializeToUtf8Bytes(txPkt);
                    udpTx.Send(bytes, bytes.Length, tmlEp);
                }
                catch { }

                // 12. Update pixel particles
                for (int i = Particles.Count - 1; i >= 0; i--)
                {
                    var p = Particles[i];
                    p.Life -= dt;
                    if (p.Life <= 0f) { Particles.RemoveAt(i); continue; }
                    p.Vy += p.Gravity * dt;
                    p.X += p.Vx * dt;
                    p.Y += p.Vy * dt;
                    Particles[i] = p;
                }

                // 13. Render transparent topmost Overlay!
                Raylib.BeginDrawing();
                Raylib.ClearBackground(new Color(0, 0, 0, 0));

                // Cover real Win11 X close button seamlessly after ripped (re-sample color if focus changes!)
                if (closeBtnRipped)
                {
                    bool tmlFocused = Win32.GetForegroundWindow() == tmlHwnd;
                    if (tmlFocused != lastTmlFocused)
                    {
                        lastTmlFocused = tmlFocused;
                        props.RefreshTitleBarPatchColor(winR);
                    }
                    Raylib.DrawRectangle((int)(winRight - 53), (int)(winTop + 1), 46, 30, props.TitleBarPatchColor);
                }

                // Render Boss + exact vanilla BoneArms + mirrored projectiles (hidden once shattered into debris!)
                bool isRagdollPhase = phase == OverlayPhase.RagdollGrabbed || phase == OverlayPhase.RagdollFree;
                if (hasFreshTml && latestTml!.InWorld && latestTml.HeadActive && breakoutMode && texLoaded && phase != OverlayPhase.SkeletronShattered)
                {
                    // During Ragdoll physics use exact 0-latency local physics positions; otherwise exact UDP positions!
                    Vector2 headPos = isRagdollPhase ? ragHeadPos : ViewportToOverlay(latestTml.HeadVx, latestTml.HeadVy);
                    Vector2 leftPos = isRagdollPhase ? ragLeftPos : (latestTml.LeftHand.Active ? ViewportToOverlay(latestTml.LeftHand.Vx, latestTml.LeftHand.Vy) : Vector2.Zero);
                    Vector2 rightPos = isRagdollPhase ? ragRightPos : (latestTml.RightHand.Active ? ViewportToOverlay(latestTml.RightHand.Vx, latestTml.RightHand.Vy) : Vector2.Zero);
                    float drawHeadRot = isRagdollPhase ? ragHeadRot : latestTml.HeadRot;
                    float drawLeftRot = isRagdollPhase ? ragLeftRot : latestTml.LeftHand.Rot;
                    float drawRightRot = isRagdollPhase ? ragRightRot : latestTml.RightHand.Rot;
                    float drawScale = zoomX * clientScaleX * (latestTml.HeadScale > 0.1f ? latestTml.HeadScale : 1f);
                    Color bossTint = hitFlashTimer > 0f ? new Color(255, 110, 110, 255) : Color.White;

                    if (phase == OverlayPhase.SideClampCrush || phase == OverlayPhase.FileGrabAndThrow || phase == OverlayPhase.RipCloseAndTug || isRagdollPhase)
                    {
                        Trails.Enqueue(new TrailFrame
                        {
                            HeadPos = headPos, HeadRot = drawHeadRot,
                            LeftHandPos = leftPos, LeftHandRot = drawLeftRot,
                            RightHandPos = rightPos, RightHandRot = drawRightRot
                        });
                        while (Trails.Count > (isRagdollPhase ? 7 : 5)) Trails.Dequeue();
                    }
                    else if (Trails.Count > 0)
                    {
                        Trails.Dequeue();
                    }

                    // Layer A: Subtle afterimage trails during explosive attacks & ragdoll spinning
                    int ti = 0;
                    foreach (var tr in Trails)
                    {
                        ti++;
                        var tint = new Color((byte)215, (byte)230, (byte)255, (byte)(ti * 22));
                        DrawSprite(texHead, tr.HeadPos, tr.HeadRot, drawScale, false, tint);
                        if (latestTml.LeftHand.Active || isRagdollPhase)
                            DrawSprite(texHand, tr.LeftHandPos, tr.LeftHandRot, drawScale, latestTml.LeftHand.FlipX, tint);
                        if (latestTml.RightHand.Active || isRagdollPhase)
                            DrawSprite(texHand, tr.RightHandPos, tr.RightHandRot, drawScale, latestTml.RightHand.FlipX, tint);
                    }

                    // Layer B: ALWAYS EXACTLY 2 bone segments per arm!
                    bool isSideClamp = (phase == OverlayPhase.SideClampCrush && phaseTime >= 0.72) || phase == OverlayPhase.CrushedLocked;
                    if (isRagdollPhase)
                    {
                        DrawTwoBoneArm(texBone, headPos + new Vector2(-28f * drawScale, 18f * drawScale), leftPos, -1f, drawScale);
                        DrawTwoBoneArm(texBone, headPos + new Vector2(28f * drawScale, 18f * drawScale), rightPos, +1f, drawScale);
                    }
                    else
                    {
                        if (latestTml.LeftHand.Active)
                            DrawArm(texBone, latestTml.LeftHand, headPos, leftPos, +1f, drawScale, bossTakeover, isSideClamp, isTopClaw: true, ViewportToOverlay);
                        if (latestTml.RightHand.Active)
                            DrawArm(texBone, latestTml.RightHand, headPos, rightPos, -1f, drawScale, bossTakeover, isSideClamp, isTopClaw: false, ViewportToOverlay);
                    }

                    // Layer C: Hands
                    if (latestTml.LeftHand.Active || isRagdollPhase)
                        DrawSprite(texHand, leftPos, drawLeftRot, drawScale, latestTml.LeftHand.FlipX, bossTint);
                    if (latestTml.RightHand.Active || isRagdollPhase)
                        DrawSprite(texHand, rightPos, drawRightRot, drawScale, latestTml.RightHand.FlipX, bossTint);

                    // Layer D: Held REAL Windows shell icons during F4 / F7 grab!
                    if (phase == OverlayPhase.FileGrabAndThrow && activeFileGrabbed && !activeFileThrown && activeFileIdx >= 0 && props.FileTextureLoaded[activeFileIdx])
                    {
                        float spin = (float)phaseTime * 8f;
                        DrawSprite(props.FileTextures[activeFileIdx], activeFileHoldPos, spin * 0.25f, 1.0f, false, Color.White);
                    }
                    else if (phase == OverlayPhase.DualFileThrow && dualGrabbed)
                    {
                        bool leftStillHeld = dualLeftThrowsFirst ? !dualFirstThrown : !dualSecondThrown;
                        bool rightStillHeld = dualLeftThrowsFirst ? !dualSecondThrown : !dualFirstThrown;
                        float wob = MathF.Sin((float)phaseTime * 16f) * 0.22f;
                        if (leftStillHeld && props.FileTextureLoaded[dualLeftFileIdx])
                            DrawSprite(props.FileTextures[dualLeftFileIdx], dualLeftHoldPos, wob, 1.02f, false, Color.White);
                        if (rightStillHeld && props.FileTextureLoaded[dualRightFileIdx])
                            DrawSprite(props.FileTextures[dualRightFileIdx], dualRightHoldPos, -wob, 1.02f, false, Color.White);
                    }

                    // Layer E: Head (subtle 1.07x lift when hovering skull after Act 8 — NO circle ring!)
                    bool hoverSkull = phase == OverlayPhase.CrushedLocked && ragdollArmed && Vector2.Distance(mouseOv, headPos) < 110f;
                    DrawSprite(texHead, headPos, drawHeadRot, hoverSkull ? drawScale * 1.07f : drawScale, false, bossTint);

                    // Layer F: Mirrored Boss projectiles (Cursed skulls + thrown real desktop files!)
                    foreach (var pr in latestTml.Projectiles)
                    {
                        Vector2 pp = ViewportToOverlay(pr.Vx, pr.Vy);
                        if (pr.Kind == "skull" && skullTexLoaded)
                        {
                            int fh = texSkull.Height / 3;
                            var src = new Rectangle(0, (pr.Frame % 3) * fh, texSkull.Width, fh);
                            float w = texSkull.Width * drawScale * pr.Scale;
                            float h = fh * drawScale * pr.Scale;
                            Raylib.DrawTexturePro(texSkull, src, new Rectangle(pp.X, pp.Y, w, h), new Vector2(w * 0.5f, h * 0.5f), pr.Rot * (180f / MathF.PI), Color.White);
                        }
                        else if (pr.Kind == "file" && pr.FileIndex >= 0 && pr.FileIndex < RealDesktopProps.FileCount && props.FileTextureLoaded[pr.FileIndex])
                        {
                            DrawSprite(props.FileTextures[pr.FileIndex], pp, pr.Rot, 1.05f, false, Color.White);
                        }
                    }

                    if (debugHud)
                    {
                        DrawBoxAround(headPos, texHead.Width * drawScale, texHead.Height * drawScale, new Color(255, 50, 70, 255));
                        if (latestTml.LeftHand.Active)
                            DrawBoxAround(leftPos, texHand.Width * drawScale, texHand.Height * drawScale, new Color(255, 160, 40, 255));
                        if (latestTml.RightHand.Active)
                            DrawBoxAround(rightPos, texHand.Width * drawScale, texHand.Height * drawScale, new Color(255, 160, 40, 255));
                    }
                }

                // EP02 Eye of Cthulhu seamless cross-window overlay
                if (eocMode && hasFreshTml && latestTml!.InWorld)
                {
                    eocCtrl.Render(
                        latestTml,
                        clientScaleX,
                        ovX,
                        ovY,
                        props.Config.RecycleBinX,
                        props.Config.RecycleBinY,
                        now,
                        ViewportToOverlay);
                }

                // EP03 Skeletron Prime (4 arms + real DWM sawed split-window cut seams + Beat 5 full-screen breakout)
                if (primeMode && primeCtrl.PrimeBreakoutMode && primeCtrl.Phase != PrimePhase.ScreenBreakoutFinale && hasFreshTml && latestTml!.InWorld)
                {
                    primeCtrl.Render(
                        latestTml,
                        winR,
                        ovX,
                        ovY,
                        ovW,
                        ovH,
                        clientScaleX,
                        now,
                        splitCtrl,
                        ViewportToOverlay);
                }

                // EP05 Wall of Flesh full-screen 1080p breakout, rooftop player/gun & real Firewall interaction
                if (wofMode && wofCtrl.WofBreakoutMode)
                {
                    wofCtrl.Render(winR, ovX, ovY, ovW, ovH, wofGameScale);
                }
                if (wofMode && hasFreshTml && !latestTml!.WofAssetsExported)
                {
                    Raylib.DrawRectangle(16, 16, 760, 42, new Color(180, 35, 35, 220));
                    Raylib.DrawText("OLD MOD DETECTED: Run sync_mod_to_tmodloader.bat -> Build+Reload in tML!", 28, 26, 20, Color.White);
                }

                // Shattered tumbling Skeletron debris pieces bouncing across taskbar!
                if (phase == OverlayPhase.SkeletronShattered && texLoaded)
                {
                    foreach (var dp in debris)
                    {
                        Texture2D dTex = dp.Kind switch { 0 => texHead, 1 => texHand, _ => texBone };
                        Rectangle src = dp.FlipX ? new Rectangle(dp.SrcRect.X, dp.SrcRect.Y, -dp.SrcRect.Width, dp.SrcRect.Height) : dp.SrcRect;
                        float w = MathF.Abs(dp.SrcRect.Width) * dp.Scale;
                        float h = dp.SrcRect.Height * dp.Scale;
                        Raylib.DrawTexturePro(dTex, src, new Rectangle(dp.Pos.X, dp.Pos.Y, w, h), new Vector2(w * 0.5f, h * 0.5f), dp.Rot * (180f / MathF.PI), Color.White);
                    }
                }

                // Ripped flying real X button!
                if (rippedCloseSprite.Active && props.CloseBtnTexLoaded)
                {
                    DrawSprite(props.CloseBtnTexture, rippedCloseSprite.Pos, rippedCloseSprite.Rot, rippedCloseSprite.Scale, false, Color.White);
                }

                // Particles
                foreach (var p in Particles)
                {
                    byte a = (byte)Clamp((p.Life / p.MaxLife) * 255f, 0f, 255f);
                    Raylib.DrawRectangle((int)p.X, (int)p.Y, (int)p.Size, (int)p.Size, new Color(p.Color.R, p.Color.G, p.Color.B, a));
                }

                // EP03 Beat 5 Split-Depth 3D Monitor Breakout renders ON TOP OF EVERYTHING (clean pitch-black cut!)
                if (primeMode && primeCtrl.Phase == PrimePhase.ScreenBreakoutFinale)
                {
                    primeCtrl.Render(
                        latestTml ?? new TmlToOverlayPacket(),
                        winR,
                        ovX,
                        ovY,
                        ovW,
                        ovH,
                        clientScaleX,
                        now,
                        splitCtrl,
                        ViewportToOverlay);
                }

                // Calibration Reticle when Num 9 / F10 active (3 desktop files ONLY!)
                if (calStep >= 1 && calStep <= 3)
                {
                    Win32.GetCursorPos(out POINT cp);
                    int cx = cp.X - ovX;
                    int cy = cp.Y - ovY;
                    Raylib.DrawCircleLines(cx, cy, 26f, new Color(255, 220, 40, 255));
                    Raylib.DrawLine(cx - 38, cy, cx + 38, cy, new Color(255, 220, 40, 255));
                    Raylib.DrawLine(cx, cy - 38, cx, cy + 38, new Color(255, 220, 40, 255));
                    string calLabel = calStep switch
                    {
                        1 => "[Num 9 1/3] Hover File 1 (.txt)",
                        2 => "[Num 9 2/3] Hover File 2 (.zip)",
                        _ => "[Num 9 3/3] Hover Thesis (.txt)"
                    };
                    Raylib.DrawRectangle(cx + 32, cy - 16, 330, 34, new Color(10, 14, 22, 225));
                    Raylib.DrawText(calLabel, cx + 40, cy - 8, 20, new Color(255, 230, 80, 255));
                }

                // Beat 5: F5 Crisp 26px Neon Real-Time Debug HUD
                if (debugHud)
                {
                    Raylib.DrawRectangleLinesEx(new Rectangle(winLeft, winTop, winR.Width, winR.Height), 3f, new Color(40, 255, 110, 255));
                    Raylib.DrawRectangleLinesEx(new Rectangle(cliOrigin.X - ovX, cliOrigin.Y - ovY, cliR.Width, cliR.Height), 2f, new Color(0, 210, 255, 225));

                    Raylib.DrawRectangle(18, 18, 560, 138, new Color(12, 16, 24, 225));
                    Raylib.DrawRectangleLinesEx(new Rectangle(18, 18, 560, 138), 3f, new Color(40, 255, 110, 255));

                    string l1 = $"UDP: {(hasFreshTml ? $"{rxFpsDisplay}Hz OK" : "WAIT")} | {phase}";
                    string l2 = $"HWND: {winR.Width}x{winR.Height} | Client: {cliR.Width}x{cliR.Height}";
                    string l3 = hasFreshTml && latestTml!.HeadActive
                        ? $"BossHP: {latestTml.HeadLife}/{latestTml.HeadLifeMax} | ({latestTml.HeadWorldX:F0},{latestTml.HeadWorldY:F0})"
                        : "Press F2 to Breakout!";

                    Raylib.DrawText(l1, 32, 30, 26, new Color(60, 255, 140, 255));
                    Raylib.DrawText(l2, 32, 68, 26, new Color(110, 225, 255, 255));
                    Raylib.DrawText(l3, 32, 106, 26, new Color(255, 215, 90, 255));
                }

                Raylib.EndDrawing();
            }
        }
        finally
        {
            if (wofMode)
                wofCtrl.ResetState(tmlHwnd, tmlTitle, mon, Win32.GetWorkAreaForWindow(tmlHwnd), props, (cmd, fi, vx, vy, dmg) => QueueCommand(cmd, fi, vx, vy, dmg), despawn: true);
            splitCtrl.Restore();
            primeGags.Dispose();
            if (Win32.IsWindow(tmlHwnd))
            {
                if (!string.IsNullOrEmpty(tmlTitle))
                    Win32.SafeSetWindowText(tmlHwnd, tmlTitle);
                if (crushOrigWin.Width >= 200 && crushOrigWin.Height >= 200)
                    Win32.SetWindowPos(tmlHwnd, IntPtr.Zero, crushOrigWin.Left, crushOrigWin.Top, crushOrigWin.Width, crushOrigWin.Height, SwpMoveResize);
            }

            try
            {
                var bye = new OverlayToTmlPacket { Seq = ++txSeq, Command = wofMode ? "WOF_DESPAWN" : (primeMode ? "PRIME_DESPAWN" : "RESET"), CommandId = ++cmdId };
                byte[] b = JsonSerializer.SerializeToUtf8Bytes(bye);
                udpTx.Send(b, b.Length, tmlEp);
            }
            catch { }

            if (texLoaded)
            {
                Raylib.UnloadTexture(texHead);
                Raylib.UnloadTexture(texHand);
                Raylib.UnloadTexture(texBone);
            }
            if (skullTexLoaded)
                Raylib.UnloadTexture(texSkull);

            // Explicitly unload controller OpenGL textures BEFORE destroying the Raylib GL context!
            wofCtrl.Dispose();
            primeCtrl.Dispose();
            eocCtrl.Dispose();
            props.Dispose();

            Raylib.CloseWindow();
            Win32.timeEndPeriod(1);
        }
    }

    private static void DrawArm(Texture2D texBone, HandDto hand, Vector2 headPos, Vector2 handPos, float vanillaAi0, float scale, bool allowStretchBridge, bool isSideClamp, bool isTopClaw, Func<float, float, Vector2> vpToOv)
    {
        if (isSideClamp)
        {
            // ALWAYS EXACTLY 2 un-stretched bones per arm! Gaps widen naturally, never rubber-stretched!
            Vector2 sideShoulder = headPos + new Vector2(10f * scale, (isTopClaw ? -28f : 28f) * scale);
            Vector2 sideMid = (sideShoulder + handPos) * 0.5f;
            float spread = MathF.Min(Vector2.Distance(sideShoulder, handPos) * 0.28f, 68f * scale);
            Vector2 sideElbow = sideMid + new Vector2(-spread, isTopClaw ? -spread * 0.55f : spread * 0.55f);
            DrawUnstretchedBone(texBone, sideShoulder, sideElbow, scale);
            DrawUnstretchedBone(texBone, sideElbow, handPos, scale);
            return;
        }

        float dist = Vector2.Distance(headPos, handPos);
        // Short reach: 100% verbatim vanilla 2-segment BoneArm!
        // Long reach (EVEN after returning to VanillaBreakout!): ALWAYS bridge shoulder -> hand with 2 un-stretched bones so arms never float disconnected!
        if (dist <= 220f * scale)
        {
            foreach (var b in hand.Bones)
            {
                Vector2 bp = vpToOv(b.Vx, b.Vy);
                DrawSprite(texBone, bp, b.Rot, scale, false, Color.White);
            }
            return;
        }

        // Long choreography reach (grabbing real desktop file / Recycle Bin):
        // EXACTLY 2 original-proportion bones (upper arm + forearm) — joint gap widens naturally, NO stretching!
        Vector2 shoulder = headPos + new Vector2(-vanillaAi0 * 24f * scale, 18f * scale);
        DrawTwoBoneArm(texBone, shoulder, handPos, -vanillaAi0, scale);
    }

    private static void DrawTwoBoneArm(Texture2D texBone, Vector2 shoulder, Vector2 handPos, float bendSign, float scale)
    {
        Vector2 delta = handPos - shoulder;
        float len = delta.Length();
        if (len < 4f) return;

        Vector2 dir = delta / len;
        // Fixed outward normal: when arm hangs DOWN (dir ~ (0,+1)):
        //   bendSign < 0 (LEFT arm)  -> (-dir.Y, dir.X) = (-1, 0) = bends cleanly LEFT!
        //   bendSign > 0 (RIGHT arm) -> (dir.Y, -dir.X) = (+1, 0) = bends cleanly RIGHT!
        Vector2 outward = bendSign < 0f ? new Vector2(-dir.Y, dir.X) : new Vector2(dir.Y, -dir.X);
        Vector2 elbow = (shoulder + handPos) * 0.5f + outward * MathF.Min(len * 0.22f, 58f * scale);

        DrawUnstretchedBone(texBone, shoulder, elbow, scale);
        DrawUnstretchedBone(texBone, elbow, handPos, scale);
    }

    // Draws ONE original-proportion BoneArm sprite centered on a -> b (NEVER stretches bone texture!)
    private static void DrawUnstretchedBone(Texture2D texBone, Vector2 a, Vector2 b, float scale)
    {
        Vector2 diff = b - a;
        if (diff.LengthSquared() < 4f) return;

        Vector2 mid = (a + b) * 0.5f;
        float rotRad = MathF.Atan2(diff.Y, diff.X) - MathF.PI * 0.5f;
        DrawSprite(texBone, mid, rotRad, scale, false, Color.White);
    }

    private static void DrawSprite(Texture2D tex, Vector2 center, float rotRad, float scale, bool flipX, Color tint)
    {
        float w = tex.Width * scale;
        float h = tex.Height * scale;
        var src = new Rectangle(0, 0, flipX ? -tex.Width : tex.Width, tex.Height);
        var dst = new Rectangle(center.X, center.Y, w, h);
        var origin = new Vector2(w * 0.5f, h * 0.5f);
        Raylib.DrawTexturePro(tex, src, dst, origin, rotRad * (180f / MathF.PI), tint);
    }

    private static void DrawBoxAround(Vector2 center, float w, float h, Color col)
    {
        Raylib.DrawRectangleLinesEx(new Rectangle(center.X - w * 0.5f, center.Y - h * 0.5f, w, h), 3f, col);
    }
}
