using System.Drawing;
using System.Drawing.Imaging;
using System.Numerics;
using Raylib_cs;
using Color = Raylib_cs.Color;
using Rectangle = Raylib_cs.Rectangle;
using RlImage = Raylib_cs.Image;
using RlPixelFormat = Raylib_cs.PixelFormat;

namespace DesktopOverlay;

public enum PrimePhase
{
    Idle,
    VanillaBreakout,         // Num 1: 100% authentic vanilla Skeletron Prime + 4 arms breaking out of Win11 title bar!
    SawCutWindow,            // Num 2: PrimeSaw saws window diagonally -> 60fps WGC 2-half split -> PrimeCannon blasts Right Half!
    BrokenFightAwaitGodmode, // Broken-window live combat: Left Shard held, Right Shard attacked, Win11 Taskbar ripped -> pluck 3 icons -> snap in half -> throw halves!
    HealSplit,               // Num 3: Mechanical arms slam split halves cleanly back together ON TOP OF the 20 popups!
    ErrorCascadeAndWallpaper,// Num 4: Still in broken window! BSOD + 20 chaotic popups (stay open in background!) -> merge on top!
    WindowSlamRevenge,       // EP01 Revenge Callback: Prime grabs the merged real Terraria window & slams it Left/Right/Down 3x on top of the 20 popups!
    HeroCheatAndEnrageKill,  // Num 5 (or Num 7 w/ finale): PrimeVice clicks HERO OFF + Daytime -> exact-contact -99999 kill -> "别看了，下个就是你" -> smash out!
    ScreenBreakoutFinale     // Num 6: Split-Depth 3D monitor breakout -> smash through glass & popup into camera -> pitch-black cut!
}

public sealed class PrimeOverlayController : IDisposable
{
    private readonly string _sharedAssetDir;
    private double _lastTexCheck = -10;

    private Texture2D _texHead;
    private Texture2D _texCannon;
    private Texture2D _texSaw;
    private Texture2D _texVice;
    private Texture2D _texLaser;
    private Texture2D _texBone2;
    private Texture2D _texBomb;
    private Texture2D _texProjLaser;
    private Texture2D _texBubbleConfused;

    private int _headFrames = 6; // Terraria 1.4.4 Main.npcFrameCount[SkeletronPrime] == 6!
    private int _cannonFrames = 1;
    private int _sawFrames = 2;
    private int _viceFrames = 2;
    private int _laserFrames = 1;
    private int _bombFrames = 2;

    public bool TexturesLoaded { get; private set; }
    private bool _projTexLoaded;
    private bool _bubbleConfusedLoaded;

    public PrimePhase Phase { get; private set; } = PrimePhase.Idle;
    private double _phaseTime;
    private bool _prevHeadInside = true;
    private double _lastBreachImpactAt = -10;

    // Auto-sequence (Num * / F1): Breakout -> SawCut -> BrokenFight (Taskbar Pluck/Snap/Throw) -> 20 Popups -> Merge ON TOP -> Window Slam Revenge -> Beat 4 -> Beat 5!
    private bool _autoBeat12Active;
    private double _autoBeat12Elapsed;
    private bool _autoBrokenFightAfterSaw;
    private bool _autoChainHealToSlam;
    private bool _autoChainHealToBeat4;
    private bool _awaitingManualGodmode;
    private bool _manualGodmodeClicked;
    private double _manualGodmodeClickElapsed;
    private bool _prevLmbDown;
    private bool _autoChainBeat3To4;

    // Broken-window live combat & STRAIGHT-LINE DODGEABLE projectiles (bombs, lasers, real plucked Win11 taskbar icons!)
    private struct BrokenShardShot
    {
        public int Kind; // 0 = PrimeBomb, 1 = PrimeLaser, 2 = Plucked Real Win11 Taskbar Icon
        public Texture2D IconTex;
        public Vector2 Pos;
        public Vector2 Vel;
        public float Rot;
        public float SpinVel;
        public float Life;
        public float MaxLife;
    }
    private readonly List<BrokenShardShot> _brokenShots = new();
    private double _brokenNextBombAt;
    private double _brokenNextRattleSfxAt;
    private bool _brokenGodmodeTriggered;
    private double _brokenGodmodeElapsed;
    private bool _brokenQuestionFreeze;
    private bool _didBrokenQuestionSfx;
    private Vector2 _brokenShieldPos;
    private float _brokenShieldTimer;

    // Plucked real Win11 icon held in PrimeVice right before throwing
    private bool _holdingPluckedIcon;
    private Texture2D _heldIconTex;
    private Vector2 _heldIconPos;

    // EP01 Revenge Callback: Real merged Terraria window 3-slam state (on top of the 20 popups!)
    private RECT _slamBaseWinRect;
    private bool _slamBaseCaptured;
    private int _slamHitStage;
    private bool _didSpawnRevengePopup;
    private bool _didDemoteRevengePopup;
    private bool _chainSlamToBeat4;
    private bool _keepPopupsBehindInBeat4;

    // Saw-cut & Cannon-blast choreography state
    private bool _sawSpawnPending;
    private double _sawWaitSpawnElapsed;
    private bool _sawBaseCaptured;
    private RECT _sawBaseWinRect;
    private double _lastSparkSfxAt = -10;
    private float _cutProgress;
    private bool _didSplitCrack;
    private bool _didCannonFire;
    private bool _didCannonImpact;
    private float _cannonCharge;
    private float _cannonFlash;
    private float _cannonImpactFlash;
    private bool _cannonBombActive;
    private Vector2 _cannonBombPos;
    private Vector2 _cannonBombStart;
    private Vector2 _cannonBombEnd;
    private Vector2 _cannonImpactPos;
    private float _cannonBombRot;
    private float _moltenHeat;

    // Real Windows 11 Taskbar Rip -> Pluck 3 Real Icons -> Snap in Half -> Throw Halves controller
    private readonly TaskbarRipController _taskbarCtrl;
    private bool _didTaskbarRip;
    private int _taskbarIconsPlucked;
    private int _taskbarIconsThrown;
    private bool _didBeginTaskbarBend;
    private bool _didSnapTaskbar;
    private bool _didThrowRightTaskbarHalf;
    private bool _didThrowLeftTaskbarHalf;
    private double _lastBendSparkAt;
    private Vector2 _taskbarHoldCenterOv;

    public void EmergencyRestoreAll() => _taskbarCtrl.Restore();

    // Beat 3: Instant BSOD wallpaper + ONE chaotic 20-popup full-screen virus flood -> cascade clear -> merge!
    private int _popupsSpawned;
    private bool _bossImpatientStarted;
    private double _bossImpatientElapsed;
    private bool _didHijackWallpaper;
    private float _laserFlash;
    private readonly List<(int X, int Y, int W, int H, string Title, string Body)> _chaoticFloodPlan = new();

    // Beat 4: HERO's Mod real click + daytime wild enrage kill + pre-breakout "别看了，下个就是你" warning popup!
    private bool _didClickGodmode;
    private bool _didBackupDisableGodmode;
    private bool _didClickTimeMenu;
    private bool _didClickDaytime;
    private bool _didSendDaytimeEnrage;
    private bool _didEnrageKill;
    private double _enrageKillAt = -1;
    private bool _didSpawnNextIsYouPopup;
    private double _nextIsYouPopupAt = -1;
    private float _enrageChargeProgress;
    private float _enrageSpinRot;
    private readonly Queue<(Vector2 Pos, float Rot)> _enrageTrail = new();
    private bool _chainToScreenBreakout;
    private Vector2 _clickRipplePos;
    private float _clickRippleTimer;
    private Color _clickRippleColor = new(255, 70, 90, 255);

    // Smooth entry tracking into Beat 5
    private Vector2 _lastRenderedHeadOv;
    private float _lastRenderedScale = 1.4f;
    private bool _hasLastRenderedHead;
    private Vector2 _finaleStartHeadPos;
    private float _finaleStartHeadScale = 1.4f;

    // Beat 5: Split-Depth 3D real desktop breakout finale state
    private Texture2D _desktopSnapTex;
    private bool _desktopSnapLoaded;
    private bool _didGlassSmashSfx;
    private bool _didFinalCutSfx;
    private bool _didFinalKickerPopup;
    private readonly List<CrackRay> _crackRays = new();
    private readonly List<GlassShard> _glassShards = new();

    private struct CrackRay
    {
        public Vector2[] Pts;
        public List<(Vector2 A, Vector2 B)> Forks;
    }

    private struct GlassShard
    {
        public float Ang;
        public float BaseR;
        public float Size;
        public float Rot;
    }

    // Live overlay targets sent back to tModLoader during PrimeTakeover
    public bool PrimeBreakoutMode => Phase != PrimePhase.Idle;
    public bool PrimeTakeover { get; private set; }
    public bool PrimeHeadSpin { get; private set; }
    public Vector2 TargetHeadOv { get; private set; }
    public readonly Vector2[] TargetArmOv = new Vector2[4]; // 0=Cannon, 1=Saw, 2=Vice, 3=Laser
    public readonly float[] TargetArmRot = new float[4];

    private readonly Random _rng = new();

    public PrimeOverlayController(string sharedAssetDir)
    {
        _sharedAssetDir = sharedAssetDir;
        _taskbarCtrl = new TaskbarRipController(sharedAssetDir);
        InitBreakoutCrackGeometry();
    }

    private void InitBreakoutCrackGeometry()
    {
        var rng = new Random(17);
        const int numRays = 16;
        for (int i = 0; i < numRays; i++)
        {
            float baseA = (float)(i / (double)numRays * Math.PI * 2.0 + (rng.NextDouble() - 0.5) * 0.24);
            var pts = new Vector2[8];
            var forks = new List<(Vector2, Vector2)>();
            float cx = 0f, cy = 0f;
            float totalR = 0.65f + (float)rng.NextDouble() * 0.65f;
            pts[0] = Vector2.Zero;
            for (int s = 1; s < pts.Length; s++)
            {
                float a = baseA + (float)(rng.NextDouble() - 0.5) * 0.22f;
                float step = totalR / (pts.Length - 1);
                cx += MathF.Cos(a) * step;
                cy += MathF.Sin(a) * step;
                pts[s] = new Vector2(cx, cy);
                if ((s == 2 || s == 4 || s == 5) && rng.NextDouble() < 0.72)
                {
                    float fa = a + (rng.Next(2) == 0 ? -0.55f : 0.55f);
                    float fl = 0.08f + (float)rng.NextDouble() * 0.16f;
                    forks.Add((new Vector2(cx, cy), new Vector2(cx + MathF.Cos(fa) * fl, cy + MathF.Sin(fa) * fl)));
                }
            }
            _crackRays.Add(new CrackRay { Pts = pts, Forks = forks });
        }

        var rng2 = new Random(42);
        for (int i = 0; i < 28; i++)
        {
            _glassShards.Add(new GlassShard
            {
                Ang = (float)(rng2.NextDouble() * Math.PI * 2.0),
                BaseR = 45f + (float)rng2.NextDouble() * 140f,
                Size = 14f + (float)rng2.NextDouble() * 24f,
                Rot = (float)(rng2.NextDouble() * Math.PI * 2.0)
            });
        }
    }

    public void TryLoadTextures(double now)
    {
        if (TexturesLoaded && _projTexLoaded && _bubbleConfusedLoaded) return;
        if (now - _lastTexCheck < 0.5) return;
        _lastTexCheck = now;

        string pHead = Path.Combine(_sharedAssetDir, "prime_head.png");
        string pCannon = Path.Combine(_sharedAssetDir, "prime_cannon.png");
        string pSaw = Path.Combine(_sharedAssetDir, "prime_saw.png");
        string pVice = Path.Combine(_sharedAssetDir, "prime_vice.png");
        string pLaser = Path.Combine(_sharedAssetDir, "prime_laser.png");
        string pBone2 = Path.Combine(_sharedAssetDir, "bone_arm2.png");
        string pMeta = Path.Combine(_sharedAssetDir, "prime_meta.txt");

        if (!TexturesLoaded
            && File.Exists(pHead) && File.Exists(pCannon) && File.Exists(pSaw)
            && File.Exists(pVice) && File.Exists(pLaser) && File.Exists(pBone2)
            && File.Exists(pMeta))
        {
            _texHead = LoadPointTex(pHead);
            _texCannon = LoadPointTex(pCannon);
            _texSaw = LoadPointTex(pSaw);
            _texVice = LoadPointTex(pVice);
            _texLaser = LoadPointTex(pLaser);
            _texBone2 = LoadPointTex(pBone2);

            if (File.Exists(pMeta))
            {
                foreach (var line in File.ReadAllLines(pMeta))
                {
                    var parts = line.Split('=');
                    if (parts.Length != 2 || !int.TryParse(parts[1].Trim(), out int val) || val <= 0) continue;
                    switch (parts[0].Trim())
                    {
                        case "headFrames": _headFrames = val; break;
                        case "cannonFrames": _cannonFrames = val; break;
                        case "sawFrames": _sawFrames = val; break;
                        case "viceFrames": _viceFrames = val; break;
                        case "laserFrames": _laserFrames = val; break;
                        case "bombFrames": _bombFrames = val; break;
                    }
                }
            }

            TexturesLoaded = _texHead.Id != 0 && _texCannon.Id != 0 && _texSaw.Id != 0
                && _texVice.Id != 0 && _texLaser.Id != 0 && _texBone2.Id != 0;
            if (TexturesLoaded)
                Console.WriteLine($"[OK] Vanilla Skeletron Prime PNGs loaded! Head={_texHead.Width}x{_texHead.Height} ({_headFrames}f)");
        }

        string pBomb = Path.Combine(_sharedAssetDir, "proj_prime_bomb.png");
        string pProjLaser = Path.Combine(_sharedAssetDir, "proj_prime_laser.png");
        if (!_projTexLoaded && File.Exists(pBomb) && File.Exists(pProjLaser))
        {
            _texBomb = LoadPointTex(pBomb);
            _texProjLaser = LoadPointTex(pProjLaser);
            _projTexLoaded = _texBomb.Id != 0 && _texProjLaser.Id != 0;
        }

        string pConf = Path.Combine(_sharedAssetDir, "bubble_confused.png");
        if (!_bubbleConfusedLoaded && File.Exists(pConf))
        {
            _texBubbleConfused = LoadPointTex(pConf);
            _bubbleConfusedLoaded = _texBubbleConfused.Id != 0;
        }
    }

    private static Texture2D LoadPointTex(string path)
    {
        var tex = Raylib.LoadTexture(path);
        if (tex.Id != 0) Raylib.SetTextureFilter(tex, TextureFilter.Point);
        return tex;
    }

    public void StartBreakout(IntPtr tmlHwnd, WindowSplitController splitCtrl, Action<string> queueCmd)
    {
        _autoBeat12Active = false;
        _autoBrokenFightAfterSaw = false;
        _autoChainHealToBeat4 = false;
        _awaitingManualGodmode = false;
        _manualGodmodeClicked = false;
        _brokenShots.Clear();
        _taskbarCtrl.Restore();
        if (splitCtrl.IsActive) splitCtrl.Restore();
        ResetSawVars();
        Phase = PrimePhase.VanillaBreakout;
        _phaseTime = 0;
        PrimeTakeover = false;
        PrimeHeadSpin = false;
        _prevHeadInside = true;
        Win32.SafeSetWindowText(tmlHwnd, "泰拉瑞亚：上次两只手不够，这次带了四只 :)");
        queueCmd("PRIME_SPAWN");
        Console.WriteLine("[PRIME Num 1] Beat 1: 机械骷髅王（4只手）破窗而出！原版 AI + 真实 BoneArm2");
    }

    public void StartSawCutWindow(IntPtr tmlHwnd, WindowSplitController splitCtrl, TmlToOverlayPacket? latestTml, Action<string> queueCmd, bool autoBrokenFightAfter = true)
    {
        _taskbarCtrl.Restore();
        if (splitCtrl.IsActive) splitCtrl.Restore();
        ResetSawVars();
        _brokenShots.Clear();
        _autoBrokenFightAfterSaw = autoBrokenFightAfter;
        _autoChainHealToBeat4 = false;
        _awaitingManualGodmode = false;
        _manualGodmodeClicked = false;
        Phase = PrimePhase.SawCutWindow;
        _phaseTime = 0;
        PrimeTakeover = true;
        PrimeHeadSpin = false;

        bool hasPrime = latestTml != null && latestTml.Prime.Active && latestTml.Prime.Arms.Count >= 4;
        if (!hasPrime)
        {
            _sawSpawnPending = true;
            _sawWaitSpawnElapsed = 0;
            PrimeTakeover = false;
            queueCmd("PRIME_SPAWN");
        }

        Win32.SafeSetWindowText(tmlHwnd, "泰拉瑞亚：上次两只手不够，这次带了四只 :)");
        Console.WriteLine("[PRIME Num 2] Beat 2: 电锯斜劈两半 -> 机械炮轰飞右半窗（左半窗拎手里晃 + 炮/激光打右半窗 + 钢钳拔 Win11 任务栏砸碎窗！）");
    }

    public void StartHealSplit(IntPtr tmlHwnd, WindowSplitController splitCtrl, Action<string> queueCmd, bool chainToBeat4After = false, bool chainToWindowSlamAfter = false)
    {
        _autoBeat12Active = false;
        _autoBrokenFightAfterSaw = false;
        _autoChainHealToSlam = chainToWindowSlamAfter;
        _autoChainHealToBeat4 = chainToBeat4After;
        _brokenShots.Clear();
        _holdingPluckedIcon = false;
        if (!splitCtrl.IsActive)
        {
            _taskbarCtrl.Restore();
            Console.WriteLine("[PRIME Num 3] 窗口当前未裂开，直接保持完整状态。");
            return;
        }
        Phase = PrimePhase.HealSplit;
        _phaseTime = 0;
        PrimeTakeover = true;
        PrimeHeadSpin = false;
        splitCtrl.BeginHealCapture();
        if (_taskbarCtrl.IsRipped) _taskbarCtrl.BeginHealCapture();
        Win32.SafeSetWindowText(tmlHwnd, "泰拉瑞亚：弹窗先放着，我先把你窗口拍回去 :)");
        Console.WriteLine(chainToWindowSlamAfter
            ? "[PRIME MERGE ON TOP -> WINDOW SLAM!] 20 弹窗留在底层不消失 -> 机械双臂直接在最上层拍合窗口 -> 拎起游戏窗口狠狠摔你报骷髅王之仇！"
            : (chainToBeat4After
                ? "[PRIME MERGE -> BEAT 4] 机械双臂拍合窗口 + 还原 Win11 任务栏 -> 无缝切入关无敌 + 调白天狂暴秒杀！"
                : "[PRIME Num 3] 机械双臂把倒在桌面上的右半窗捞回来拍合，并同步还原 Win11 任务栏！"));
    }

    public void StartWindowSlamRevenge(IntPtr tmlHwnd, WindowSplitController splitCtrl, RECT winR, Action<string> queueCmd, bool chainToBeat4 = true, bool keepPopupsBehind = true)
    {
        _autoBeat12Active = false;
        _autoBrokenFightAfterSaw = false;
        _autoChainHealToSlam = false;
        _autoChainHealToBeat4 = false;
        _brokenShots.Clear();
        _holdingPluckedIcon = false;
        // DO NOT restore splitCtrl here when already split! Whip the broken Right Shard in true 2D pendulum physics FIRST, THEN merge!

        Phase = PrimePhase.WindowSlamRevenge;
        _phaseTime = 0;
        PrimeTakeover = true;
        PrimeHeadSpin = false;
        _slamBaseWinRect = winR;
        _slamBaseCaptured = winR.Width >= 300 && winR.Height >= 200;
        _slamHitStage = 0;
        _didSpawnRevengePopup = false;
        _didDemoteRevengePopup = false;
        _chainSlamToBeat4 = chainToBeat4;
        _keepPopupsBehindInBeat4 = keepPopupsBehind;
        Console.WriteLine(splitCtrl.IsActive
            ? "[BROKEN SHARD WHIP REVENGE!!] 居中超大弹窗「上次你摔我哥，这次轮到我摔你了！！」-> 先不合并！右手钢钳拎起破碎右半窗纯物理离心狂甩 4 连砸（真实掉血！）-> 再在 20 弹窗最上层拍合窗口！"
            : "[WINDOW SLAM REVENGE!!] 居中超大弹窗「上次你摔我哥，这次轮到我摔你了！！」-> 拎起游戏窗口狠狠连摔 3 次！");
    }

    public void StartErrorCascadeAndWallpaper(
        IntPtr tmlHwnd,
        WindowSplitController splitCtrl,
        PrimeDesktopGags gags,
        RECT monitorR,
        RECT winR,
        TmlToOverlayPacket? latestTml,
        Action<string> queueCmd,
        bool autoChainBeat4 = false)
    {
        _autoBeat12Active = false;
        _autoBrokenFightAfterSaw = false;
        _autoChainHealToBeat4 = false;
        _awaitingManualGodmode = false;
        _manualGodmodeClicked = false;
        _autoChainBeat3To4 = autoChainBeat4;
        _brokenShots.Clear();
        // DO NOT restore splitCtrl or _taskbarCtrl here — keep broken shards & crooked ripped taskbar LIVE throughout Beat 3!

        // Pre-render clean Win11 BSOD wallpaper asynchronously right now (0ms main-thread hitch!)
        gags.CloseAllErrorPopups();
        gags.PrepareBsodWallpaperAsync(monitorR, winR);
        gags.ResetUserClosedPopupCount();

        Phase = PrimePhase.ErrorCascadeAndWallpaper;
        _phaseTime = 0;
        PrimeTakeover = true;
        PrimeHeadSpin = false;
        _popupsSpawned = 0;
        _bossImpatientStarted = false;
        _bossImpatientElapsed = 0;
        _didHijackWallpaper = false;
        _laserFlash = 0f;
        _brokenQuestionFreeze = false;
        _brokenShieldTimer = 0f;
        _chaoticFloodPlan.Clear();

        if (latestTml == null || !latestTml.Prime.Active)
            queueCmd("PRIME_SPAWN");

        Win32.SafeSetWindowText(tmlHwnd, "泰拉瑞亚：窗口碎了还开无敌？？");
        Console.WriteLine(autoChainBeat4
            ? "[PRIME BEAT 3] 蓝屏壁纸 -> 一波 20 个全屏错乱疯狂弹窗 -> 级联清屏自动拍合窗口 & 还原任务栏 -> 关无敌调白天狂暴秒杀！"
            : "[PRIME Num 4] Beat 3: 蓝屏壁纸 + 一波 20 个全屏错乱疯狂弹窗！");
    }

    public void StartHeroCheatAndEnrageKill(IntPtr tmlHwnd, WindowSplitController splitCtrl, PrimeDesktopGags gags, TmlToOverlayPacket? latestTml, Action<string> queueCmd, bool chainToBreakout, bool keepPopupsBehind = false)
    {
        _autoBeat12Active = false;
        _autoBrokenFightAfterSaw = false;
        _autoChainHealToSlam = false;
        _autoChainHealToBeat4 = false;
        _awaitingManualGodmode = false;
        _manualGodmodeClicked = false;
        _autoChainBeat3To4 = false;
        _brokenShots.Clear();
        _holdingPluckedIcon = false;
        gags.CloseCmdTakeover();
        if (!keepPopupsBehind)
            gags.CloseAllErrorPopups(tmlHwnd);
        _taskbarCtrl.Restore();
        if (splitCtrl.IsActive) splitCtrl.Restore();

        Phase = PrimePhase.HeroCheatAndEnrageKill;
        _phaseTime = 0;
        PrimeTakeover = true;
        PrimeHeadSpin = false;
        _didClickGodmode = false;
        _didBackupDisableGodmode = false;
        _didClickTimeMenu = false;
        _didClickDaytime = false;
        _didSendDaytimeEnrage = false;
        _didEnrageKill = false;
        _enrageKillAt = -1;
        _didSpawnNextIsYouPopup = false;
        _nextIsYouPopupAt = -1;
        _enrageChargeProgress = 0f;
        _enrageSpinRot = 0f;
        _enrageTrail.Clear();
        _chainToScreenBreakout = chainToBreakout;
        _clickRippleTimer = 0f;

        if (latestTml == null || !latestTml.Prime.Active)
            queueCmd("PRIME_SPAWN");

        if (!gags.HeroCal.Calibrated)
            Console.WriteLine("[!] 提示：还没按 [Num 9] 校准 HERO 模组 3 个按钮位置！将使用底部默认位置并强制反射同步模组关无敌/调白天。");

        Win32.SafeSetWindowText(tmlHwnd, "泰拉瑞亚：开无敌？给我关了 :)");
        Console.WriteLine(chainToBreakout
            ? "[PRIME Num 7] Beat 4->5 连发：机械钳关无敌 -> 调白天狂暴乱飞撞死 -99999 -> 弹「别看了，下个就是你」-> 直接撞碎屏幕冲出来！"
            : "[PRIME Num 5] Beat 4: 机械钳戳 HERO 关无敌 -> 调白天狂暴乱飞撞死 -99999！");
    }

    public void StartScreenBreakoutFinale(IntPtr tmlHwnd, IntPtr overlayHwnd, WindowSplitController splitCtrl, PrimeDesktopGags gags, RECT monitorR, bool keepPopupForSnapshot = false)
    {
        _autoBeat12Active = false;
        _autoBrokenFightAfterSaw = false;
        _autoChainHealToBeat4 = false;
        _awaitingManualGodmode = false;
        _manualGodmodeClicked = false;
        _autoChainBeat3To4 = false;
        _brokenShots.Clear();
        gags.CloseCmdTakeover();
        if (!keepPopupForSnapshot)
            gags.CloseAllErrorPopups();
        _taskbarCtrl.Restore();
        if (splitCtrl.IsActive) splitCtrl.Restore();

        // Hide overlay for 2 DWM frames while capturing desktop -> captures "别看了，下个就是你" popup ON screen so Prime smashes straight THROUGH it!
        CaptureFullDesktopSnapshot(overlayHwnd, monitorR);
        if (keepPopupForSnapshot)
            gags.CloseAllErrorPopups();

        float unit = MathF.Max(1f, monitorR.Width / 640f);
        _finaleStartHeadPos = _hasLastRenderedHead
            ? _lastRenderedHeadOv
            : new Vector2(monitorR.Width * 0.5f, monitorR.Height * 0.5f);
        _finaleStartHeadScale = _hasLastRenderedHead
            ? Clamp(_lastRenderedScale, 0.7f, 3.0f * unit)
            : 1.15f * unit;

        Phase = PrimePhase.ScreenBreakoutFinale;
        _phaseTime = 0;
        PrimeTakeover = true;
        PrimeHeadSpin = true;
        _didGlassSmashSfx = false;
        _didFinalCutSfx = false;
        _didFinalKickerPopup = false;
        Console.WriteLine("[PRIME Num 6] Beat 5: 撞碎「别看了，下个就是你」弹窗 + 碎玻璃冲出屏幕怼脸 -> 黑屏定格！(按 [Num .] 还原)");
    }

    public void StartAutoBeat12(IntPtr tmlHwnd, WindowSplitController splitCtrl, Action<string> queueCmd)
    {
        if (_autoBeat12Active)
        {
            _autoBeat12Active = false;
            _autoBrokenFightAfterSaw = false;
            _autoChainHealToBeat4 = false;
            _awaitingManualGodmode = false;
            Console.WriteLine("[PRIME DIRECTOR] 已停止自动串联。");
            return;
        }
        StartBreakout(tmlHwnd, splitCtrl, queueCmd);
        _autoBeat12Active = true;
        _autoBeat12Elapsed = 0;
        Console.WriteLine("============================================================");
        Console.WriteLine("[PRIME Num * / F1] 开演【42秒终极整活版】全流程：");
        Console.WriteLine("  1. 4手破窗 -> 电锯斜劈两半 + 炮轰右半窗翻倒在底部！");
        Console.WriteLine("  2. 拔起真实 Win11 任务栏 -> 左手拿着，右手连续扣下 3 个真图标直线砸你（可走位躲！命中真实掉血！）-> 双手把任务栏掰断成两截扔向你！");
        Console.WriteLine("  3. 你点右半碎窗底部 HERO【无敌】 -> 「？」急刹 -> 蓝屏 + 20 个全屏错乱弹窗（留在底层不消失！）");
        Console.WriteLine("  4. 两半窗口直接在 20 弹窗最上层拍合 -> 复仇骷髅王：拎起整个游戏窗口狂摔 3 次！摔不死才去戳关无敌 + 调白天精准贴脸狂暴秒杀 -> 撞碎「下个就是你」冲出屏幕！");
        Console.WriteLine("============================================================");
    }

    public void ResetState(IntPtr tmlHwnd, IntPtr overlayHwnd, string origTitle, WindowSplitController splitCtrl, PrimeDesktopGags gags, Action<string> queueCmd, bool despawn = false)
    {
        _autoBeat12Active = false;
        _autoBrokenFightAfterSaw = false;
        _autoChainHealToSlam = false;
        _autoChainHealToBeat4 = false;
        _awaitingManualGodmode = false;
        _manualGodmodeClicked = false;
        _autoChainBeat3To4 = false;
        _brokenShots.Clear();
        _holdingPluckedIcon = false;
        gags.CloseCmdTakeover();
        gags.CloseAllErrorPopups(tmlHwnd);
        gags.RestoreOriginalWallpaper();
        _taskbarCtrl.Restore();
        if (splitCtrl.IsActive) splitCtrl.Restore();
        if (_slamBaseCaptured && tmlHwnd != IntPtr.Zero && Win32.IsWindow(tmlHwnd) && _slamBaseWinRect.Width >= 300)
        {
            Win32.SetWindowPos(tmlHwnd, IntPtr.Zero, _slamBaseWinRect.Left, _slamBaseWinRect.Top, _slamBaseWinRect.Width, _slamBaseWinRect.Height,
                Win32.SWP_NOZORDER | Win32.SWP_NOACTIVATE);
        }
        _slamBaseCaptured = false;
        UnloadDesktopSnap();
        ResetSawVars();
        Phase = PrimePhase.Idle;
        _phaseTime = 0;
        PrimeTakeover = false;
        PrimeHeadSpin = false;
        _prevHeadInside = true;
        if (overlayHwnd != IntPtr.Zero && Win32.IsWindow(overlayHwnd))
        {
            Win32.SetWindowPos(overlayHwnd, Win32.HWND_TOPMOST, 0, 0, 0, 0,
                Win32.SWP_NOMOVE | Win32.SWP_NOSIZE | Win32.SWP_NOACTIVATE | Win32.SWP_SHOWWINDOW);
        }
        if (!string.IsNullOrEmpty(origTitle))
            Win32.SafeSetWindowText(tmlHwnd, origTitle);
        queueCmd(despawn ? "PRIME_DESPAWN" : "PRIME_RESET");
    }

    private void ResetSawVars()
    {
        _sawSpawnPending = false;
        _sawWaitSpawnElapsed = 0;
        _sawBaseCaptured = false;
        _cutProgress = 0f;
        _didSplitCrack = false;
        _didCannonFire = false;
        _didCannonImpact = false;
        _cannonCharge = 0f;
        _cannonFlash = 0f;
        _cannonImpactFlash = 0f;
        _cannonBombActive = false;
        _moltenHeat = 0f;
        _lastSparkSfxAt = -10;
    }

    /// <summary>
    /// Temporarily hides overlayHwnd for 2 DWM frames, captures the clean live desktop, restores overlayHwnd,
    /// and uploads BGRA->RGBA directly into a Raylib GPU texture in memory (0ms PNG disk hitch, 0 duplicate ghost!).
    /// </summary>
    private unsafe void CaptureFullDesktopSnapshot(IntPtr overlayHwnd, RECT monitorR)
    {
        UnloadDesktopSnap();
        bool hidOverlay = false;
        try
        {
            if (overlayHwnd != IntPtr.Zero && Win32.IsWindow(overlayHwnd))
            {
                Win32.ShowWindow(overlayHwnd, Win32.SW_HIDE);
                hidOverlay = true;
                Win32.DwmFlush();
                Win32.DwmFlush();
            }

            int w = Math.Max(640, monitorR.Width);
            int h = Math.Max(360, monitorR.Height);
            using var bmp = new Bitmap(w, h, System.Drawing.Imaging.PixelFormat.Format32bppArgb);
            using (var g = Graphics.FromImage(bmp))
            {
                g.CopyFromScreen(monitorR.Left, monitorR.Top, 0, 0, new Size(w, h), CopyPixelOperation.SourceCopy);
            }

            if (hidOverlay)
            {
                Win32.ShowWindow(overlayHwnd, Win32.SW_SHOWNOACTIVATE);
                Win32.SetWindowPos(overlayHwnd, Win32.HWND_TOPMOST, 0, 0, 0, 0,
                    Win32.SWP_NOMOVE | Win32.SWP_NOSIZE | Win32.SWP_NOACTIVATE | Win32.SWP_SHOWWINDOW);
                hidOverlay = false;
            }

            var lockRect = new System.Drawing.Rectangle(0, 0, w, h);
            BitmapData bd = bmp.LockBits(lockRect, ImageLockMode.ReadOnly, System.Drawing.Imaging.PixelFormat.Format32bppArgb);
            try
            {
                byte[] rgba = new byte[w * h * 4];
                int stride = bd.Stride;
                byte* srcBase = (byte*)bd.Scan0;
                fixed (byte* dstBase = rgba)
                {
                    for (int y = 0; y < h; y++)
                    {
                        byte* sp = srcBase + y * stride;
                        byte* dp = dstBase + y * w * 4;
                        for (int x = 0; x < w; x++)
                        {
                            dp[0] = sp[2]; // R
                            dp[1] = sp[1]; // G
                            dp[2] = sp[0]; // B
                            dp[3] = 255;   // Opaque desktop frame
                            sp += 4;
                            dp += 4;
                        }
                    }

                    var rlImg = new RlImage
                    {
                        Data = dstBase,
                        Width = w,
                        Height = h,
                        Mipmaps = 1,
                        Format = RlPixelFormat.UncompressedR8G8B8A8
                    };
                    _desktopSnapTex = Raylib.LoadTextureFromImage(rlImg);
                }
            }
            finally
            {
                bmp.UnlockBits(bd);
            }

            if (_desktopSnapTex.Id != 0)
            {
                Raylib.SetTextureFilter(_desktopSnapTex, TextureFilter.Bilinear);
                _desktopSnapLoaded = true;
            }
        }
        catch (Exception ex)
        {
            Console.WriteLine($"[WARN] CaptureFullDesktopSnapshot failed: {ex.Message}");
        }
        finally
        {
            if (hidOverlay && overlayHwnd != IntPtr.Zero && Win32.IsWindow(overlayHwnd))
            {
                Win32.ShowWindow(overlayHwnd, Win32.SW_SHOWNOACTIVATE);
                Win32.SetWindowPos(overlayHwnd, Win32.HWND_TOPMOST, 0, 0, 0, 0,
                    Win32.SWP_NOMOVE | Win32.SWP_NOSIZE | Win32.SWP_NOACTIVATE | Win32.SWP_SHOWWINDOW);
            }
        }
    }

    private void UnloadDesktopSnap()
    {
        if (_desktopSnapLoaded && _desktopSnapTex.Id != 0)
        {
            Raylib.UnloadTexture(_desktopSnapTex);
            _desktopSnapTex = default;
            _desktopSnapLoaded = false;
        }
    }

    private static float Clamp(float v, float min, float max) => v < min ? min : (v > max ? max : v);
    private static float Lerp(float a, float b, float t) => a + (b - a) * Clamp(t, 0f, 1f);
    private static float EaseInCubic(float t) { t = Clamp(t, 0f, 1f); return t * t * t; }
    private static float EaseOutCubic(float t) { t = Clamp(t, 0f, 1f); return 1f - MathF.Pow(1f - t, 3f); }
    private static float EaseInOutCubic(float t) { t = Clamp(t, 0f, 1f); return t < 0.5f ? 4f * t * t * t : 1f - MathF.Pow(-2f * t + 2f, 3f) / 2f; }

    public void Update(
        bool activeMode,
        bool hasFreshTml,
        TmlToOverlayPacket? latestTml,
        IntPtr tmlHwnd,
        IntPtr overlayHwnd,
        RECT monitorR,
        RECT winR,
        POINT cliOrigin,
        int ovX,
        int ovY,
        float dt,
        double now,
        WindowSplitController splitCtrl,
        PrimeDesktopGags gags,
        Func<float, float, Vector2> viewportToOverlay,
        Action<string> queueCmd,
        Action<string, float, float> queueImpulseCmd,
        Action<float, float, int, string> spawnBurst,
        ref float shakeTime,
        ref float shakeAmp)
    {
        if (!activeMode) return;

        _phaseTime += dt;
        if (_cannonFlash > 0f) _cannonFlash = MathF.Max(0f, _cannonFlash - dt * 3.2f);
        if (_cannonImpactFlash > 0f) _cannonImpactFlash = MathF.Max(0f, _cannonImpactFlash - dt * 2.4f);
        if (_laserFlash > 0f) _laserFlash = MathF.Max(0f, _laserFlash - dt * 2.6f);
        if (_clickRippleTimer > 0f) _clickRippleTimer = MathF.Max(0f, _clickRippleTimer - dt * 2.2f);

        float winLeft = winR.Left - ovX;
        float winTop = winR.Top - ovY;
        float winRight = winR.Right - ovX;
        float winBottom = winR.Bottom - ovY;
        float winCenterX = (winLeft + winRight) * 0.5f;
        float winW = MathF.Max(300f, winRight - winLeft);
        float winH = MathF.Max(200f, winBottom - winTop);
        float monW = MathF.Max(800f, monitorR.Width);

        // Beat 1 -> Beat 2 handoff: let player fight vanilla 4-arm Skeletron Prime for 2.90s (+2.0s real shooting!) before revving chainsaw!
        if (_autoBeat12Active)
        {
            _autoBeat12Elapsed += dt;
            if (Phase == PrimePhase.VanillaBreakout && _autoBeat12Elapsed >= 2.90)
            {
                _autoBeat12Active = false;
                StartSawCutWindow(tmlHwnd, splitCtrl, latestTml, queueCmd, autoBrokenFightAfter: true);
            }
        }

        if (Phase == PrimePhase.VanillaBreakout)
        {
            PrimeTakeover = false;
            PrimeHeadSpin = false;

            if (hasFreshTml && latestTml!.Prime.Active)
            {
                Vector2 headOv = viewportToOverlay(latestTml.Prime.Vx, latestTml.Prime.Vy);
                bool headInside = headOv.X >= winLeft && headOv.X <= winRight && headOv.Y >= winTop && headOv.Y <= winBottom;
                if (_prevHeadInside && !headInside && now - _lastBreachImpactAt > 1.2)
                {
                    _lastBreachImpactAt = now;
                    queueCmd("IMPACT_TITLEBAR");
                    spawnBurst(Clamp(headOv.X, winLeft + 40f, winRight - 40f), winTop + 8f, 34, "glass");
                    spawnBurst(Clamp(headOv.X, winLeft + 40f, winRight - 40f), winTop + 8f, 22, "bone");
                    shakeTime = 0.28f;
                    shakeAmp = 10f;
                    Console.WriteLine("[PRIME BREACH] 机械骷髅王砸穿标题栏爬出桌面！");
                }
                _prevHeadInside = headInside;
            }

            // Auto-armed HERO Godmode Click Detector (eliminates manual dead air after HealSplit!)
            if (_awaitingManualGodmode && gags.HeroCal.Calibrated)
            {
                bool lmb = (Win32.GetAsyncKeyState(0x01) & 0x8000) != 0;
                bool lmbEdge = lmb && !_prevLmbDown;
                _prevLmbDown = lmb;

                if (!_manualGodmodeClicked && lmbEdge)
                {
                    Win32.GetCursorPos(out POINT cp);
                    POINT godPt = gags.GetGodmodeScreen(cliOrigin, winR);
                    float dx = cp.X - godPt.X;
                    float dy = cp.Y - godPt.Y;
                    float dist = MathF.Sqrt(dx * dx + dy * dy);
                    if (dist <= 26f)
                    {
                        _manualGodmodeClicked = true;
                        _manualGodmodeClickElapsed = 0;
                        gags.PrepareBsodWallpaperAsync(monitorR, winR);
                        Console.WriteLine("[AUTO-DETECT] 检测到你开启了 HERO【无敌】！抗 0.95 秒后自动连演 Beat 3 -> 4 -> 5！");
                    }
                }
                else if (_manualGodmodeClicked)
                {
                    _manualGodmodeClickElapsed += dt;
                    if (_manualGodmodeClickElapsed >= 0.95)
                    {
                        _awaitingManualGodmode = false;
                        _manualGodmodeClicked = false;
                        StartErrorCascadeAndWallpaper(tmlHwnd, splitCtrl, gags, monitorR, winR, latestTml, queueCmd, autoChainBeat4: true);
                    }
                }
            }
            else
            {
                _prevLmbDown = (Win32.GetAsyncKeyState(0x01) & 0x8000) != 0;
            }
        }
        else if (Phase == PrimePhase.SawCutWindow)
        {
            if (_sawSpawnPending)
            {
                _sawWaitSpawnElapsed += dt;
                bool ready = hasFreshTml && latestTml!.Prime.Active && latestTml.Prime.Arms.Count >= 4;
                if (ready || _sawWaitSpawnElapsed >= 0.45)
                {
                    _sawSpawnPending = false;
                    _phaseTime = 0;
                    PrimeTakeover = true;
                }
                else
                {
                    PrimeTakeover = false;
                    return;
                }
            }

            PrimeTakeover = true;
            float t = (float)_phaseTime;

            // Diagonal curved saw cut (matching user's sketch: top ~59% -> knee ~44% -> bottom ~26%):
            // 0.00..0.45s rev at top-right-of-center -> 0.45..1.90s diagonal slash -> 1.90s REAL PHYSICS SPLIT!
            Vector2 topCutNorm = WindowSplitController.CutCurveNorm[0];
            float topCutX = winLeft + topCutNorm.X * winW;

            if (t < 0.45f)
            {
                float p = EaseOutCubic(t / 0.45f);
                TargetHeadOv = new Vector2(winCenterX + 20f, winTop - 84f + MathF.Sin(t * 9f) * 5f);
                PrimeHeadSpin = false;

                TargetArmOv[0] = new Vector2(winRight + 48f, winTop + 56f + MathF.Sin(t * 6f) * 8f);
                TargetArmRot[0] = 0.55f;

                float revVib = t > 0.20f ? MathF.Sin(t * 80f) * 4.5f : 0f;
                TargetArmOv[1] = new Vector2(topCutX + revVib, Lerp(winTop - 95f, winTop + 6f, p));
                TargetArmRot[1] = 0.34f + MathF.Sin(t * 50f) * 0.08f;

                // PrimeVice grips top-right edge; PrimeLaser grips top-left edge!
                TargetArmOv[2] = new Vector2(winRight - 22f, winTop + 18f);
                TargetArmRot[2] = 0.15f;

                TargetArmOv[3] = new Vector2(winLeft + 26f, winTop + 20f);
                TargetArmRot[3] = -0.25f;

                if (t > 0.20f && now - _lastSparkSfxAt > 0.18)
                {
                    _lastSparkSfxAt = now;
                    queueCmd("PRIME_SAW_SPARK_SFX");
                    spawnBurst(topCutX, winTop + 14f, 18, "purple");
                    spawnBurst(topCutX, winTop + 14f, 14, "glass");
                    shakeTime = 0.10f;
                    shakeAmp = 4f;
                }
            }
            else if (t < 1.90f)
            {
                if (!_sawBaseCaptured)
                {
                    _sawBaseCaptured = true;
                    _sawBaseWinRect = winR;
                    // Pre-warm WGC 60fps GPU capture & GLSL shaders NOW (1.45s before the split!) -> 0ms freeze-free cut!
                    splitCtrl.PrewarmForSplit(tmlHwnd, ovX, ovY);
                    Win32.SafeSetWindowText(tmlHwnd, "泰拉瑞亚：别锯了！窗口要被斜着劈两半了！！");
                }

                float rawP = Clamp((t - 0.45f) / 1.45f, 0f, 1f);
                _cutProgress = Clamp(rawP + MathF.Sin(rawP * MathF.PI * 6f) * 0.010f, 0f, 1f);
                _moltenHeat = 1.0f;

                float baseLeft = _sawBaseWinRect.Left - ovX;
                float baseRight = _sawBaseWinRect.Right - ovX;
                float baseTop = _sawBaseWinRect.Top - ovY;
                float baseW = MathF.Max(300f, baseRight - baseLeft);
                float baseH = MathF.Max(200f, (_sawBaseWinRect.Bottom - ovY) - baseTop);

                Vector2 cutNorm = WindowSplitController.SampleCutCurveNorm(_cutProgress, out Vector2 cutTan);
                float sawX = baseLeft + cutNorm.X * baseW;
                float sawY = baseTop + cutNorm.Y * baseH;
                float sawVibX = MathF.Sin(t * 92f) * 5.0f;
                float bladeRot = MathF.Atan2(cutTan.Y * baseH, cutTan.X * baseW) - MathF.PI * 0.5f;

                PrimeHeadSpin = rawP > 0.72f;
                // Follow & lean boldly down the diagonal chainsaw cut so Prime feels alive and weighty!
                TargetHeadOv = new Vector2(
                    Lerp(baseLeft + baseW * 0.62f, baseLeft + baseW * 0.34f, _cutProgress) + MathF.Sin(t * 24f) * 6f,
                    MathF.Max(72f, Lerp(baseTop - 95f, baseTop + baseH * 0.14f, _cutProgress)));

                TargetArmOv[0] = new Vector2(baseRight + 48f, baseTop + 68f + MathF.Sin(t * 6f) * 14f);
                TargetArmRot[0] = 0.45f + MathF.Sin(t * 4f) * 0.18f;

                // PrimeSaw rides directly along the diagonal curve tilted to match the blade tangent!
                TargetArmOv[1] = new Vector2(sawX + sawVibX, sawY + 8f);
                TargetArmRot[1] = bladeRot + MathF.Sin(t * 66f) * 0.09f;

                // Right claw steadies top-right; Left laser claw grips top-left!
                TargetArmOv[2] = new Vector2(baseRight - 22f + MathF.Sin(t * 40f) * 2f, baseTop + 18f);
                TargetArmRot[2] = 0.15f;

                TargetArmOv[3] = new Vector2(baseLeft + 28f - MathF.Sin(t * 40f) * 2f, baseTop + 20f);
                TargetArmRot[3] = -0.22f;

                if (_rng.NextDouble() < 0.90)
                {
                    spawnBurst(sawX + sawVibX, sawY, 6, "purple");
                    spawnBurst(sawX + sawVibX, sawY + 4f, 5, "glass");
                }

                // Use lightweight overlay screen-shake instead of 60Hz SetWindowPos spam on tmlHwnd -> 100% silky 60fps saw cut!
                if (!splitCtrl.IsActive)
                {
                    shakeTime = MathF.Max(shakeTime, 0.06f);
                    shakeAmp = MathF.Max(shakeAmp, 3.5f);
                }

                if (now - _lastSparkSfxAt > 0.17)
                {
                    _lastSparkSfxAt = now;
                    queueCmd("PRIME_SAW_SPARK_SFX");
                }
            }
            else
            {
                _cutProgress = 1f;
                float sinceSplit = t - 1.90f;

                if (!_didSplitCrack)
                {
                    _didSplitCrack = true;
                    RECT snapR = _sawBaseCaptured ? _sawBaseWinRect : winR;
                    Win32.SetWindowPos(tmlHwnd, IntPtr.Zero, snapR.Left, snapR.Top, 0, 0,
                        Win32.SWP_NOSIZE | Win32.SWP_NOZORDER | Win32.SWP_NOACTIVATE);

                    splitCtrl.BeginSplit(tmlHwnd, overlayHwnd, ovX, ovY);
                    queueCmd("PRIME_SPLIT_CRACK_SFX");

                    for (int k = 0; k < 7; k++)
                    {
                        Vector2 cp = WindowSplitController.SampleCutCurveNorm(k / 6f, out _);
                        float bx = winLeft + cp.X * winW;
                        float by = winTop + cp.Y * winH;
                        spawnBurst(bx, by, 14, "glass");
                        spawnBurst(bx, by, 10, "purple");
                    }
                    Console.WriteLine("[PRIME SPLIT] 咔嚓！真实泰拉瑞亚窗口斜着劈成两半！左手死死抓着左半块 -> 机械炮瞄准右半块开轰！");
                }

                // LEFT SHARD: Physically HELD BY ITS REAL WIN11 TITLE BAR in Skeletron Prime's left claw (pulled well left so Right Shard has tons of room!)
                float openP = EaseOutCubic(sinceSplit / 0.40f);
                float leftPullX = MathF.Min(138f, MathF.Max(78f, winLeft - 24f));
                Vector2 leftGripTarget = new Vector2(
                    winLeft + winW * 0.24f - leftPullX * openP + MathF.Sin(sinceSplit * 2.6f) * 7f,
                    winTop + 15f - 22f * openP + MathF.Cos(sinceSplit * 3.1f) * 5f);
                Vector2? leftRecoilImpulse = null;
                float leftRecoilOmega = 0f;

                // Stage 2B (0.00..0.72s): Left held by title bar; Right cracks open diagonally while PrimeCannon aims into the gap & CHARGES UP!
                // Stage 2C (0.72..0.92s): BOOM! PrimeCannon fires big spinning vanilla Prime Bomb straight across the diagonal gap!
                // Stage 2D (0.92s+):      DIRECT HIT -> PrimeVice LETS GO & retracts naturally -> Right Shard flies into wall & tips over on RIGHT side (ZERO overlap!)
                if (sinceSplit < 0.72f)
                {
                    _cannonCharge = Clamp((sinceSplit - 0.22f) / 0.50f, 0f, 1f);
                    _cannonBombActive = false;
                    splitCtrl.SetRightShardHeldPose(64f * openP, 18f * openP, 0.09f * openP);
                    if (_cannonCharge > 0.2f && _rng.NextDouble() < 0.55)
                        spawnBurst(winCenterX - 38f, winTop + winH * 0.44f, 2, "purple");
                }
                else if (sinceSplit < 0.92f)
                {
                    _cannonCharge = 0f;
                    splitCtrl.SetRightShardHeldPose(64f, 18f, 0.09f);

                    float flyP = Clamp((sinceSplit - 0.72f) / 0.20f, 0f, 1f);
                    if (!_didCannonFire)
                    {
                        _didCannonFire = true;
                        _cannonFlash = 1.0f;
                        _cannonBombStart = new Vector2(winCenterX - 34f, winTop + winH * 0.44f);
                        _cannonBombEnd = splitCtrl.GetRightCutImpactWorldPos();
                        _cannonBombPos = _cannonBombStart;
                        _cannonBombActive = true;
                        leftRecoilImpulse = new Vector2(-170f, -50f);
                        leftRecoilOmega = -0.8f;
                        queueCmd("PRIME_CANNON_BLAST_SFX");
                        spawnBurst(_cannonBombStart.X, _cannonBombStart.Y, 34, "purple");
                        spawnBurst(_cannonBombStart.X, _cannonBombStart.Y, 22, "glass");
                        shakeTime = 0.16f;
                        shakeAmp = 8f;
                        Console.WriteLine("[PRIME CANNON FIRE] 砰！机械炮发射巨型炮弹直轰右半窗口！");
                    }

                    _cannonBombPos = Vector2.Lerp(_cannonBombStart, _cannonBombEnd, flyP);
                    _cannonBombRot += dt * 22f;
                    spawnBurst(_cannonBombPos.X - 8f, _cannonBombPos.Y, 3, "purple");
                }
                else
                {
                    _cannonCharge = 0f;
                    _cannonBombActive = false;
                    if (!_didCannonImpact)
                    {
                        _didCannonImpact = true;
                        _cannonImpactFlash = 1.0f;
                        _cannonImpactPos = splitCtrl.GetRightCutImpactWorldPos();

                        // PRIME LETS GO -> LAUNCH RIGHT SHARD WITH HIGH POP-UP ARC & STRONG CLOCKWISE SPIN SO IT ALWAYS FLIPS OVER!
                        float spinRand = 5.4f + (float)_rng.NextDouble() * 1.1f;
                        float vxScale = Clamp(monW / 1920f, 0.90f, 1.35f);
                        splitCtrl.LaunchRightShardFreePhysics(blastVx: 780f * vxScale, blastVy: -580f, blastOmega: spinRand);
                        leftRecoilImpulse = new Vector2(-210f, -65f);
                        leftRecoilOmega = -1.0f;

                        queueCmd("PRIME_SPLIT_CRACK_SFX");
                        spawnBurst(_cannonImpactPos.X, _cannonImpactPos.Y, 72, "purple");
                        spawnBurst(_cannonImpactPos.X, _cannonImpactPos.Y, 52, "glass");
                        spawnBurst(_cannonImpactPos.X, _cannonImpactPos.Y, 26, "blood");
                        shakeTime = 0.36f;
                        shakeAmp = 17f;
                        Console.WriteLine("[PRIME BLAST IMPACT] 轰隆！！机械钳松手，右半窗口飞撞右侧屏幕并自然砸落翻倒（不与左半窗重叠）！");
                    }

                    RECT workR = Win32.GetWorkAreaForWindow(tmlHwnd);
                    float taskbarTopOv = (workR.Height > 200) ? MathF.Min(monitorR.Height - 10f, workR.Bottom - ovY) : (monitorR.Height - 50f);
                    splitCtrl.StepFreeRightShardPhysics(dt, monW, taskbarTopOv, now, spawnBurst, queueCmd, ref shakeTime, ref shakeAmp);
                }

                // Step Left Shard's live physical title-bar suspension every frame!
                splitCtrl.HoldLeftShardInHand(leftGripTarget, dt, leftRecoilImpulse, leftRecoilOmega);
                _moltenHeat = MathF.Max(0.28f, 1.0f - sinceSplit * 0.16f);

                // Arms track the real physical shards!
                //   Arm 3 (PrimeLaser) pinches RIGHT ON THE LEFT SHARD'S REAL WIN11 TITLE BAR!
                //   Arm 1 (PrimeSaw) supports the Left Shard's lower-left edge!
                //   Arm 0 (PrimeCannon) aims & blasts the Right Shard!
                //   Arm 2 (PrimeVice) holds Right Shard title bar briefly, then LETS GO & retracts back near Prime's shoulder!
                Vector2 liveLeftGrip = splitCtrl.GetLeftHandGripWorldPos();
                Vector2 liveLeftSupport = splitCtrl.GetLeftLowerSupportWorldPos();
                Vector2 liveRightGrip = splitCtrl.GetRightHandGripWorldPos();

                TargetArmOv[3] = liveLeftGrip + new Vector2(0f, -4f);
                TargetArmRot[3] = 0.08f + splitCtrl.LeftShard.Rot;
                TargetArmOv[1] = liveLeftSupport + new Vector2(-10f, 4f);
                TargetArmRot[1] = -0.85f + splitCtrl.LeftShard.Rot;

                if (sinceSplit < 1.30f)
                {
                    PrimeHeadSpin = sinceSplit < 0.20f;
                    float recoilX = _cannonFlash * 68f;
                    TargetHeadOv = new Vector2(
                        winCenterX - 55f - recoilX + MathF.Sin(sinceSplit * 3.8f) * 42f,
                        MathF.Max(70f, winTop - 75f + MathF.Cos(sinceSplit * 4.5f) * 24f));
                    float chargeShake = _cannonCharge > 0f ? MathF.Sin(sinceSplit * 85f) * 4f * _cannonCharge : 0f;
                    float recoil = _cannonFlash * 44f;
                    TargetArmOv[0] = new Vector2(winCenterX - 60f - recoil + chargeShake, winTop + winH * 0.44f);
                    TargetArmRot[0] = -MathF.PI * 0.5f;

                    if (!_didCannonImpact)
                    {
                        TargetArmOv[2] = liveRightGrip + new Vector2(0f, -4f);
                        TargetArmRot[2] = 0.08f + splitCtrl.RightShard.Rot;
                    }
                    else
                    {
                        // PrimeVice immediately LETS GO & retracts naturally back near Prime's right shoulder!
                        TargetArmOv[2] = new Vector2(winCenterX + 108f, winTop - 16f);
                        TargetArmRot[2] = -0.45f;
                    }
                }
                else
                {
                    PrimeHeadSpin = false;
                    float idleT = sinceSplit - 1.30f;
                    TargetHeadOv = new Vector2(
                        winCenterX + MathF.Sin(idleT * 2.6f) * 95f,
                        MathF.Max(72f, winTop - 68f + MathF.Sin(idleT * 3.8f) * 32f));
                    TargetArmOv[0] = new Vector2(winCenterX + 14f, winTop + winH * 0.30f + MathF.Sin(idleT * 3f) * 10f);
                    TargetArmRot[0] = -1.10f + MathF.Sin(idleT * 2.5f) * 0.15f;
                    // Relaxed smug claw hover right beside Prime's head (NOT stuck way out on the far right!)
                    TargetArmOv[2] = new Vector2(winCenterX + 115f + MathF.Cos(idleT * 2.4f) * 14f, winTop - 6f + MathF.Sin(idleT * 3.0f) * 12f);
                    TargetArmRot[2] = -0.35f + MathF.Sin(idleT * 3.6f) * 0.16f;

                    // Once Right Shard slams wall & tumbles onto bottom-right (~1.85s after split):
                    // Keep ONLY Left Shard held; rip REAL Win11 Taskbar -> pluck 3 real icons straight at player -> snap taskbar in half -> throw both halves!
                    if (_autoBrokenFightAfterSaw && sinceSplit >= 1.85f)
                    {
                        Phase = PrimePhase.BrokenFightAwaitGodmode;
                        _phaseTime = 0;
                        _brokenShots.Clear();
                        _holdingPluckedIcon = false;
                        _brokenNextBombAt = 0.45;
                        _brokenNextRattleSfxAt = 0.90;
                        _brokenGodmodeTriggered = false;
                        _brokenGodmodeElapsed = 0;
                        _brokenQuestionFreeze = false;
                        _didBrokenQuestionSfx = false;
                        _brokenShieldTimer = 0f;
                        _didTaskbarRip = false;
                        _taskbarIconsPlucked = 0;
                        _taskbarIconsThrown = 0;
                        _didBeginTaskbarBend = false;
                        _didSnapTaskbar = false;
                        _didThrowRightTaskbarHalf = false;
                        _didThrowLeftTaskbarHalf = false;
                        _lastBendSparkAt = -10;
                        _prevLmbDown = (Win32.GetAsyncKeyState(0x01) & 0x8000) != 0;
                        Win32.SafeSetWindowText(tmlHwnd, "泰拉瑞亚：左手拎窗晃，右窗吃炮弹！！");
                        Console.WriteLine("[TASKBAR PLUCK & SNAP!] 拎左碎窗狂晃 + 直线可躲避炮弹 -> 拔起真 Win11 任务栏 -> 左手拿着右手连扣 3 个真图标直线砸你 -> 掰断任务栏两截扔向你！(命中真实掉血，点右碎窗 HERO 无敌进入 20 弹窗！)");
                    }
                }
            }
        }
        else if (Phase == PrimePhase.BrokenFightAwaitGodmode)
        {
            PrimeTakeover = true;
            float t = (float)_phaseTime;
            if (_brokenShieldTimer > 0f) _brokenShieldTimer = MathF.Max(0f, _brokenShieldTimer - dt);

            // Rhythmic violent Left-Shard shaking bursts (every 1.75s, a 0.42s rapid high-frequency rattle!)
            float rattleCycle = t % 1.75f;
            bool inRattle = !_brokenQuestionFreeze && t > 0.45f && rattleCycle >= 1.15f && rattleCycle < 1.57f;
            float rattleAmp = inRattle ? 24f : 0f;
            float rattleX = inRattle ? MathF.Sin(t * 72f) * rattleAmp : 0f;
            float rattleY = inRattle ? MathF.Cos(t * 86f) * (rattleAmp * 0.85f) : 0f;

            if (inRattle && t >= _brokenNextRattleSfxAt)
            {
                _brokenNextRattleSfxAt = t + 0.14;
                queueCmd("PRIME_SAW_SPARK_SFX");
                Vector2 lEdge = splitCtrl.LeftShard.LocalToWorld(new Vector2(winW * 0.36f, winH * 0.45f));
                spawnBurst(lEdge.X, lEdge.Y, 10, "glass");
            }

            // ONLY LEFT SHARD IS HELD & SHAKEN BY ARM 3 (Top-Left PrimeLaser, seamlessly carried over from SawCutWindow!)
            float freezeMul = _brokenQuestionFreeze ? 0f : 1f;
            float leftPullX = MathF.Min(138f, MathF.Max(78f, winLeft - 24f));
            Vector2 leftGripTarget = new(
                winLeft + winW * 0.24f - leftPullX + (MathF.Sin(t * 3.1f) * 20f + rattleX) * freezeMul,
                winTop + 15f - 18f + (MathF.Cos(t * 3.8f) * 28f + rattleY) * freezeMul);
            splitCtrl.HoldLeftShardInHand(leftGripTarget, dt,
                extraImpulse: inRattle ? new Vector2(rattleX * 12f, rattleY * 14f) * dt : null,
                extraOmegaKick: inRattle ? MathF.Sin(t * 64f) * 2.2f * dt : 0f);

            // RIGHT SHARD STAYS FREE ON THE BOTTOM-RIGHT (drops 46px with a thud when real Win11 taskbar gets ripped out!)
            RECT workR = Win32.GetWorkAreaForWindow(tmlHwnd);
            float taskbarTopOv = (workR.Height > 200) ? MathF.Min(monitorR.Height - 10f, workR.Bottom - ovY) : (monitorR.Height - 50f);
            float rightFloorY = _taskbarCtrl.IsRipped ? (monitorR.Height - 6f) : taskbarTopOv;
            splitCtrl.StepFreeRightShardPhysics(dt, monW, rightFloorY, now, spawnBurst, queueCmd, ref shakeTime, ref shakeAmp);

            _moltenHeat = inRattle ? 0.65f : (0.28f + 0.08f * MathF.Sin(t * 5f));

            // Compute EXACT live position of the player ON THE FALLEN RIGHT SHARD (or Left Shard if player walked left)
            Vector2 unsplitPlayerOv = hasFreshTml && latestTml!.InWorld
                ? viewportToOverlay(latestTml.PlayerVx, latestTml.PlayerVy)
                : new Vector2(winCenterX + winW * 0.14f, winTop + winH * 0.65f);
            Vector2 shardPlayerPos = splitCtrl.MapOverlayPointToShard(unsplitPlayerOv, out bool playerOnRight, out _);
            _brokenShieldPos = shardPlayerPos;

            // Dynamic boss head movement: figure-8 patrol + physically dives down to rip Win11 taskbar + tracks each icon throw & snap!
            PrimeHeadSpin = inRattle || (_didBeginTaskbarBend && !_didSnapTaskbar);
            Vector2 desiredHead = new(
                Clamp(winCenterX + MathF.Sin(t * 2.1f) * 125f * freezeMul, 160f, monW - 160f),
                Clamp(winTop - 48f + MathF.Sin(t * 3.3f) * 46f * freezeMul, 74f, monitorR.Height * 0.48f));
            if (!_brokenGodmodeTriggered)
            {
                if (t >= 1.35f && t < 1.90f)
                {
                    // Dive boldly down toward the bottom of the screen to rip the real Win11 Taskbar with full body weight!
                    float dp = EaseInOutCubic(Clamp((t - 1.35f) / 0.45f, 0f, 1f));
                    desiredHead = Vector2.Lerp(desiredHead, new Vector2(monW * 0.52f, MathF.Min(monitorR.Height * 0.62f, taskbarTopOv - 185f)), dp);
                }
                else if (t >= 1.90f && t < 2.50f)
                {
                    // Surge high back up while hoisting the Win11 taskbar into mid-air!
                    float up = EaseOutCubic((t - 1.90f) / 0.60f);
                    desiredHead = Vector2.Lerp(
                        new Vector2(monW * 0.52f, MathF.Min(monitorR.Height * 0.62f, taskbarTopOv - 185f)),
                        new Vector2(monW * 0.50f, MathF.Max(78f, monitorR.Height * 0.16f)),
                        up);
                }
                else if (t >= 2.50f && t < 5.80f && _taskbarCtrl.IsRipped)
                {
                    // Sway & lean right into each real icon pluck & throw!
                    int curIcon = Math.Clamp((int)((t - 2.50f) / 1.10f), 0, Math.Max(0, _taskbarCtrl.DetectedIconCount - 1));
                    Vector2 iconSpot = _taskbarCtrl.GetIconWorldPos(curIcon);
                    float subT = (t - 2.50f) - curIcon * 1.10f;
                    float lungeY = subT >= 0.72f ? 52f : (subT >= 0.36f ? -26f : 12f);
                    desiredHead = new Vector2(
                        Clamp(Lerp(monW * 0.50f, iconSpot.X, 0.55f) + MathF.Sin(t * 3.4f) * 35f, 160f, monW - 160f),
                        Clamp(_taskbarHoldCenterOv.Y - 125f + lungeY + MathF.Cos(t * 3.8f) * 20f, 74f, monitorR.Height * 0.42f));
                }
                else if (t >= 5.80f && t < 6.55f)
                {
                    // Dip low & tremble right behind the bending Win11 taskbar!
                    float bp = Clamp((t - 5.80f) / 0.75f, 0f, 1f);
                    desiredHead = new Vector2(
                        monW * 0.50f + MathF.Sin(t * 65f) * (4f + bp * 8f),
                        Clamp(_taskbarHoldCenterOv.Y - 90f + bp * 42f, 76f, monitorR.Height * 0.44f));
                }
                else if (t >= 6.55f && t < 8.15f)
                {
                    // Recoil UP on snap -> lean RIGHT for Right Half throw -> swing LEFT for Left Half throw!
                    float swingX = t < 7.15f ? +145f : -135f;
                    float dipY = (t >= 7.02f && t <= 7.22f) || (t >= 7.72f && t <= 7.95f) ? 56f : -18f;
                    desiredHead = new Vector2(
                        Clamp(monW * 0.50f + swingX, 160f, monW - 160f),
                        Clamp(_taskbarHoldCenterOv.Y - 115f + dipY, 74f, monitorR.Height * 0.42f));
                }
            }
            TargetHeadOv = desiredHead;

            // ARM 3 (Top-Left PrimeLaser) holds & shakes ONLY Left Shard's Win11 title bar!
            TargetArmOv[3] = splitCtrl.GetLeftHandGripWorldPos() + new Vector2(0f, -2f);
            TargetArmRot[3] = 0.08f + splitCtrl.LeftShard.Rot;

            // ARM 0 (Top-Right PrimeCannon) aims & fires straight-line dodgeable bombs!
            Vector2 cannonPos = desiredHead + new Vector2(158f + MathF.Sin(t * 3.2f) * 16f * freezeMul, -20f + MathF.Cos(t * 2.7f) * 12f * freezeMul);
            Vector2 cAim = shardPlayerPos - cannonPos;
            TargetArmOv[0] = cannonPos;
            TargetArmRot[0] = MathF.Atan2(cAim.Y, cAim.X) - MathF.PI * 0.5f;

            // =========================================================================
            // ARM 1 (左手 PrimeSaw) & ARM 2 (右手钢钳 PrimeVice):
            // 1.35..1.90s: Rip REAL Win11 Taskbar off bottom
            // 1.90..2.50s: Hoist taskbar & Left Hand (Arm 1) holds it steady!
            // 2.50..5.80s: Right Claw (Arm 2) plucks 3 REAL Win11 icons & throws STRAIGHT at player (dodgeable!)
            // 5.80..6.55s: Both hands bend the holey taskbar in the middle -> 6.55s SNAP IN HALF!
            // 6.55..8.15s: Throw Right Taskbar Half (7.05s) & Left Taskbar Half (7.75s) STRAIGHT at player (dodgeable!)
            // =========================================================================
            Vector2 leftSupportPos = splitCtrl.GetLeftLowerSupportWorldPos() + new Vector2(-10f, 4f);
            Vector2 viceRestPos = desiredHead + new Vector2(138f + MathF.Cos(t * 2.8f) * 14f * freezeMul, 64f + MathF.Sin(t * 3.1f) * 12f * freezeMul);
            _taskbarHoldCenterOv = new Vector2(
                monW * 0.50f + MathF.Sin(t * 2.1f) * 14f * freezeMul,
                Clamp(monitorR.Height * 0.30f, 175f, winTop + 135f) + MathF.Cos(t * 2.6f) * 8f * freezeMul);

            if (_brokenGodmodeTriggered)
            {
                _holdingPluckedIcon = false;
                if (_taskbarCtrl.IsRipped && !_taskbarCtrl.IsRestingBehindShards)
                    _taskbarCtrl.ReleaseToCrookedRest(new Vector2(-460f, -140f), 0.45f);
                _taskbarCtrl.StepFreePhysics(dt, monW, monitorR.Height);
                TargetArmOv[1] = leftSupportPos;
                TargetArmRot[1] = -0.85f + splitCtrl.LeftShard.Rot;
                TargetArmOv[2] = viceRestPos;
                TargetArmRot[2] = -0.35f;
            }
            else if (t < 1.35f)
            {
                // Initial dodgeable cannon barrage on fallen Right Shard
                TargetArmOv[1] = leftSupportPos;
                TargetArmRot[1] = -0.85f + splitCtrl.LeftShard.Rot;
                TargetArmOv[2] = viceRestPos;
                TargetArmRot[2] = -0.25f;
            }
            else if (t < 1.90f)
            {
                // 1.35..1.90s: Right steel claw (Arm 2) swoops DOWN & RIPS the real Win11 Taskbar!
                float sp = EaseInOutCubic(Clamp((t - 1.35f) / 0.45f, 0f, 1f));
                Vector2 grabPt = new(monW * 0.50f, MathF.Min(monitorR.Height - 18f, taskbarTopOv + 24f));
                TargetArmOv[1] = leftSupportPos;
                TargetArmRot[1] = -0.85f + splitCtrl.LeftShard.Rot;
                TargetArmOv[2] = Vector2.Lerp(viceRestPos, grabPt, sp);
                TargetArmRot[2] = Lerp(-0.25f, 0f, sp);

                if (!_didTaskbarRip && t >= 1.82f)
                {
                    _didTaskbarRip = true;
                    if (_taskbarCtrl.BeginRip(monitorR, overlayHwnd, ovX, ovY))
                    {
                        queueCmd("PRIME_SPLIT_CRACK_SFX");
                        spawnBurst(grabPt.X, grabPt.Y, 46, "glass");
                        spawnBurst(grabPt.X, grabPt.Y, 24, "purple");
                        splitCtrl.ApplyRightShardHitImpulse(new Vector2(24f, 95f), 0.16f);
                        shakeTime = 0.24f;
                        shakeAmp = 12f;
                        Win32.SafeSetWindowText(tmlHwnd, "泰拉瑞亚：卧槽它把 Win11 任务栏拔起来了！！");
                    }
                }
            }
            else if (t < 2.50f && _taskbarCtrl.IsRipped)
            {
                // 1.90..2.50s: Hoist entire real Win11 taskbar up horizontally & hand off to Left Hand (Arm 1)!
                float hp = EaseOutCubic((t - 1.90f) / 0.60f);
                Vector2 barPos = Vector2.Lerp(_taskbarCtrl.OrigCenterOv, _taskbarHoldCenterOv, hp);
                _taskbarCtrl.Pos = barPos;
                _taskbarCtrl.Rot = MathF.Sin(hp * MathF.PI) * -0.06f;

                Vector2 leftGrip = _taskbarCtrl.GetLeftHoldGripWorldPos();
                TargetArmOv[1] = Vector2.Lerp(leftSupportPos, leftGrip, hp);
                TargetArmRot[1] = 0f;

                Vector2 rightReady = _taskbarCtrl.GetIconWorldPos(0) + new Vector2(40f, -75f);
                TargetArmOv[2] = Vector2.Lerp(barPos, rightReady, hp);
                TargetArmRot[2] = 0.12f;

                if (t >= 2.35f && t - dt < 2.35f)
                    Win32.SafeSetWindowText(tmlHwnd, "泰拉瑞亚：左手拿任务栏，右手扣我图标砸我？？");
            }
            else if (t < 5.80f && _taskbarCtrl.IsRipped)
            {
                // 2.50..5.80s: Left Hand (Arm 1) holds Win11 Taskbar steady; Right Claw (Arm 2) PLUCKS & STRAIGHT-THROWS 3 REAL ICONS!
                _taskbarCtrl.Pos = _taskbarHoldCenterOv;
                _taskbarCtrl.Rot = MathF.Sin(t * 2.5f) * 0.025f;
                TargetArmOv[1] = _taskbarCtrl.GetLeftHoldGripWorldPos();
                TargetArmRot[1] = _taskbarCtrl.Rot;

                int maxIcons = Math.Min(3, Math.Max(1, _taskbarCtrl.DetectedIconCount));
                float iconTime = t - 2.50f;
                int slotIdx = Math.Clamp((int)(iconTime / 1.10f), 0, maxIcons - 1);
                float subT = iconTime - slotIdx * 1.10f;

                Vector2 iconSpot = _taskbarCtrl.GetIconWorldPos(slotIdx);
                Vector2 windupSpot = iconSpot + new Vector2(128f, -92f);
                Vector2 aimDir = shardPlayerPos - windupSpot;
                float aimLen = MathF.Max(1f, aimDir.Length());
                Vector2 aimNorm = aimDir / aimLen;

                if (subT < 0.36f)
                {
                    // Reach right onto the real Win11 icon!
                    float rp = EaseOutCubic(subT / 0.36f);
                    TargetArmOv[2] = Vector2.Lerp(viceRestPos, iconSpot, rp);
                    TargetArmRot[2] = 0f;
                }
                else if (subT < 0.72f)
                {
                    // PLUCK the real icon right out of the taskbar (leaves a real hole!) & wind up!
                    if (_taskbarIconsPlucked <= slotIdx)
                    {
                        _taskbarIconsPlucked = slotIdx + 1;
                        if (_taskbarCtrl.PluckIcon(slotIdx, out Texture2D pluckedTex, out Vector2 pluckedPos))
                        {
                            _heldIconTex = pluckedTex;
                            _holdingPluckedIcon = true;
                            _heldIconPos = pluckedPos;
                        }
                        queueCmd("PRIME_SAW_SPARK_SFX");
                        spawnBurst(iconSpot.X, iconSpot.Y, 22, "glass");
                        spawnBurst(iconSpot.X, iconSpot.Y, 12, "purple");
                        shakeTime = MathF.Max(shakeTime, 0.10f);
                        shakeAmp = MathF.Max(shakeAmp, 5f);
                        Console.WriteLine($"[ICON PLUCK {slotIdx + 1}/3] 钢钳把真实 Win11 任务栏第 {slotIdx + 1} 个图标硬扣下来了！");
                    }
                    float wp = EaseOutCubic((subT - 0.36f) / 0.36f);
                    Vector2 curArm = Vector2.Lerp(iconSpot, windupSpot, wp);
                    TargetArmOv[2] = curArm;
                    TargetArmRot[2] = Lerp(0f, -0.55f, wp);
                    _heldIconPos = curArm + new Vector2(0f, 18f);
                }
                else
                {
                    // STRAIGHT-LINE THROW toward shardPlayerPos (ZERO homing -> 100% dodgeable!)
                    if (_taskbarIconsThrown <= slotIdx)
                    {
                        _taskbarIconsThrown = slotIdx + 1;
                        _holdingPluckedIcon = false;
                        Vector2 launchFrom = windupSpot;
                        Vector2 dir = shardPlayerPos - launchFrom;
                        float len = MathF.Max(1f, dir.Length());
                        Vector2 straightVel = (dir / len) * 760f;
                        _brokenShots.Add(new BrokenShardShot
                        {
                            Kind = 2,
                            IconTex = _heldIconTex,
                            Pos = launchFrom,
                            Vel = straightVel,
                            Rot = 0f,
                            SpinVel = (slotIdx % 2 == 0 ? 11.5f : -11.5f),
                            Life = 0f,
                            MaxLife = 2.6f
                        });
                        queueCmd("SOUND_TICK");
                        spawnBurst(launchFrom.X, launchFrom.Y, 14, "purple");
                        if (slotIdx == 1)
                            Win32.SafeSetWindowText(tmlHwnd, "泰拉瑞亚：别扣了！！任务栏都漏风了！！");
                    }
                    float fp = EaseOutCubic((subT - 0.72f) / 0.36f);
                    TargetArmOv[2] = Vector2.Lerp(windupSpot, windupSpot + aimNorm * 95f, fp);
                    TargetArmRot[2] = MathF.Atan2(aimNorm.Y, aimNorm.X) - MathF.PI * 0.5f;
                }
            }
            else if (t < 6.55f && _taskbarCtrl.IsRipped)
            {
                // 5.80..6.55s: BOTH HANDS GRIP & VIOLENTLY BEND THE HOLEY WIN11 TASKBAR IN THE MIDDLE!
                _holdingPluckedIcon = false;
                if (!_didBeginTaskbarBend)
                {
                    _didBeginTaskbarBend = true;
                    _taskbarCtrl.BeginBendAndPrepareHalves();
                    Win32.SafeSetWindowText(tmlHwnd, "泰拉瑞亚：等等…它要把任务栏掰断了！！");
                }
                float bp = Clamp((t - 5.80f) / 0.75f, 0f, 1f);
                float bendRad = bp * bp * 0.42f;
                float vib = bp * 9f;
                Vector2 hinge = _taskbarHoldCenterOv + new Vector2(MathF.Sin(t * 95f) * vib, MathF.Cos(t * 88f) * vib);
                _taskbarCtrl.SetBendPose(hinge, bendRad, out Vector2 lGrip, out Vector2 rGrip);
                TargetArmOv[1] = lGrip;
                TargetArmRot[1] = bendRad;
                TargetArmOv[2] = rGrip;
                TargetArmRot[2] = -bendRad;

                if (t - _lastBendSparkAt >= 0.14)
                {
                    _lastBendSparkAt = t;
                    queueCmd("PRIME_SAW_SPARK_SFX");
                    spawnBurst(hinge.X, hinge.Y, 14, "glass");
                    spawnBurst(hinge.X, hinge.Y, 8, "purple");
                    shakeTime = MathF.Max(shakeTime, 0.08f);
                    shakeAmp = MathF.Max(shakeAmp, 3f + bp * 5f);
                }
            }
            else if (t < 8.15f && _taskbarCtrl.IsRipped)
            {
                // 6.55s SNAP!! -> 7.05s HURL RIGHT HALF STRAIGHT -> 7.75s HURL LEFT HALF STRAIGHT (100% dodgeable!)
                if (!_didSnapTaskbar)
                {
                    _didSnapTaskbar = true;
                    _taskbarCtrl.SnapInHalf();
                    queueCmd("PRIME_SPLIT_CRACK_SFX");
                    spawnBurst(_taskbarHoldCenterOv.X, _taskbarHoldCenterOv.Y, 64, "glass");
                    spawnBurst(_taskbarHoldCenterOv.X, _taskbarHoldCenterOv.Y, 36, "purple");
                    shakeTime = 0.28f;
                    shakeAmp = 15f;
                    Win32.SafeSetWindowText(tmlHwnd, "泰拉瑞亚：咔嚓！！Win11 任务栏真被掰成两截了！！");
                }

                // Right Half windup (6.55..7.05s) -> straight throw at 7.05s!
                if (!_didThrowRightTaskbarHalf)
                {
                    float rp = EaseOutCubic(Clamp((t - 6.55f) / 0.50f, 0f, 1f));
                    Vector2 rGrip = Vector2.Lerp(_taskbarHoldCenterOv + new Vector2(180f, 0f), _taskbarHoldCenterOv + new Vector2(265f, -72f), rp);
                    _taskbarCtrl.SetRightHalfHeld(rGrip, Lerp(-0.42f, -0.78f, rp));
                    TargetArmOv[2] = rGrip;
                    TargetArmRot[2] = -0.55f;

                    if (t >= 7.05f)
                    {
                        _didThrowRightTaskbarHalf = true;
                        Vector2 dir = shardPlayerPos - _taskbarCtrl.RightHalfPos;
                        float len = MathF.Max(1f, dir.Length());
                        _taskbarCtrl.LaunchRightHalfStraight((dir / len) * 840f, spinOmega: 9.5f);
                        queueCmd("PRIME_CANNON_BLAST_SFX");
                        spawnBurst(_taskbarCtrl.RightHalfPos.X, _taskbarCtrl.RightHalfPos.Y, 24, "purple");
                        Console.WriteLine("[TASKBAR HALF THROW 1/2] 右半截 Win11 任务栏直线砸向主角（可躲避！）");
                    }
                }
                else
                {
                    TargetArmOv[2] = viceRestPos;
                    TargetArmRot[2] = -0.35f;
                }

                // Left Half windup (6.55..7.75s) -> straight throw at 7.75s!
                if (!_didThrowLeftTaskbarHalf)
                {
                    float lp = EaseOutCubic(Clamp((t - 7.05f) / 0.70f, 0f, 1f));
                    Vector2 lGrip = Vector2.Lerp(_taskbarHoldCenterOv + new Vector2(-180f, 0f), _taskbarHoldCenterOv + new Vector2(-245f, -68f), lp);
                    _taskbarCtrl.SetLeftHalfHeld(lGrip, Lerp(0.42f, 0.78f, lp));
                    TargetArmOv[1] = lGrip;
                    TargetArmRot[1] = 0.55f;

                    if (t >= 7.75f)
                    {
                        _didThrowLeftTaskbarHalf = true;
                        Vector2 dir = shardPlayerPos - _taskbarCtrl.LeftHalfPos;
                        float len = MathF.Max(1f, dir.Length());
                        _taskbarCtrl.LaunchLeftHalfStraight((dir / len) * 840f, spinOmega: -9.5f);
                        queueCmd("PRIME_CANNON_BLAST_SFX");
                        spawnBurst(_taskbarCtrl.LeftHalfPos.X, _taskbarCtrl.LeftHalfPos.Y, 24, "purple");
                        Win32.SafeSetWindowText(tmlHwnd, "泰拉瑞亚：快点右下碎窗里的 HERO【无敌】！！");
                        Console.WriteLine("[TASKBAR HALF THROW 2/2] 左半截 Win11 任务栏直线砸向主角（可躲避！）-> 现在可以点右下碎窗里的 HERO【无敌】！");
                    }
                }
                else
                {
                    TargetArmOv[1] = leftSupportPos;
                    TargetArmRot[1] = -0.85f + splitCtrl.LeftShard.Rot;
                }

                _taskbarCtrl.StepFreePhysics(dt, monW, monitorR.Height);
            }
            else
            {
                // 8.15s+: Both broken taskbar halves settle out of the way; arms keep up dodgeable pressure while waiting for HERO Godmode click!
                _taskbarCtrl.StepFreePhysics(dt, monW, monitorR.Height);
                TargetArmOv[1] = leftSupportPos;
                TargetArmRot[1] = -0.85f + splitCtrl.LeftShard.Rot;
                TargetArmOv[2] = viceRestPos;
                TargetArmRot[2] = -0.35f + MathF.Sin(t * 3.4f) * 0.14f;
            }

            // TRUE DODGEABLE HIT CHECK for thrown snapped Win11 Taskbar Halves!
            if (_taskbarCtrl.IsSnapped)
            {
                if (_taskbarCtrl.RightHalfThrown && !_taskbarCtrl.RightHalfTumbling && !_taskbarCtrl.RightHalfHitPlayer)
                {
                    if (Vector2.Distance(_taskbarCtrl.RightHalfPos, shardPlayerPos) <= 68f)
                    {
                        _taskbarCtrl.RightHalfHitPlayer = true;
                        _taskbarCtrl.DeflectHalfToTumble(isRight: true, new Vector2(-360f, -310f), 6.5f);
                        _cannonImpactPos = shardPlayerPos;
                        _cannonImpactFlash = 0.95f;
                        spawnBurst(shardPlayerPos.X, shardPlayerPos.Y, 54, "glass");
                        spawnBurst(shardPlayerPos.X, shardPlayerPos.Y, 32, _brokenGodmodeTriggered ? "bone" : "blood");
                        queueCmd("PRIME_BIG_HIT_PLAYER");
                        if (playerOnRight) splitCtrl.ApplyRightShardHitImpulse(new Vector2(180f, -320f), 1.15f);
                        shakeTime = MathF.Max(shakeTime, 0.30f);
                        shakeAmp = MathF.Max(shakeAmp, 15f);
                    }
                }
                if (_taskbarCtrl.LeftHalfThrown && !_taskbarCtrl.LeftHalfTumbling && !_taskbarCtrl.LeftHalfHitPlayer)
                {
                    if (Vector2.Distance(_taskbarCtrl.LeftHalfPos, shardPlayerPos) <= 68f)
                    {
                        _taskbarCtrl.LeftHalfHitPlayer = true;
                        _taskbarCtrl.DeflectHalfToTumble(isRight: false, new Vector2(-420f, -290f), -6.5f);
                        _cannonImpactPos = shardPlayerPos;
                        _cannonImpactFlash = 0.95f;
                        spawnBurst(shardPlayerPos.X, shardPlayerPos.Y, 54, "glass");
                        spawnBurst(shardPlayerPos.X, shardPlayerPos.Y, 32, _brokenGodmodeTriggered ? "bone" : "blood");
                        queueCmd("PRIME_BIG_HIT_PLAYER");
                        if (playerOnRight) splitCtrl.ApplyRightShardHitImpulse(new Vector2(160f, -300f), 1.05f);
                        shakeTime = MathF.Max(shakeTime, 0.30f);
                        shakeAmp = MathF.Max(shakeAmp, 15f);
                    }
                }
            }

            // Fire STRAIGHT-LINE DODGEABLE Prime Bombs (Arm 0) — paused briefly during taskbar icon pluck so icons take center stage!
            bool allowCannonFire = !_brokenQuestionFreeze && (t < 1.85f || t >= 8.20f || _brokenGodmodeTriggered);
            if (allowCannonFire && t >= _brokenNextBombAt)
            {
                _brokenNextBombAt = t + (_brokenGodmodeTriggered ? 0.34 : 0.92);
                Vector2 dir = shardPlayerPos - cannonPos;
                float len = MathF.Max(1f, dir.Length());
                Vector2 vel = (dir / len) * 760f;
                _brokenShots.Add(new BrokenShardShot
                {
                    Kind = 0,
                    Pos = cannonPos,
                    Vel = vel,
                    Rot = 0f,
                    SpinVel = 22f,
                    Life = 0f,
                    MaxLife = 2.6f
                });
                _cannonFlash = 0.75f;
                spawnBurst(cannonPos.X, cannonPos.Y, 10, "purple");
                queueCmd("SOUND_TICK");
            }

            // Advance ALL straight-line dodgeable shots (Bombs, Lasers, Plucked Real Win11 Icons) — ZERO homing!
            for (int i = _brokenShots.Count - 1; i >= 0; i--)
            {
                var sh = _brokenShots[i];
                sh.Life += dt;
                sh.Pos += sh.Vel * dt;
                sh.Rot = sh.Kind == 1
                    ? (MathF.Atan2(sh.Vel.Y, sh.Vel.X) + MathF.PI * 0.5f)
                    : (sh.Rot + sh.SpinVel * dt);

                float hitRad = sh.Kind == 2 ? 48f : 40f;
                float dToP = Vector2.Distance(sh.Pos, shardPlayerPos);
                bool hitPlayer = dToP <= hitRad;
                bool outOfBounds = sh.Pos.X < -90f || sh.Pos.X > monW + 90f || sh.Pos.Y < -90f || sh.Pos.Y > monitorR.Height - 10f || sh.Life >= sh.MaxLife;

                if (hitPlayer)
                {
                    Vector2 hitPt = shardPlayerPos;
                    _cannonImpactPos = hitPt;
                    _cannonImpactFlash = sh.Kind == 0 || sh.Kind == 2 ? 0.85f : 0.45f;
                    spawnBurst(hitPt.X, hitPt.Y, sh.Kind == 2 ? 32 : 24, _brokenGodmodeTriggered ? "glass" : "purple");
                    spawnBurst(hitPt.X, hitPt.Y, 18, _brokenGodmodeTriggered ? "bone" : "blood");
                    queueCmd(sh.Kind == 1 ? "PRIME_SAW_SPARK_SFX" : "PRIME_CANNON_BLAST_SFX");
                    queueCmd(sh.Kind == 2 ? "PRIME_ICON_HIT_PLAYER" : "PRIME_SOFT_HIT_PLAYER");
                    if (playerOnRight) splitCtrl.ApplyRightShardHitImpulse(new Vector2(75f, -120f), 0.34f);
                    else splitCtrl.ApplyLeftShardHitImpulse(new Vector2(-60f, -55f), -0.24f);
                    shakeTime = MathF.Max(shakeTime, 0.16f);
                    shakeAmp = MathF.Max(shakeAmp, 7f);
                    _brokenShots.RemoveAt(i);
                }
                else if (outOfBounds)
                {
                    // Cleanly dodged! Spawn small floor/wall miss sparks, ZERO damage!
                    if (sh.Pos.Y >= monitorR.Height - 14f)
                        spawnBurst(sh.Pos.X, monitorR.Height - 16f, 10, "glass");
                    _brokenShots.RemoveAt(i);
                }
                else
                {
                    _brokenShots[i] = sh;
                }
            }

            // Detect user clicking HERO's Mod Godmode button RIGHT ON THE FALLEN RIGHT SHARD! (forgiving 78px hitbox!)
            int relGodX = gags.HeroCal.Calibrated
                ? (gags.HeroCal.HasRelative ? gags.HeroCal.RelGodmodeX : (gags.HeroCal.GodmodeX - splitCtrl.AnchorClientOrigin.X))
                : (splitCtrl.AnchorClientRect.Width > 100 ? splitCtrl.AnchorClientRect.Width / 2 : 640);
            int relGodY = gags.HeroCal.Calibrated
                ? (gags.HeroCal.HasRelative ? gags.HeroCal.RelGodmodeY : (gags.HeroCal.GodmodeY - splitCtrl.AnchorClientOrigin.Y))
                : (splitCtrl.AnchorClientRect.Height > 100 ? splitCtrl.AnchorClientRect.Height - 36 : 684);
            Vector2 godShardOv = splitCtrl.GetShardPointForClientOffset(relGodX, relGodY, out _);
            float godScrX = ovX + godShardOv.X;
            float godScrY = ovY + godShardOv.Y;

            bool lmb = (Win32.GetAsyncKeyState(0x01) & 0x8000) != 0;
            bool lmbEdge = lmb && !_prevLmbDown;
            _prevLmbDown = lmb;

            if (lmbEdge)
            {
                Win32.GetCursorPos(out POINT cp);
                float dx = cp.X - godScrX;
                float dy = cp.Y - godScrY;
                float dist = MathF.Sqrt(dx * dx + dy * dy);
                if (!_brokenGodmodeTriggered && dist <= 125f)
                {
                    _brokenGodmodeTriggered = true;
                    _brokenGodmodeElapsed = 0;
                    _brokenNextBombAt = t + 0.04;
                    _brokenShieldTimer = 1.40f;
                    queueCmd("PRIME_ENABLE_GODMODE");
                    _clickRipplePos = godShardOv;
                    _clickRippleTimer = 1.0f;
                    _clickRippleColor = new Color(90, 235, 255, 255);
                    spawnBurst(godShardOv.X, godShardOv.Y, 24, "glass");
                    spawnBurst(shardPlayerPos.X, shardPlayerPos.Y, 18, "glass");
                    gags.PrepareBsodWallpaperAsync(monitorR, winR);
                    Console.WriteLine($"[BROKEN GODMODE] 在破碎右窗里点开无敌了！(dist={dist:F0}px) 扛炸 0.55s -> 「？」急刹停顿 -> 蓝屏 + 20 个全屏错乱弹窗！");
                }
                else if (!_brokenGodmodeTriggered && dist <= 320f)
                {
                    Console.WriteLine($"[BROKEN CLICK MISS] 鼠标=({cp.X},{cp.Y}) vs 碎窗无敌按钮=({godScrX:F0},{godScrY:F0}) 距离={dist:F0}px（需 <=125px；若偏差大可恢复完整窗口后按 Num 9 重新校准）");
                }

                if (tmlHwnd != IntPtr.Zero && Win32.IsWindow(tmlHwnd))
                    Win32.ForceForegroundWindow(tmlHwnd);
            }

            if (_brokenGodmodeTriggered)
            {
                _brokenGodmodeElapsed += dt;
                if (_brokenGodmodeElapsed >= 0.55 && !_brokenQuestionFreeze)
                {
                    _brokenQuestionFreeze = true;
                    _brokenShots.Clear();
                    if (!_didBrokenQuestionSfx)
                    {
                        _didBrokenQuestionSfx = true;
                        queueCmd("SOUND_TICK");
                    }
                    Win32.SafeSetWindowText(tmlHwnd, "泰拉瑞亚：……哥们，还开无敌？？");
                }
                if (_brokenGodmodeElapsed >= 1.25)
                {
                    _brokenQuestionFreeze = false;
                    StartErrorCascadeAndWallpaper(tmlHwnd, splitCtrl, gags, monitorR, winR, latestTml, queueCmd, autoChainBeat4: true);
                }
            }
        }
        else if (Phase == PrimePhase.HealSplit)
        {
            PrimeTakeover = true;
            PrimeHeadSpin = false;
            float p = EaseInOutCubic((float)_phaseTime / 0.72f);
            _moltenHeat = Lerp(0.45f, 0f, p);

            if (splitCtrl.IsActive)
                splitCtrl.UpdateHealPose(p);
            if (_taskbarCtrl.IsRipped)
                _taskbarCtrl.UpdateHealPose(p);

            // Both sets of arms physically scoop the fallen/tilted Right Shard & held Left Shard cleanly back together RIGHT ON TOP OF THE 20 POPUPS!
            TargetHeadOv = new Vector2(winCenterX, winTop - 86f);
            TargetArmOv[3] = splitCtrl.GetLeftHandGripWorldPos() + new Vector2(-6f, -10f);
            TargetArmRot[3] = 0.25f + splitCtrl.LeftShard.Rot;
            TargetArmOv[1] = splitCtrl.GetLeftLowerSupportWorldPos() + new Vector2(-12f, 6f);
            TargetArmRot[1] = -0.75f + splitCtrl.LeftShard.Rot;
            TargetArmOv[2] = splitCtrl.GetRightHandGripWorldPos() + new Vector2(8f, -10f);
            TargetArmRot[2] = -0.25f + splitCtrl.RightShard.Rot;
            TargetArmOv[0] = splitCtrl.RightShard.LocalToWorld(new Vector2(winW * 0.90f, winH * 0.56f)) + new Vector2(14f, 6f);
            TargetArmRot[0] = 0.75f + splitCtrl.RightShard.Rot;

            if (_phaseTime >= 0.74)
            {
                bool chainSlam = _autoChainHealToSlam;
                bool chainBeat4 = _autoChainHealToBeat4;
                _autoChainHealToSlam = false;
                _autoChainHealToBeat4 = false;

                splitCtrl.Restore();
                _taskbarCtrl.Restore();
                // Keep all 20 chaotic popups OPEN in the background, and raise restored Terraria window cleanly ON TOP OF THEM!
                gags.DemotePopupsToBackground(tmlHwnd, overlayHwnd);
                if (tmlHwnd != IntPtr.Zero && Win32.IsWindow(tmlHwnd))
                {
                    Win32.SetWindowPos(tmlHwnd, IntPtr.Zero, 0, 0, 0, 0, Win32.SWP_NOMOVE | Win32.SWP_NOSIZE | Win32.SWP_SHOWWINDOW);
                    Win32.ForceForegroundWindow(tmlHwnd);
                    Win32.BringWindowToTop(tmlHwnd);
                }
                if (overlayHwnd != IntPtr.Zero && Win32.IsWindow(overlayHwnd))
                    Win32.SetWindowPos(overlayHwnd, Win32.HWND_TOPMOST, 0, 0, 0, 0, Win32.SWP_NOMOVE | Win32.SWP_NOSIZE | Win32.SWP_NOACTIVATE);

                Win32.GetWindowRect(tmlHwnd, out RECT mergedWinR);
                queueCmd("PRIME_HEAL_SFX");
                spawnBurst(winCenterX, winTop + winH * 0.5f, 32, "glass");

                if (chainSlam)
                {
                    StartWindowSlamRevenge(tmlHwnd, splitCtrl, mergedWinR.Width >= 300 ? mergedWinR : winR, queueCmd, chainToBeat4: true, keepPopupsBehind: true);
                }
                else if (chainBeat4)
                {
                    StartHeroCheatAndEnrageKill(tmlHwnd, splitCtrl, gags, latestTml, queueCmd, chainToBreakout: true, keepPopupsBehind: true);
                }
                else
                {
                    Phase = PrimePhase.VanillaBreakout;
                    _phaseTime = 0;
                    PrimeTakeover = false;
                    Win32.SafeSetWindowText(tmlHwnd, "泰拉瑞亚：窗口和任务栏都给你拍回去了 :)");
                    Console.WriteLine("[PRIME HEAL] 窗口已在弹窗最上层无缝拍合，真实 Win11 任务栏已还原！");
                }
            }
        }
        else if (Phase == PrimePhase.WindowSlamRevenge)
        {
            // EP01 REVENGE CALLBACK:
            // - When window is STILL SPLIT (default full flow!): DO NOT MERGE YET! PrimeVice (Right Steel Claw) grabs the
            //   Broken Right Shard by its top-right corner and PHYSICALLY WHIPS/SLINGS it (true Newtonian pendulum rotation +/-78 deg!)
            //   4 times across the 20-popup BSOD desktop (each slam visibly deals real red HP damage!), THEN merges both halves on top!
            PrimeTakeover = true;
            float t = (float)_phaseTime;

            // 0.05s: HUGE mobile-first centered Win11 popup (48px bold!) so phone viewers IMMEDIATELY read the EP01 callback!
            float uiSc = Clamp(monitorR.Width / 2560f, 0.76f, 1.0f);
            if (!_didSpawnRevengePopup && t >= 0.05f)
            {
                _didSpawnRevengePopup = true;
                gags.SpawnRealErrorPopup(
                    "机械骷髅王",
                    "上次你摔我哥，\n这次轮到我摔你了！！",
                    0,
                    0,
                    centerOnMonitor: true,
                    monRect: monitorR,
                    width: 790,
                    height: 310,
                    fontSizePx: 48f,
                    iconSizePx: 72);
            }

            // 1.25s: Demote revenge popup cleanly behind the whipping shards / swinging window (joins the 20 popups!)
            if (!_didDemoteRevengePopup && t >= 1.25f)
            {
                _didDemoteRevengePopup = true;
                gags.DemotePopupsToBackground(tmlHwnd, overlayHwnd);
            }

            float st = t - 1.25f;

            if (splitCtrl.IsActive)
            {
                // Keep Left Shard held slightly tucked to far-left (responsive on 1080p!) so the whipped Right Shard has the whole arena!
                float leftPullX = MathF.Min(195f * uiSc, MathF.Max(56f, winLeft - 20f));
                Vector2 leftGripTarget = new(
                    winLeft + winW * 0.24f - leftPullX + MathF.Sin(t * 2.5f) * 8f,
                    winTop + 15f - 24f + MathF.Cos(t * 2.9f) * 8f);
                splitCtrl.HoldLeftShardInHand(leftGripTarget, dt);

                if (_taskbarCtrl.IsRipped)
                    _taskbarCtrl.StepFreePhysics(dt, monW, monitorR.Height);

                Vector2 whipClawTarget;
                Vector2? whipImpulse = null;
                float whipOmega = 0f;

                float floorWhipY = Clamp(monitorR.Height - MathF.Max(255f, winH * 0.56f), monitorR.Height * 0.44f, monitorR.Height - 250f);
                float rStartX = Clamp(splitCtrl.GetRightCornerGripWorldPos().X, monW * 0.50f, monW - 110f);
                float rStartY = Clamp(splitCtrl.GetRightCornerGripWorldPos().Y, 130f, floorWhipY);
                Vector2 hoistRight = new(monW * 0.78f, MathF.Max(110f, monitorR.Height * 0.20f));
                Vector2 smashLeft = new(Clamp(monW * 0.42f, winLeft + 210f, monW * 0.48f), monitorR.Height * 0.44f);
                Vector2 hoistMidTop = new(monW * 0.56f, MathF.Max(96f, monitorR.Height * 0.13f));
                Vector2 smashRight = new(monW - 125f, monitorR.Height * 0.42f);
                Vector2 hoistHighApex = new(monW * 0.62f, MathF.Max(92f, monitorR.Height * 0.10f));
                Vector2 smashFloor = new(monW * 0.58f, floorWhipY);
                Vector2 hoistBackLeft = new(monW * 0.46f, MathF.Max(125f, monitorR.Height * 0.18f));
                Vector2 smashFloorRight = new(monW * 0.74f, floorWhipY + 14f);

                if (st < 0f)
                {
                    // 0.00..1.25s: Right Steel Claw swoops onto Broken Right Shard's corner & lifts it slightly off the floor while popup reads!
                    PrimeHeadSpin = false;
                    float lp = EaseOutCubic(Clamp(t / 0.65f, 0f, 1f));
                    whipClawTarget = Vector2.Lerp(new Vector2(rStartX, rStartY), new Vector2(monW * 0.72f, monitorR.Height * 0.36f), lp);
                }
                else if (st < 0.44f)
                {
                    // Windup #1: Hoist broken Right Shard high up-right (pendulum trails dramatically!)
                    PrimeHeadSpin = true;
                    float k = EaseOutCubic(st / 0.44f);
                    whipClawTarget = Vector2.Lerp(new Vector2(monW * 0.72f, monitorR.Height * 0.36f), hoistRight, k);
                    whipOmega = +3.2f * dt;
                }
                else if (st < 0.86f)
                {
                    // WHIP SLAM #1 -> VIOLENT PENDULUM WHIP LEFT (CLASHES INTO LEFT SHARD!)
                    PrimeHeadSpin = true;
                    float k = EaseInCubic((st - 0.44f) / 0.42f);
                    whipClawTarget = Vector2.Lerp(hoistRight, smashLeft, k);
                    whipOmega = -9.5f * dt;
                    if (_slamHitStage < 1 && st >= 0.82f)
                    {
                        _slamHitStage = 1;
                        whipImpulse = new Vector2(+240f, -120f);
                        whipOmega = -5.8f;
                        splitCtrl.ApplyLeftShardHitImpulse(new Vector2(-210f, -90f), -1.2f);
                        queueImpulseCmd("PRIME_WINDOW_SLAM_HIT", +18f, -11f);
                        Vector2 hitPt = splitCtrl.RightShard.Pos;
                        spawnBurst(hitPt.X - 60f, hitPt.Y, 48, "glass");
                        spawnBurst(hitPt.X - 60f, hitPt.Y, 22, "purple");
                        shakeTime = 0.28f;
                        shakeAmp = 15f;
                        Console.WriteLine("[WHIP SLAM 1/4] 砰！！右手拎起破碎右半窗纯物理甩砸左半碎窗（真实掉血！）");
                    }
                }
                else if (st < 1.48f)
                {
                    // Huge sweeping arc UP & ACROSS to build massive whip momentum for SLAM #2!
                    PrimeHeadSpin = true;
                    float k = EaseInOutCubic((st - 0.86f) / 0.62f);
                    whipClawTarget = Vector2.Lerp(smashLeft, hoistMidTop, k);
                    whipOmega = +6.5f * dt;
                }
                else if (st < 1.94f)
                {
                    // WHIP SLAM #2 -> SMASH RIGHT MONITOR WALL!
                    PrimeHeadSpin = true;
                    float k = EaseInCubic((st - 1.48f) / 0.46f);
                    whipClawTarget = Vector2.Lerp(hoistMidTop, smashRight, k);
                    whipOmega = +10.5f * dt;
                    if (_slamHitStage < 2 && st >= 1.90f)
                    {
                        _slamHitStage = 2;
                        whipImpulse = new Vector2(-260f, -140f);
                        whipOmega = +6.2f;
                        queueImpulseCmd("PRIME_WINDOW_SLAM_HIT", -18f, -12f);
                        spawnBurst(monW - 24f, splitCtrl.RightShard.Pos.Y, 52, "glass");
                        spawnBurst(monW - 24f, splitCtrl.RightShard.Pos.Y, 24, "bone");
                        shakeTime = 0.30f;
                        shakeAmp = 16f;
                        Console.WriteLine("[WHIP SLAM 2/4] 哐当！！离心甩飞破碎右窗狠狠拍在屏幕右边缘（真实掉血！）");
                    }
                }
                else if (st < 2.74f)
                {
                    // Huge overhead arc to TOP CEILING (shard dangles & flips wildly overhead!)
                    PrimeHeadSpin = true;
                    float k = EaseOutCubic((st - 1.94f) / 0.80f);
                    whipClawTarget = Vector2.Lerp(smashRight, hoistHighApex, k);
                    whipOmega = -5.5f * dt;
                }
                else if (st < 3.18f)
                {
                    // WHIP SLAM #3 -> BRUTAL OVERHEAD SLAM STRAIGHT DOWN TO BOTTOM FLOOR!
                    PrimeHeadSpin = true;
                    float k = EaseInCubic((st - 2.74f) / 0.44f);
                    whipClawTarget = Vector2.Lerp(hoistHighApex, smashFloor, k);
                    whipOmega = -11.0f * dt;
                    if (_slamHitStage < 3 && st >= 3.14f)
                    {
                        _slamHitStage = 3;
                        whipImpulse = new Vector2(+90f, -320f);
                        whipOmega = -6.5f;
                        queueImpulseCmd("PRIME_WINDOW_SLAM_HIT", +8f, -16f);
                        spawnBurst(splitCtrl.RightShard.Pos.X, monitorR.Height - 28f, 60, "glass");
                        spawnBurst(splitCtrl.RightShard.Pos.X, monitorR.Height - 28f, 28, "bone");
                        shakeTime = 0.34f;
                        shakeAmp = 18f;
                        Console.WriteLine("[WHIP SLAM 3/4] 轰隆！！高举过顶狠狠甩砸屏幕底部（真实掉血！）");
                    }
                }
                else if (st < 3.92f)
                {
                    // Backhand hoist up-left for SLAM #4!
                    PrimeHeadSpin = true;
                    float k = EaseInOutCubic((st - 3.18f) / 0.74f);
                    whipClawTarget = Vector2.Lerp(smashFloor, hoistBackLeft, k);
                    whipOmega = +6.0f * dt;
                }
                else if (st < 4.38f)
                {
                    // WHIP SLAM #4 -> FINAL BACKHAND CRACK ONTO BOTTOM-RIGHT!
                    PrimeHeadSpin = true;
                    float k = EaseInCubic((st - 3.92f) / 0.46f);
                    whipClawTarget = Vector2.Lerp(hoistBackLeft, smashFloorRight, k);
                    whipOmega = +10.5f * dt;
                    if (_slamHitStage < 4 && st >= 4.34f)
                    {
                        _slamHitStage = 4;
                        whipImpulse = new Vector2(-180f, -260f);
                        whipOmega = +5.8f;
                        queueImpulseCmd("PRIME_WINDOW_SLAM_HIT", -15f, -15f);
                        spawnBurst(splitCtrl.RightShard.Pos.X, monitorR.Height - 28f, 64, "glass");
                        spawnBurst(splitCtrl.RightShard.Pos.X, monitorR.Height - 28f, 30, "purple");
                        shakeTime = 0.34f;
                        shakeAmp = 18f;
                        Console.WriteLine("[WHIP SLAM 4/4] 轰隆！！最后一记反手重甩！接下来直接把两半破碎窗口在 20 弹窗最上层拍合 -> 戳关无敌调白天秒杀！");
                    }
                }
                else
                {
                    // 4.38..5.05s: Brief dizzy sway holding both broken halves apart -> THEN MERGE!
                    PrimeHeadSpin = false;
                    float k = EaseOutCubic(Clamp((st - 4.38f) / 0.60f, 0f, 1f));
                    whipClawTarget = Vector2.Lerp(smashFloorRight, new Vector2(monW * 0.74f, monitorR.Height * 0.34f), k);
                }

                splitCtrl.HoldRightShardWhip(whipClawTarget, dt, whipImpulse, whipOmega, monW, monitorR.Height);
                _moltenHeat = 0.42f + 0.14f * MathF.Sin(t * 9f);

                // Arms & Head dynamically follow EVERY whip swing with full boss body weight!
                Vector2 liveRightCorner = splitCtrl.GetRightCornerGripWorldPos();
                TargetHeadOv = new Vector2(
                    Clamp(Lerp(winCenterX, liveRightCorner.X, 0.62f) + MathF.Sin(t * 4.2f) * 28f, 140f, monW - 140f),
                    Clamp(liveRightCorner.Y - 148f, 74f, monitorR.Height * 0.54f));
                TargetArmOv[2] = liveRightCorner;
                TargetArmRot[2] = splitCtrl.RightShard.Rot * 0.78f;
                TargetArmOv[3] = splitCtrl.GetLeftHandGripWorldPos() + new Vector2(0f, -2f);
                TargetArmRot[3] = 0.08f + splitCtrl.LeftShard.Rot;
                TargetArmOv[1] = splitCtrl.GetLeftLowerSupportWorldPos() + new Vector2(-10f, 4f);
                TargetArmRot[1] = -0.85f + splitCtrl.LeftShard.Rot;
                TargetArmOv[0] = TargetHeadOv + new Vector2(155f, -18f + MathF.Sin(t * 7f) * 14f);
                TargetArmRot[0] = -0.55f;

                if (st >= 5.05f)
                {
                    // NOW MERGE BOTH HALVES CLEANLY ON TOP OF ALL 21 POPUPS -> DIRECTLY INTO BEAT 4 (HERO OFF + DAYTIME KILL)!
                    StartHealSplit(tmlHwnd, splitCtrl, queueCmd, chainToBeat4After: _chainSlamToBeat4, chainToWindowSlamAfter: false);
                }
            }
            else
            {
                // Standalone fallback (when Num 7 is triggered directly on an already-unsplit window)
                if (!_slamBaseCaptured)
                {
                    _slamBaseWinRect = winR;
                    _slamBaseCaptured = true;
                }
                int bw = _slamBaseWinRect.Width;
                int bh = _slamBaseWinRect.Height;
                int midX = _slamBaseWinRect.Left;
                int midY = _slamBaseWinRect.Top;
                int leftWallX = monitorR.Left + 18;
                int rightWallX = Math.Max(leftWallX, monitorR.Right - bw - 18);
                int topWallY = monitorR.Top + 34;
                int bottomWallY = Math.Max(topWallY, monitorR.Bottom - bh - 56);
                int curWinX = midX, curWinY = midY;

                if (st < 0f) { PrimeHeadSpin = false; }
                else if (st < 0.58f)
                {
                    float k = EaseInCubic(st / 0.58f);
                    curWinX = (int)MathF.Round(Lerp(midX, leftWallX, k));
                    PrimeHeadSpin = true;
                    if (_slamHitStage < 1 && st >= 0.55f)
                    {
                        _slamHitStage = 1;
                        queueImpulseCmd("PRIME_WINDOW_SLAM_HIT", +18f, -11f);
                        shakeTime = 0.28f; shakeAmp = 15f;
                    }
                }
                else if (st < 1.50f)
                {
                    float k = EaseInCubic((st - 0.58f) / 0.92f);
                    curWinX = (int)MathF.Round(Lerp(leftWallX, rightWallX, k));
                    PrimeHeadSpin = true;
                    if (_slamHitStage < 2 && st >= 1.46f)
                    {
                        _slamHitStage = 2;
                        queueImpulseCmd("PRIME_WINDOW_SLAM_HIT", -18f, -11f);
                        shakeTime = 0.28f; shakeAmp = 15f;
                    }
                }
                else if (st < 2.45f)
                {
                    float k = EaseInCubic((st - 1.50f) / 0.95f);
                    curWinX = (int)MathF.Round(Lerp(rightWallX, midX, k));
                    curWinY = (int)MathF.Round(Lerp(topWallY, bottomWallY, k));
                    PrimeHeadSpin = true;
                    if (_slamHitStage < 3 && st >= 2.42f)
                    {
                        _slamHitStage = 3;
                        queueImpulseCmd("PRIME_WINDOW_SLAM_HIT", 0f, -16f);
                        shakeTime = 0.34f; shakeAmp = 18f;
                    }
                }
                else
                {
                    float k = EaseOutCubic(Clamp((st - 2.45f) / 0.55f, 0f, 1f));
                    curWinX = midX;
                    curWinY = (int)MathF.Round(Lerp(bottomWallY, midY, k));
                    PrimeHeadSpin = false;
                }

                if (tmlHwnd != IntPtr.Zero && Win32.IsWindow(tmlHwnd))
                    Win32.SetWindowPos(tmlHwnd, IntPtr.Zero, curWinX, curWinY, bw, bh, Win32.SWP_NOZORDER | Win32.SWP_NOACTIVATE);

                float sL = curWinX - ovX, sT = curWinY - ovY, sR = sL + bw, sCx = sL + bw * 0.5f;
                TargetHeadOv = new Vector2(sCx, MathF.Max(68f, sT - 78f));
                TargetArmOv[1] = new Vector2(sL - 8f, sT + bh * 0.44f); TargetArmRot[1] = -1.40f;
                TargetArmOv[2] = new Vector2(sR + 8f, sT + bh * 0.44f); TargetArmRot[2] = 1.40f;
                TargetArmOv[3] = new Vector2(sL + bw * 0.16f, sT - 6f); TargetArmRot[3] = 0.12f;
                TargetArmOv[0] = new Vector2(sR - bw * 0.16f, sT - 6f); TargetArmRot[0] = -0.12f;

                if (st >= 3.20f)
                {
                    if (_chainSlamToBeat4)
                        StartHeroCheatAndEnrageKill(tmlHwnd, splitCtrl, gags, latestTml, queueCmd, chainToBreakout: true, keepPopupsBehind: _keepPopupsBehindInBeat4);
                    else { Phase = PrimePhase.VanillaBreakout; _phaseTime = 0; PrimeTakeover = false; }
                }
            }
        }
        else if (Phase == PrimePhase.ErrorCascadeAndWallpaper)
        {
            PrimeTakeover = true;
            float t = (float)_phaseTime;
            PrimeHeadSpin = t >= 0.08f && t <= 0.55f;

            // Keep ONLY Left Shard held in Arm 3 while Right Shard rests fallen on bottom-right & broken taskbar rests on bottom-left!
            if (splitCtrl.IsActive)
            {
                float leftPullX = MathF.Min(138f, MathF.Max(78f, winLeft - 24f));
                Vector2 leftGripTarget = new(
                    winLeft + winW * 0.24f - leftPullX + MathF.Sin(t * 2.2f) * 8f,
                    winTop + 15f - 18f + MathF.Cos(t * 2.6f) * 6f);
                splitCtrl.HoldLeftShardInHand(leftGripTarget, dt);

                RECT workR = Win32.GetWorkAreaForWindow(tmlHwnd);
                float tbY = (workR.Height > 200) ? MathF.Min(monitorR.Height - 10f, workR.Bottom - ovY) : (monitorR.Height - 50f);
                float rFloorY = _taskbarCtrl.IsRipped ? (monitorR.Height - 6f) : tbY;
                splitCtrl.StepFreeRightShardPhysics(dt, monW, rFloorY, now, spawnBurst, queueCmd, ref shakeTime, ref shakeAmp);
                _moltenHeat = 0.26f;
            }
            if (_taskbarCtrl.IsRipped)
                _taskbarCtrl.StepFreePhysics(dt, monW, monitorR.Height);

            // Wide, manic desktop patrol sweep while the 20 chaotic popups explode everywhere!
            TargetHeadOv = new Vector2(
                Clamp(winCenterX + MathF.Sin(t * 2.9f) * 175f, 140f, monW - 140f),
                Clamp(winTop - 45f + MathF.Cos(t * 4.1f) * 58f, 74f, monitorR.Height * 0.44f));
            TargetArmOv[0] = TargetHeadOv + new Vector2(165f, 22f + MathF.Sin(t * 7f) * 24f);
            TargetArmRot[0] = -0.65f;
            TargetArmOv[3] = splitCtrl.IsActive
                ? splitCtrl.GetLeftHandGripWorldPos() + new Vector2(0f, -2f)
                : new Vector2(winLeft - 50f, winTop + 46f + MathF.Sin(t * 9f) * 14f);
            TargetArmRot[3] = splitCtrl.IsActive ? (0.08f + splitCtrl.LeftShard.Rot) : 0.95f;
            TargetArmOv[1] = splitCtrl.IsActive
                ? splitCtrl.GetLeftLowerSupportWorldPos() + new Vector2(-10f, 4f)
                : new Vector2(winLeft - 52f, winTop + 148f + MathF.Cos(t * 7f) * 12f);
            TargetArmRot[1] = splitCtrl.IsActive ? (-0.85f + splitCtrl.LeftShard.Rot) : 0.45f;
            TargetArmOv[2] = new Vector2(winRight + 54f, winTop + 178f + MathF.Sin(t * 6.5f) * 14f);
            TargetArmRot[2] = -0.45f;

            // Step 3A (t = 0.08s): Instant laser sweep flips real Win11 BSOD wallpaper (NO slow boring cmd.exe!)
            if (!_didHijackWallpaper && t >= 0.08f)
            {
                _didHijackWallpaper = true;
                _laserFlash = 1.0f;
                queueCmd("PRIME_LASER_HIJACK_SFX");
                gags.ApplyPreparedWallpaperAsync(monitorR, winR);
                spawnBurst(winLeft - 45f, winTop + 60f, 36, "blood");
                spawnBurst(winRight + 45f, winTop + 60f, 36, "blood");
                shakeTime = 0.24f;
                shakeAmp = 10f;
                Win32.SafeSetWindowText(tmlHwnd, "泰拉瑞亚：还开无敌？？吃我 20 连弹窗！！");
            }

            // Build ONE CHAOTIC, ORGANIC, NON-REGULAR 20-POPUP FULL-SCREEN FLOOD PLAN!
            if (_chaoticFloodPlan.Count == 0)
            {
                RECT workR = Win32.GetWorkAreaForWindow(tmlHwnd);
                if (workR.Width < 400 || workR.Height < 300)
                {
                    workR = new RECT
                    {
                        Left = monitorR.Left,
                        Top = monitorR.Top,
                        Right = monitorR.Right,
                        Bottom = monitorR.Bottom - 52
                    };
                }

                (string title, string body)[] floodTexts =
                {
                    ("Windows 安全警报", "还开无敌？？"),
                    ("tModLoader.exe",   "菜就多练！"),
                    ("桌面窗口管理器",   "窗口碎了还开挂？"),
                    ("系统警告",         "检测到玩家打不过！"),
                    ("机械骷髅王",       "开无敌好玩吗？"),
                    ("系统提示",         "有本事关了单挑！"),
                    ("Windows 错误",     "别点了，点不完的"),
                    ("鼠标保护程序",     "手点酸了没？"),
                    ("壁纸引擎",         "壁纸没收了 :)"),
                    ("机械骷髅王",       "哈哈哈急了急了"),
                    ("鼠标左键过热",     "左键快点冒烟了！"),
                    ("系统安全中心",     "这就开无敌了？"),
                    ("权限管理",         "无敌权限已移交"),
                    ("手腕健康提醒",     "食指抽筋了没？"),
                    ("Windows 警告",     "别挣扎了 :)"),
                    ("SYSTEM",           "电脑归我管了！"),
                    ("系统提示",         "还在点呢？？"),
                    ("Terraria",         "太菜了，真的"),
                    ("机械骷髅王",       "开无敌有用吗？"),
                    ("最终警告",         "行，轮到我动手了 :)")
                };

                // Halton (base 2, base 3) quasi-random full-screen scatter + organic random jitter & varied sizes!
                // Guarantees wild chaotic full-screen coverage (NO neat grid, NO boring diagonal stairs!).
                static float Halton(int index, int b)
                {
                    float f = 1f, r = 0f;
                    int i = index;
                    while (i > 0)
                    {
                        f /= b;
                        r += f * (i % b);
                        i /= b;
                    }
                    return r;
                }

                for (int i = 0; i < floodTexts.Length; i++)
                {
                    int w = 470 + _rng.Next(0, 85);
                    int h = 210 + _rng.Next(0, 30);
                    int availX = Math.Max(40, workR.Width - w - 20);
                    int availY = Math.Max(40, workR.Height - h - 20);

                    // Last popup (#20 "行，轮到我动手了 :)") lands prominently near screen center!
                    int px, py;
                    if (i == floodTexts.Length - 1)
                    {
                        w = 640;
                        h = 250;
                        px = workR.Left + (workR.Width - w) / 2 + _rng.Next(-28, 29);
                        py = workR.Top + (workR.Height - h) / 2 + _rng.Next(-20, 21);
                    }
                    else
                    {
                        float hx = Halton(i + 2, 2);
                        float hy = Halton(i + 2, 3);
                        int jx = _rng.Next(-65, 66);
                        int jy = _rng.Next(-48, 49);
                        px = Math.Clamp(workR.Left + 10 + (int)MathF.Round(hx * availX) + jx, workR.Left + 10, workR.Right - w - 10);
                        py = Math.Clamp(workR.Top + 10 + (int)MathF.Round(hy * availY) + jy, workR.Top + 10, workR.Bottom - h - 10);
                    }
                    _chaoticFloodPlan.Add((px, py, w, h, floodTexts[i].title, floodTexts[i].body));
                }
            }

            // Step 3B (t = 0.45s .. 1.65s): RAPID MACHINE-GUN EXPLOSION OF ALL 20 CHAOTIC FULL-SCREEN POPUPS (HUGE mobile-first 38px/44px bold text!)
            while (_popupsSpawned < _chaoticFloodPlan.Count && t >= 0.45f + _popupsSpawned * 0.060f)
            {
                int idx = _popupsSpawned;
                _popupsSpawned++;
                var p = _chaoticFloodPlan[idx];
                bool isLast = idx == _chaoticFloodPlan.Count - 1;
                gags.SpawnRealErrorPopup(
                    p.Title,
                    p.Body,
                    p.X,
                    p.Y,
                    centerOnMonitor: false,
                    monRect: monitorR,
                    width: p.W,
                    height: p.H,
                    fontSizePx: isLast ? 44f : 38f,
                    iconSizePx: isLast ? 64 : 54);
                if (isLast)
                    Console.WriteLine("[PRIME 20-FLOOD!] 20 个全屏错乱疯狂弹窗已全部炸出！你随便点掉 3 个（或等 2.8s）自动极速级联清屏 -> 合并窗口 -> 点关无敌调白天狂暴！");
            }

            // Step 3C: DO NOT CLOSE the 20 popups, and DO NOT MERGE YET!
            // Demote the 20 popups to background -> WHIP the broken Right Shard in true 2D pendulum physics FIRST (deals real HP damage!) -> THEN MERGE ON TOP!
            if (_popupsSpawned >= _chaoticFloodPlan.Count && !_bossImpatientStarted)
            {
                double sinceAllOut = t - (0.45 + (_chaoticFloodPlan.Count - 1) * 0.060);
                if ((sinceAllOut >= 0.55 && gags.UserClosedPopupCount >= 3)
                    || sinceAllOut >= 2.25
                    || (sinceAllOut >= 0.40 && gags.ActiveErrorPopupCount <= 0))
                {
                    _bossImpatientStarted = true;
                    _bossImpatientElapsed = 0;
                    gags.DemotePopupsToBackground(tmlHwnd, overlayHwnd);
                    queueCmd("PRIME_HEAL_SFX");
                    Console.WriteLine("[PRIME KEEP POPUPS -> WHIP FIRST, MERGE AFTER!] 20 弹窗留在底层不消失 -> 先不合窗，右手拎起破碎右窗纯物理狂甩 4 次（真掉血！）-> 再合并窗口！");
                }
            }
            else if (_bossImpatientStarted)
            {
                _bossImpatientElapsed += dt;
                if (_bossImpatientElapsed >= 0.14)
                {
                    if (_autoChainBeat3To4)
                    {
                        StartWindowSlamRevenge(tmlHwnd, splitCtrl, winR, queueCmd, chainToBeat4: true, keepPopupsBehind: true);
                    }
                    else if (splitCtrl.IsActive)
                    {
                        StartHealSplit(tmlHwnd, splitCtrl, queueCmd, chainToBeat4After: false, chainToWindowSlamAfter: false);
                    }
                    else
                    {
                        Phase = PrimePhase.VanillaBreakout;
                        _phaseTime = 0;
                        PrimeTakeover = false;
                    }
                }
            }
        }
        else if (Phase == PrimePhase.HeroCheatAndEnrageKill)
        {
            PrimeTakeover = true;
            float t = (float)_phaseTime;

            // Resolve client-relative HERO's Mod button coordinates!
            POINT godPt = gags.GetGodmodeScreen(cliOrigin, winR);
            POINT timePt = gags.GetTimeBtnScreen(cliOrigin, winR);
            POINT dayPt = gags.GetDayBtnScreen(cliOrigin, winR);

            Vector2 godOv = new(godPt.X - ovX, godPt.Y - ovY);
            Vector2 timeOv = new(timePt.X - ovX, timePt.Y - ovY);
            Vector2 dayOv = new(dayPt.X - ovX, dayPt.Y - ovY);

            // Non-clicking Cannon, Saw & Laser hover cleanly around top corners (focus stays 100% on PrimeVice clicking HERO!)
            TargetArmOv[0] = new Vector2(winRight + 44f, winTop + 58f + MathF.Sin(t * 5f) * 10f);
            TargetArmRot[0] = 0.55f;
            TargetArmOv[1] = new Vector2(winLeft - 42f, winTop + 92f + MathF.Cos(t * 5.5f) * 12f);
            TargetArmRot[1] = -0.35f;
            TargetArmOv[3] = new Vector2(winLeft - 24f, winTop + 10f + MathF.Sin(t * 6f) * 8f);
            TargetArmRot[3] = -0.55f;

            if (t < 0.96f)
            {
                // Step 1: Prime glides down toward HERO Godmode button & clicks it OFF!
                float p = EaseOutCubic(t / 0.58f);
                TargetHeadOv = Vector2.Lerp(new Vector2(winCenterX + 40f, winTop - 40f), new Vector2(godOv.X + 45f, Clamp(godOv.Y - 210f, 95f, monitorR.Height - 220f)), p);
                PrimeHeadSpin = false;
                TargetArmOv[2] = Vector2.Lerp(new Vector2(winRight + 30f, winTop + 40f), godOv + new Vector2(0f, -14f), p);
                TargetArmRot[2] = 0f;

                if (!_didClickGodmode && t >= 0.62f)
                {
                    _didClickGodmode = true;
                    if (gags.HeroCal.Calibrated)
                        PrimeDesktopGags.PerformHiddenClickUnderClaw(tmlHwnd, godPt.X, godPt.Y);
                    _clickRipplePos = godOv;
                    _clickRippleTimer = 1.0f;
                    _clickRippleColor = new Color(255, 75, 95, 255);
                    spawnBurst(godOv.X, godOv.Y, 20, "blood");
                    Console.WriteLine("[HERO 1/3] 机械钳啪一下按灭了你的 HERO【无敌模式】！");
                }
                if (!_didBackupDisableGodmode && t >= 0.90f && !PrimeDesktopGags.HiddenClickActive)
                {
                    _didBackupDisableGodmode = true;
                    queueCmd("PRIME_DISABLE_GODMODE");
                }
            }
            else if (t < 1.88f)
            {
                // Step 2: Prime glides across to HERO Time Menu button & clicks it OPEN!
                float p = EaseInOutCubic((t - 0.96f) / 0.50f);
                Vector2 hFrom = new(godOv.X + 45f, Clamp(godOv.Y - 210f, 95f, monitorR.Height - 220f));
                Vector2 hTo = new(timeOv.X - 30f, Clamp(timeOv.Y - 200f, 95f, monitorR.Height - 220f));
                TargetHeadOv = Vector2.Lerp(hFrom, hTo, p);
                PrimeHeadSpin = false;
                TargetArmOv[2] = Vector2.Lerp(godOv + new Vector2(0f, -14f), timeOv + new Vector2(0f, -14f), p);
                TargetArmRot[2] = 0f;

                if (!_didClickTimeMenu && t >= 1.50f)
                {
                    _didClickTimeMenu = true;
                    if (gags.HeroCal.Calibrated)
                        PrimeDesktopGags.PerformHiddenClickUnderClaw(tmlHwnd, timePt.X, timePt.Y);
                    queueCmd("SOUND_TICK");
                    _clickRipplePos = timeOv;
                    _clickRippleTimer = 1.0f;
                    _clickRippleColor = new Color(255, 220, 85, 255);
                    spawnBurst(timeOv.X, timeOv.Y, 14, "glass");
                    Win32.SafeSetWindowText(tmlHwnd, "泰拉瑞亚：顺手帮你调个白天 :)");
                    Console.WriteLine("[HERO 2/3] 机械钳点开了你的 HERO【时间】菜单！");
                }
            }
            else if (t < 2.82f)
            {
                // Step 3: Prime glides over to HERO Daytime button & slams it -> BRIGHT NOON DAYTIME ENRAGE!
                float p = EaseInOutCubic((t - 1.88f) / 0.50f);
                Vector2 hFrom = new(timeOv.X - 30f, Clamp(timeOv.Y - 200f, 95f, monitorR.Height - 220f));
                Vector2 hTo = new(dayOv.X + 35f, Clamp(dayOv.Y - 205f, 95f, monitorR.Height - 220f));
                TargetHeadOv = Vector2.Lerp(hFrom, hTo, p);
                PrimeHeadSpin = t >= 2.40f;
                TargetArmOv[2] = Vector2.Lerp(timeOv + new Vector2(0f, -14f), dayOv + new Vector2(0f, -14f), p);
                TargetArmRot[2] = 0f;

                if (!_didClickDaytime && t >= 2.40f)
                {
                    _didClickDaytime = true;
                    if (gags.HeroCal.Calibrated)
                        PrimeDesktopGags.PerformHiddenClickUnderClaw(tmlHwnd, dayPt.X, dayPt.Y);
                    else
                    {
                        _didSendDaytimeEnrage = true;
                        queueCmd("PRIME_DAYTIME_ENRAGE");
                    }
                    _clickRipplePos = dayOv;
                    _clickRippleTimer = 1.0f;
                    _clickRippleColor = new Color(255, 240, 120, 255);
                    spawnBurst(dayOv.X, dayOv.Y, 26, "purple");
                    Win32.SafeSetWindowText(tmlHwnd, "泰拉瑞亚：天亮了，吃我一拳 :)");
                    Console.WriteLine("[HERO 3/3] 机械钳戳下【白天】！天空大亮 -> 机械骷髅王狂暴冲锋！");
                }
                if (!_didSendDaytimeEnrage && t >= 2.66f && !PrimeDesktopGags.HiddenClickActive)
                {
                    _didSendDaytimeEnrage = true;
                    queueCmd("PRIME_DAYTIME_ENRAGE");
                    shakeTime = 0.24f;
                    shakeAmp = 10f;
                }
            }
            else if (t < 4.42f)
            {
                // Step 3.5 (2.82s..4.42s): Rocket smoothly from above Daytime button up-left outside window for bright-noon spin-up!
                Vector2 startH = new(dayOv.X + 35f, Clamp(dayOv.Y - 205f, 95f, monitorR.Height - 220f));
                Vector2 launchPos = new(MathF.Max(68f, winLeft - 62f), MathF.Max(68f, winTop - 68f));
                float moveP = EaseInOutCubic(Clamp((t - 2.82f) / 0.45f, 0f, 1f));
                float chargeP = Clamp((t - 3.27f) / 1.15f, 0f, 1f);
                _enrageChargeProgress = chargeP;
                PrimeTakeover = true;
                PrimeHeadSpin = chargeP >= 0.12f;

                float spinSpeed = chargeP > 0f ? (2.2f + 40.0f * chargeP * chargeP) : 0.8f;
                _enrageSpinRot += spinSpeed * dt;

                float vib = chargeP > 0f ? (1.0f + 6.0f * chargeP * chargeP) : 0f;
                Vector2 baseHead = Vector2.Lerp(startH, launchPos, moveP);
                TargetHeadOv = baseHead + new Vector2(MathF.Sin(t * 95f) * vib, MathF.Cos(t * 88f) * vib * 0.7f);

                TargetArmOv[0] = baseHead + new Vector2(+128f, -68f + MathF.Sin(t * 40f) * vib);
                TargetArmRot[0] = -0.65f;
                TargetArmOv[3] = baseHead + new Vector2(-112f, -56f + MathF.Cos(t * 40f) * vib);
                TargetArmRot[3] = 0.65f;
                TargetArmOv[1] = baseHead + new Vector2(-118f, +125f + MathF.Cos(t * 45f) * vib);
                TargetArmRot[1] = 0.35f;
                TargetArmOv[2] = baseHead + new Vector2(+126f, +125f + MathF.Sin(t * 45f) * vib);
                TargetArmRot[2] = -0.35f;

                if (chargeP > 0.25f && _rng.NextDouble() < 0.35 + chargeP * 0.45)
                    spawnBurst(baseHead.X, baseHead.Y, 2, "bone");
                if (chargeP > 0.55f)
                {
                    shakeTime = MathF.Max(shakeTime, 0.08f);
                    shakeAmp = MathF.Max(shakeAmp, 2f + chargeP * 5f);
                }

                if (t >= 2.86f && t - dt < 2.86f)
                    Win32.SafeSetWindowText(tmlHwnd, "泰拉瑞亚：天亮了... 机械骷髅王狂暴了！！");
            }
            else
            {
                // Step 4 (4.42s+): RELEASE TAKEOVER -> 100% 1:1 VANILLA TERRARIA DAYTIME ENRAGE (aiStyle 32..36, ai[1]==2)!
                _enrageChargeProgress = 0f;
                PrimeTakeover = false;
                PrimeHeadSpin = false;

                Vector2 playerOv = hasFreshTml && latestTml!.InWorld
                    ? viewportToOverlay(latestTml.PlayerVx, latestTml.PlayerVy)
                    : new Vector2(winCenterX + winW * 0.12f, winTop + winH * 0.68f);

                Vector2 curHead = hasFreshTml && latestTml!.Prime.Active
                    ? viewportToOverlay(latestTml.Prime.Vx, latestTml.Prime.Vy)
                    : playerOv;

                if (!_didEnrageKill)
                {
                    _enrageTrail.Enqueue((curHead, hasFreshTml ? latestTml!.Prime.Rot : _enrageSpinRot));
                    while (_enrageTrail.Count > 5) _enrageTrail.Dequeue();

                    float distToPlayer = Vector2.Distance(curHead, playerOv);

                    // If vanilla Daytime Enrage hasn't caught player after 1.25s, engage precision homing dive right onto playerOv!
                    if (t >= 5.65f)
                    {
                        PrimeTakeover = true;
                        PrimeHeadSpin = true;
                        TargetHeadOv = playerOv;
                        TargetArmOv[0] = playerOv + new Vector2(+95f, -55f);
                        TargetArmOv[3] = playerOv + new Vector2(-95f, -55f);
                        TargetArmOv[1] = playerOv + new Vector2(-85f, +85f);
                        TargetArmOv[2] = playerOv + new Vector2(+85f, +85f);
                    }

                    // ONLY kill on REAL CONTACT (vanilla kill OR skull physically on top of player <= 54px)! NEVER mid-air!
                    if ((t >= 4.46f && hasFreshTml && !latestTml!.PlayerAlive)
                        || (t >= 4.55f && distToPlayer <= 54f)
                        || t >= 8.20f)
                    {
                        _didEnrageKill = true;
                        _enrageKillAt = t;
                        PrimeTakeover = false;
                        queueCmd("PRIME_ENRAGE_KILL");
                        spawnBurst(playerOv.X, playerOv.Y, 64, "blood");
                        spawnBurst(playerOv.X, playerOv.Y, 36, "glass");
                        shakeTime = 0.44f;
                        shakeAmp = 22f;
                        Console.WriteLine($"[PRIME EXACT-CONTACT KILL] 精准贴脸撞死 -99999 (dist={distToPlayer:F0}px)！！0.55s 死寂后弹「别看了，下个就是你 :)」-> 1.05s 直接撞碎弹窗冲出屏幕！");
                    }
                }
                else
                {
                    if (_enrageTrail.Count > 0) _enrageTrail.Dequeue();

                    double sinceKill = t - _enrageKillAt;
                    if (_chainToScreenBreakout)
                    {
                        if (!_didSpawnNextIsYouPopup && sinceKill >= 0.55)
                        {
                            _didSpawnNextIsYouPopup = true;
                            _nextIsYouPopupAt = t;
                            gags.ResetUserClosedPopupCount();
                            gags.SpawnCenteredFinalKickerPopup("机械骷髅王", "别看了，下个就是你 :)", monitorR);
                            Console.WriteLine("[PRIME WARNING] BONG!! 弹出「别看了，下个就是你 :)」-> 1.05 秒后直接撞碎弹窗冲出屏幕！");
                        }
                        else if (_didSpawnNextIsYouPopup)
                        {
                            double sincePopup = t - _nextIsYouPopupAt;
                            if (sincePopup >= 1.05 || (sincePopup >= 0.30 && gags.UserClosedPopupCount > 0))
                            {
                                StartScreenBreakoutFinale(tmlHwnd, overlayHwnd, splitCtrl, gags, monitorR, keepPopupForSnapshot: true);
                            }
                        }
                    }
                }
            }
        }
        else if (Phase == PrimePhase.ScreenBreakoutFinale)
        {
            PrimeTakeover = true;
            PrimeHeadSpin = true;
            float t = (float)_phaseTime;

            if (!_didGlassSmashSfx && t >= 0.70f)
            {
                _didGlassSmashSfx = true;
                queueCmd("PRIME_GLASS_SMASH_SFX");
            }
            if (!_didFinalCutSfx && t >= 1.72f)
            {
                _didFinalCutSfx = true;
                queueCmd("PRIME_FINAL_CUT_SFX");
            }
            // Safe, zero-privacy-risk, 100% Terraria-context stinger 0.30s after pitch-black cut!
            if (!_didFinalKickerPopup && t >= 2.10f)
            {
                _didFinalKickerPopup = true;
                gags.SpawnDualButtonStingerPopup(
                    "泰拉瑞亚",
                    "机械骷髅王已逃出窗口，正在寻找你的鼠标",
                    "投降",
                    "召唤肉山救命",
                    monitorR);
                Console.WriteLine("[PRIME FINALE] BONG!! 弹出安全游戏彩蛋窗「机械骷髅王已逃出窗口，正在寻找你的鼠标 [投降][召唤肉山救命]」！(按 [Num .] 还原)");
            }
        }
    }

    public void Render(
        TmlToOverlayPacket latestTml,
        RECT winR,
        int ovX,
        int ovY,
        int ovW,
        int ovH,
        float clientScaleX,
        double now,
        WindowSplitController splitCtrl,
        Func<float, float, Vector2> viewportToOverlay)
    {
        if (Phase == PrimePhase.ScreenBreakoutFinale)
        {
            RenderScreenBreakoutFinale(ovW, ovH, (float)_phaseTime);
            return;
        }

        float winLeft = winR.Left - ovX;
        float winTop = winR.Top - ovY;
        float winRight = winR.Right - ovX;
        float winBottom = winR.Bottom - ovY;
        float winCenterX = (winLeft + winRight) * 0.5f;

        // Layer 0: Active Diagonal Sawing Molten Groove (exact curve matching user's sketch!)
        if (Phase == PrimePhase.SawCutWindow && !splitCtrl.IsActive && _cutProgress > 0.005f)
        {
            RECT sr = _sawBaseCaptured ? _sawBaseWinRect : winR;
            DrawDiagonalSawFissure(sr.Left - ovX, sr.Top - ovY, sr.Width, sr.Height, _cutProgress, now);
        }

        // Layer 0.8: Ripped Win11 Taskbar / broken halves while resting on bottom-left (BEHIND broken shards so Right Shard HERO Godmode is 100% clear!)
        if (_taskbarCtrl.IsRestingBehindShards)
        {
            _taskbarCtrl.Render(ovW, ovH);
        }

        // Layer 1: Live-animated, freely-rotating Diagonal Left & Right Physics Window Shards (+ shadows & molten seams)!
        if (splitCtrl.IsActive)
        {
            splitCtrl.RenderShards(_moltenHeat, now);
        }

        // Layer 1.2: Ripped Win11 Taskbar while held, icon-plucked, bent, snapped, or flying straight at the player (IN FRONT of shards, BEHIND hands!)
        if (_taskbarCtrl.IsRipped && !_taskbarCtrl.IsRestingBehindShards)
        {
            if (Phase == PrimePhase.BrokenFightAwaitGodmode && latestTml.Prime.Active && _taskbarCtrl.IsSnapped)
            {
                foreach (var arm in latestTml.Prime.Arms)
                {
                    if (!arm.Active) continue;
                    if (arm.Kind == 2 && !_taskbarCtrl.RightHalfThrown)
                        _taskbarCtrl.SetRightHalfHeld(viewportToOverlay(arm.Vx, arm.Vy), arm.Rot - 0.25f);
                    else if (arm.Kind == 1 && !_taskbarCtrl.LeftHalfThrown)
                        _taskbarCtrl.SetLeftHalfHeld(viewportToOverlay(arm.Vx, arm.Vy), arm.Rot + 0.25f);
                }
            }
            _taskbarCtrl.Render(ovW, ovH);
        }

        // Layer 1.5: Sweeping horizontal crimson beams during Beat 3 BSOD Wallpaper Hijack!
        if (_laserFlash > 0.02f)
        {
            byte fa = (byte)Clamp(_laserFlash * 195f, 0f, 255f);
            float sweepY = Lerp(ovH * 0.12f, ovH * 0.78f, 1f - _laserFlash);
            Raylib.DrawRectangle(0, 0, ovW, ovH, new Color((byte)0, (byte)120, (byte)215, (byte)(fa / 4)));
            Raylib.DrawLineEx(new Vector2(winLeft - 50f, winTop + 46f), new Vector2(0f, sweepY), 16f * _laserFlash, new Color((byte)255, (byte)35, (byte)60, fa));
            Raylib.DrawLineEx(new Vector2(winLeft - 50f, winTop + 46f), new Vector2(0f, sweepY), 5f * _laserFlash, new Color((byte)255, (byte)225, (byte)230, fa));
            Raylib.DrawLineEx(new Vector2(winRight + 50f, winTop + 46f), new Vector2(ovW, sweepY), 16f * _laserFlash, new Color((byte)255, (byte)35, (byte)60, fa));
            Raylib.DrawLineEx(new Vector2(winRight + 50f, winTop + 46f), new Vector2(ovW, sweepY), 5f * _laserFlash, new Color((byte)255, (byte)225, (byte)230, fa));
        }

        // Layer 1.7: Crisp expanding click ring when PrimeVice pinches HERO's Mod buttons!
        if (_clickRippleTimer > 0.02f)
        {
            float rad = 14f + (1f - _clickRippleTimer) * 44f;
            byte ra = (byte)Clamp(_clickRippleTimer * 240f, 0f, 255f);
            Raylib.DrawCircleLines((int)_clickRipplePos.X, (int)_clickRipplePos.Y, rad, new Color(_clickRippleColor.R, _clickRippleColor.G, _clickRippleColor.B, ra));
            Raylib.DrawCircleLines((int)_clickRipplePos.X, (int)_clickRipplePos.Y, rad - 2f, new Color(_clickRippleColor.R, _clickRippleColor.G, _clickRippleColor.B, ra));
        }

        if (!TexturesLoaded || !latestTml.Prime.Active) return;

        var prime = latestTml.Prime;
        float zoomX = latestTml.ZoomX > 0.1f ? latestTml.ZoomX : 1f;
        float drawScale = zoomX * clientScaleX * (prime.Scale > 0.1f ? prime.Scale : 1f);
        Vector2 headPos = viewportToOverlay(prime.Vx, prime.Vy);

        _lastRenderedHeadOv = headPos;
        _lastRenderedScale = drawScale;
        _hasLastRenderedHead = true;

        // Layer 2: All 4 metallic BoneArm2 chains — ALWAYS use 1:1 vanilla Main.DrawNPCDirect BoneArm2 when within vanilla arm reach!
        bool lockViceToWhipCorner = Phase == PrimePhase.WindowSlamRevenge && splitCtrl.IsActive;
        Vector2 whipCornerOv = lockViceToWhipCorner ? splitCtrl.GetRightCornerGripWorldPos() : Vector2.Zero;
        Vector2 liveCannonArmPos = TargetArmOv[0];
        foreach (var arm in prime.Arms)
        {
            if (!arm.Active) continue;
            Vector2 armPos = (lockViceToWhipCorner && arm.Kind == 2) ? whipCornerOv : viewportToOverlay(arm.Vx, arm.Vy);
            if (arm.Kind == 0) liveCannonArmPos = armPos;

            float reach = Vector2.Distance(headPos, armPos);
            if ((!PrimeTakeover || reach <= 340f * drawScale) && !(lockViceToWhipCorner && arm.Kind == 2) && arm.Bones.Count >= 2)
            {
                foreach (var b in arm.Bones)
                {
                    Vector2 bp = viewportToOverlay(b.Vx, b.Vy);
                    DrawSpriteCentered(_texBone2, bp, b.Rot, drawScale, false, Color.White);
                }
            }
            else
            {
                float bendSign = arm.Side >= 0f ? -1f : +1f;
                Vector2 shoulder = headPos + new Vector2(arm.Side >= 0f ? -26f * drawScale : 26f * drawScale, 16f * drawScale);
                DrawTwoBoneChain(_texBone2, shoulder, armPos, bendSign, drawScale);
            }
        }

        // Layer 3: All 4 mechanical hands (Cannon, Saw, Vice, Laser)
        foreach (var arm in prime.Arms)
        {
            if (!arm.Active) continue;
            Vector2 armPos = (lockViceToWhipCorner && arm.Kind == 2) ? whipCornerOv : viewportToOverlay(arm.Vx, arm.Vy);
            float armRot = (lockViceToWhipCorner && arm.Kind == 2) ? (splitCtrl.RightShard.Rot * 0.78f) : arm.Rot;
            (Texture2D tex, int frames) = arm.Kind switch
            {
                0 => (_texCannon, _cannonFrames),
                1 => (_texSaw, _sawFrames),
                2 => (_texVice, _viceFrames),
                _ => (_texLaser, _laserFrames)
            };
            int fIdx = arm.Kind == 1 && Phase == PrimePhase.SawCutWindow
                ? ((int)(now * 32.0) % Math.Max(1, frames))
                : Math.Clamp(arm.Frame, 0, Math.Max(1, frames) - 1);

            DrawFrameSprite(tex, frames, fIdx, armPos, armRot, drawScale * (arm.Scale > 0.1f ? arm.Scale : 1f), arm.FlipX, Color.White);

            if (arm.Kind == 1 && Phase == PrimePhase.SawCutWindow && _cutProgress > 0.01f && !splitCtrl.IsActive)
            {
                float pulse = 0.7f + 0.3f * MathF.Sin((float)now * 55f);
                Raylib.DrawCircle((int)armPos.X, (int)(armPos.Y + 14f * drawScale), 20f * pulse, new Color(255, 165, 45, 105));
                Raylib.DrawCircle((int)armPos.X, (int)(armPos.Y + 14f * drawScale), 10f * pulse, new Color(255, 245, 195, 195));
            }
        }

        // Layer 4: 100% authentic vanilla Skeletron Prime Iron Skull (ZERO fake red tint / red glow!)
        bool inDaytimeCharge = Phase == PrimePhase.HeroCheatAndEnrageKill && _enrageChargeProgress > 0.005f;
        if (Phase == PrimePhase.HeroCheatAndEnrageKill && _enrageTrail.Count > 0)
        {
            int ti = 0;
            foreach (var tr in _enrageTrail)
            {
                ti++;
                byte ta = (byte)(ti * 26);
                DrawFrameSprite(_texHead, _headFrames, Math.Min(2, _headFrames - 1), tr.Pos, tr.Rot, drawScale, false, new Color((byte)220, (byte)228, (byte)240, ta));
            }
        }
        float drawHeadRot = inDaytimeCharge ? _enrageSpinRot : (_brokenQuestionFreeze ? 0.28f : prime.Rot);
        int headFrame = (prime.Spinning || (inDaytimeCharge && _enrageChargeProgress >= 0.12f))
            ? Math.Min(2, _headFrames - 1)
            : Math.Clamp(prime.Frame, 0, Math.Max(1, _headFrames) - 1);
        DrawFrameSprite(_texHead, _headFrames, headFrame, headPos, drawHeadRot, drawScale, false, Color.White);

        // Mobile-readable cyan Godmode shield pulse on broken-shard player right after clicking HERO Godmode!
        if (_brokenShieldTimer > 0.02f)
        {
            float pulse = 0.88f + 0.12f * MathF.Sin((float)now * 26f);
            byte sa = (byte)Clamp(_brokenShieldTimer * 220f, 0f, 220f);
            Raylib.DrawCircle((int)_brokenShieldPos.X, (int)_brokenShieldPos.Y, 44f * pulse, new Color((byte)65, (byte)225, (byte)255, (byte)(sa / 4)));
            Raylib.DrawCircleLines((int)_brokenShieldPos.X, (int)_brokenShieldPos.Y, 46f * pulse, new Color((byte)120, (byte)245, (byte)255, sa));
            Raylib.DrawCircleLines((int)_brokenShieldPos.X, (int)_brokenShieldPos.Y, 49f * pulse, new Color((byte)230, (byte)252, (byte)255, sa));
        }

        // Crisp Terraria pixel '?' comic freeze bubble right above Skeletron Prime's tilted skull (clamped >= 66px from top edge)!
        if (_brokenQuestionFreeze)
        {
            Vector2 bubPos = headPos + new Vector2(46f * MathF.Max(1f, drawScale * 0.65f), -78f * MathF.Max(1f, drawScale * 0.65f));
            bubPos.Y = MathF.Max(66f, bubPos.Y);
            float popSc = EaseOutCubic(Clamp((float)(_brokenGodmodeElapsed - 0.20) / 0.14f, 0f, 1f));
            if (_bubbleConfusedLoaded)
            {
                int bf = ((int)(now * 10.0)) % 6;
                DrawFrameSprite(_texBubbleConfused, 6, bf, bubPos, 0f, 1.85f * popSc, false, Color.White);
            }
            else if (popSc > 0.15f)
            {
                int rw = (int)(74 * popSc);
                int rh = (int)(54 * popSc);
                Raylib.DrawRectangleRounded(new Rectangle(bubPos.X - rw * 0.5f, bubPos.Y - rh * 0.5f, rw, rh), 0.35f, 6, Color.White);
                Raylib.DrawRectangleRoundedLinesEx(new Rectangle(bubPos.X - rw * 0.5f, bubPos.Y - rh * 0.5f, rw, rh), 0.35f, 6, 3f, new Color(30, 30, 38, 255));
                Raylib.DrawText("?", (int)(bubPos.X - 11), (int)(bubPos.Y - 19), 38, new Color(235, 45, 55, 255));
            }
        }

        // Layer 4.5: Beat 2 PrimeCannon charge-up glow, muzzle fire, flying vanilla Prime Bomb & impact shockwave (in front of arms!)
        if (_cannonCharge > 0.02f)
        {
            Vector2 muzzle = liveCannonArmPos + new Vector2(28f * drawScale, 0f);
            float pulse = 0.85f + 0.15f * MathF.Sin((float)now * 55f);
            byte a1 = (byte)Clamp(_cannonCharge * 165f, 0f, 255f);
            byte a2 = (byte)Clamp(_cannonCharge * 245f, 0f, 255f);
            Raylib.DrawCircleLines((int)muzzle.X, (int)muzzle.Y, (46f - _cannonCharge * 26f) * pulse, new Color((byte)255, (byte)165, (byte)40, a2));
            Raylib.DrawCircle((int)muzzle.X, (int)muzzle.Y, (8f + _cannonCharge * 18f) * pulse, new Color((byte)255, (byte)110, (byte)25, a1));
            Raylib.DrawCircle((int)muzzle.X, (int)muzzle.Y, (4f + _cannonCharge * 9f) * pulse, new Color((byte)255, (byte)245, (byte)200, a2));
        }
        if (_cannonFlash > 0.02f)
        {
            byte ca = (byte)Clamp(_cannonFlash * 245f, 0f, 255f);
            Vector2 muzzle = liveCannonArmPos + new Vector2(32f * drawScale, 0f);
            Raylib.DrawCircle((int)muzzle.X, (int)muzzle.Y, 96f * _cannonFlash, new Color((byte)255, (byte)115, (byte)20, (byte)(ca / 2)));
            Raylib.DrawCircle((int)muzzle.X, (int)muzzle.Y, 48f * _cannonFlash, new Color((byte)255, (byte)245, (byte)185, ca));
        }
        if (_cannonBombActive)
        {
            Raylib.DrawLineEx(_cannonBombStart, _cannonBombPos, 18f, new Color((byte)255, (byte)120, (byte)30, (byte)145));
            Raylib.DrawLineEx(_cannonBombStart, _cannonBombPos, 7f, new Color((byte)255, (byte)240, (byte)180, (byte)230));
            Raylib.DrawCircle((int)_cannonBombPos.X, (int)_cannonBombPos.Y, 30f, new Color((byte)255, (byte)110, (byte)20, (byte)140));
            if (_projTexLoaded)
            {
                int bf = ((int)(now * 24.0)) % Math.Max(1, _bombFrames);
                DrawFrameSprite(_texBomb, _bombFrames, bf, _cannonBombPos, _cannonBombRot, 2.3f * MathF.Max(1f, drawScale * 0.85f), false, Color.White);
            }
            else
            {
                Raylib.DrawCircle((int)_cannonBombPos.X, (int)_cannonBombPos.Y, 18f, new Color((byte)42, (byte)46, (byte)56, (byte)255));
                Raylib.DrawCircle((int)_cannonBombPos.X, (int)_cannonBombPos.Y, 8f, new Color((byte)255, (byte)65, (byte)55, (byte)255));
            }
        }
        if (_cannonImpactFlash > 0.02f)
        {
            float p = 1f - _cannonImpactFlash;
            byte ia = (byte)Clamp(_cannonImpactFlash * 245f, 0f, 255f);
            float rOuter = 45f + p * 195f;
            float rInner = 25f + p * 125f;
            Raylib.DrawCircle((int)_cannonImpactPos.X, (int)_cannonImpactPos.Y, rInner, new Color((byte)255, (byte)125, (byte)25, (byte)(ia / 2)));
            Raylib.DrawCircle((int)_cannonImpactPos.X, (int)_cannonImpactPos.Y, rInner * 0.55f, new Color((byte)255, (byte)250, (byte)215, ia));
            Raylib.DrawCircleLines((int)_cannonImpactPos.X, (int)_cannonImpactPos.Y, rOuter, new Color((byte)255, (byte)210, (byte)120, ia));
            Raylib.DrawCircleLines((int)_cannonImpactPos.X, (int)_cannonImpactPos.Y, rOuter - 3f, new Color((byte)255, (byte)110, (byte)35, ia));
        }

        // Plucked real Win11 taskbar icon gripped right inside PrimeVice's steel pincers during windup!
        if (_holdingPluckedIcon && _heldIconTex.Id != 0)
        {
            Vector2 drawIconPos = _heldIconPos;
            foreach (var arm in prime.Arms)
            {
                if (arm.Active && arm.Kind == 2)
                {
                    drawIconPos = viewportToOverlay(arm.Vx, arm.Vy) + new Vector2(0f, 16f);
                    break;
                }
            }
            Raylib.DrawCircle((int)drawIconPos.X, (int)drawIconPos.Y, 34f, new Color((byte)255, (byte)170, (byte)45, (byte)95));
            DrawSpriteCentered(_heldIconTex, drawIconPos, 0.14f, 1.45f, false, Color.White);
        }

        // Layer 5: Broken-window straight-line dodgeable shots (Bombs, Lasers, Plucked Real Win11 Icons) + mirrored in-game projectiles!
        for (int i = 0; i < _brokenShots.Count; i++)
        {
            var sh = _brokenShots[i];
            if (sh.Kind == 2 && sh.IconTex.Id != 0)
            {
                // Flying REAL Win11 Taskbar Icon with bright fiery motion trail so it's unmistakable on phone screens!
                Vector2 dirN = sh.Vel.LengthSquared() > 1f ? Vector2.Normalize(sh.Vel) : Vector2.UnitY;
                Raylib.DrawLineEx(sh.Pos - dirN * 56f, sh.Pos, 18f, new Color((byte)255, (byte)145, (byte)35, (byte)130));
                Raylib.DrawCircle((int)sh.Pos.X, (int)sh.Pos.Y, 36f, new Color((byte)255, (byte)205, (byte)80, (byte)95));
                DrawSpriteCentered(sh.IconTex, sh.Pos, sh.Rot, 1.50f, false, Color.White);
            }
            else if (sh.Kind == 0)
            {
                Raylib.DrawCircle((int)sh.Pos.X, (int)sh.Pos.Y, 20f, new Color((byte)255, (byte)110, (byte)25, (byte)115));
                if (_projTexLoaded)
                {
                    int bf = ((int)(now * 24.0)) % Math.Max(1, _bombFrames);
                    DrawFrameSprite(_texBomb, _bombFrames, bf, sh.Pos, sh.Rot, 1.55f * MathF.Max(1f, drawScale * 0.78f), false, Color.White);
                }
                else
                {
                    Raylib.DrawCircle((int)sh.Pos.X, (int)sh.Pos.Y, 13f, new Color((byte)42, (byte)46, (byte)56, (byte)255));
                }
            }
            else
            {
                if (_projTexLoaded)
                {
                    DrawSpriteCentered(_texProjLaser, sh.Pos, sh.Rot, 1.45f * MathF.Max(1f, drawScale * 0.78f), false, Color.White);
                }
                else
                {
                    Vector2 tail = sh.Pos - Vector2.Normalize(sh.Vel.LengthSquared() > 1f ? sh.Vel : Vector2.UnitY) * 28f;
                    Raylib.DrawLineEx(tail, sh.Pos, 6f, new Color((byte)255, (byte)60, (byte)130, (byte)230));
                }
            }
        }

        if (_projTexLoaded)
        {
            foreach (var pr in latestTml.Projectiles)
            {
                Vector2 pp = viewportToOverlay(pr.Vx, pr.Vy);
                float extraRot = 0f;
                if (splitCtrl.IsActive)
                {
                    pp = splitCtrl.MapOverlayPointToShard(pp, out _, out extraRot);
                }
                if (pr.Kind == "prime_bomb")
                {
                    int bf = pr.Frame % Math.Max(1, _bombFrames);
                    DrawFrameSprite(_texBomb, _bombFrames, bf, pp, pr.Rot + extraRot, drawScale * pr.Scale, false, Color.White);
                }
                else if (pr.Kind == "prime_laser")
                {
                    DrawSpriteCentered(_texProjLaser, pp, pr.Rot + extraRot, drawScale * pr.Scale, false, Color.White);
                }
            }
        }
    }

    private void RenderScreenBreakoutFinale(int ovW, int ovH, float t)
    {
        // Tightened 1.80s breakout smash -> 1.72s red flash -> 1.80s pitch-black cut (stinger rises at 2.10s!)
        if (t >= 1.72f)
        {
            if (t < 1.80f)
            {
                Raylib.DrawRectangle(0, 0, ovW, ovH, new Color(225, 22, 42, 255));
                return;
            }
            Raylib.DrawRectangle(0, 0, ovW, ovH, new Color(4, 4, 8, 255));
            if (t < 1.89f)
            {
                for (int sy = 0; sy < ovH; sy += 24)
                    Raylib.DrawRectangle(0, sy, ovW, 5, new Color(255, 255, 255, 36));
            }
            return;
        }

        // Pitch-black outer monitor bezel background
        Raylib.DrawRectangle(0, 0, ovW, ovH, new Color(4, 4, 8, 255));

        // 1. Fast Split-Depth 3D desktop pullback (100% -> 84% inside black monitor bezel!)
        float deskScale;
        float deskDim;
        if (t < 0.22f)
        {
            deskScale = 1.0f;
            deskDim = 0.06f * (t / 0.22f);
        }
        else if (t < 0.70f)
        {
            float ease = EaseOutCubic((t - 0.22f) / 0.48f);
            deskScale = 1.0f - 0.16f * ease;
            deskDim = 0.06f + 0.34f * ease;
        }
        else
        {
            deskScale = 0.84f;
            deskDim = 0.40f + Clamp((t - 0.70f) / 1.02f, 0f, 1f) * 0.36f;
        }

        // Violent shake & RGB chromatic offset on Impact #1 (0.70s) & Final Breakout Lunge (1.22s+)
        float shakeX = 0f, shakeY = 0f, rgbShift = 0f;
        if (t >= 0.70f && t < 0.84f)
        {
            shakeX = (float)(_rng.NextDouble() * 2 - 1) * 28f;
            shakeY = (float)(_rng.NextDouble() * 2 - 1) * 22f;
            rgbShift = 15f;
        }
        else if (t >= 0.84f && t < 1.22f)
        {
            shakeX = (float)(_rng.NextDouble() * 2 - 1) * 8f;
            shakeY = (float)(_rng.NextDouble() * 2 - 1) * 8f;
            rgbShift = 5f;
        }
        else if (t >= 1.22f)
        {
            float p = Clamp((t - 1.22f) / 0.50f, 0f, 1f);
            float amp = 14f + p * 36f;
            shakeX = (float)(_rng.NextDouble() * 2 - 1) * amp;
            shakeY = (float)(_rng.NextDouble() * 2 - 1) * amp;
            rgbShift = 8f + p * 18f;
        }

        float dw = ovW * deskScale;
        float dh = ovH * deskScale;
        float dx = (ovW - dw) * 0.5f + shakeX;
        float dy = (ovH - dh) * 0.5f + shakeY;

        if (_desktopSnapLoaded)
        {
            var src = new Rectangle(0, 0, _desktopSnapTex.Width, _desktopSnapTex.Height);
            var dst = new Rectangle(dx, dy, dw, dh);
            Raylib.DrawTexturePro(_desktopSnapTex, src, dst, Vector2.Zero, 0f, Color.White);
        }
        Raylib.DrawRectangle((int)dx, (int)dy, (int)dw, (int)dh, new Color((byte)10, (byte)4, (byte)14, (byte)Clamp(deskDim * 255f, 0f, 255f)));
        if (deskScale < 0.995f)
            Raylib.DrawRectangleLinesEx(new Rectangle(dx, dy, dw, dh), 3f, new Color(145, 162, 195, 150));

        if (!TexturesLoaded) return;

        // 2. Skeletron Prime Z-depth motion + 4 REAL vanilla arms gripping the black monitor bezel!
        // In 0..0.70s skull rises from slightly BELOW center so centered "别看了，下个就是你 :)" text stays 100% readable until smash!
        float unit = ovW / 640f;
        float centerX = ovW * 0.5f;
        float centerY = ovH * 0.5f - 14f * unit;
        float lowerStartY = ovH * 0.5f + 74f * unit;
        float headCx = centerX + shakeX * 0.4f;
        float headCy = centerY + shakeY * 0.4f;
        float headScale, headRot, armScale, shadowY;
        bool useSpiked;
        Vector2 lHand, rHand, lLow, rLow;

        float bL = dx + 6f;
        float bR = dx + dw - 6f;
        float bB = dy + dh - 6f;

        if (t < 0.22f)
        {
            float p = t / 0.22f;
            float entryEase = EaseOutCubic(p);
            headCx = Lerp(_finaleStartHeadPos.X, centerX, entryEase) + shakeX * 0.4f;
            headCy = Lerp(_finaleStartHeadPos.Y, lowerStartY, entryEase) + shakeY * 0.4f;
            headScale = Lerp(_finaleStartHeadScale, 1.05f * unit, entryEase);
            lHand = new Vector2(headCx - 120f * unit, headCy + 16f * unit);
            rHand = new Vector2(headCx + 120f * unit, headCy + 16f * unit);
            lLow = new Vector2(headCx - 92f * unit, headCy + 78f * unit);
            rLow = new Vector2(headCx + 92f * unit, headCy + 78f * unit);
            armScale = Lerp(_finaleStartHeadScale * 0.95f, 1.05f * unit, entryEase);
            shadowY = 14f * unit * entryEase;
            headRot = 0f;
            useSpiked = p > 0.50f;
        }
        else if (t < 0.70f)
        {
            // Grips black bezel & rockets straight UP & OUT through the centered "别看了，下个就是你 :)" popup!
            float p = (t - 0.22f) / 0.48f;
            float ep = MathF.Pow(p, 2.0f);
            headCy = Lerp(lowerStartY, centerY, ep) + shakeY * 0.4f;
            headScale = (1.05f + 2.82f * ep) * unit;
            lHand = Vector2.Lerp(new Vector2(headCx - 120f * unit, headCy + 16f * unit), new Vector2(bL - 30f * unit, ovH * 0.5f - 20f * unit), EaseOutCubic(p));
            rHand = Vector2.Lerp(new Vector2(headCx + 120f * unit, headCy + 16f * unit), new Vector2(bR + 30f * unit, ovH * 0.5f - 20f * unit), EaseOutCubic(p));
            lLow = Vector2.Lerp(new Vector2(headCx - 92f * unit, headCy + 78f * unit), new Vector2(bL + 14f * unit, bB + 10f * unit), EaseOutCubic(p));
            rLow = Vector2.Lerp(new Vector2(headCx + 92f * unit, headCy + 78f * unit), new Vector2(bR - 14f * unit, bB + 10f * unit), EaseOutCubic(p));
            armScale = (1.05f + 0.90f * ep) * unit;
            shadowY = (16f + 72f * ep) * unit;
            headRot = p * MathF.PI * 4.0f; // Lands upright at 4*PI staring directly at viewer on smash!
            useSpiked = true;
        }
        else if (t < 1.22f)
        {
            float p = (t - 0.70f) / 0.52f;
            headScale = (3.87f + 0.24f * MathF.Sin(p * 34f)) * unit;
            headCx += (float)(_rng.NextDouble() * 2 - 1) * 7f * unit;
            headCy += (float)(_rng.NextDouble() * 2 - 1) * 7f * unit;
            lHand = new Vector2(bL - 34f * unit, ovH * 0.5f - 18f * unit);
            rHand = new Vector2(bR + 34f * unit, ovH * 0.5f - 18f * unit);
            lLow = new Vector2(bL - 6f * unit, bB + 14f * unit);
            rLow = new Vector2(bR + 6f * unit, bB + 14f * unit);
            armScale = 1.98f * unit;
            shadowY = 88f * unit;
            headRot = t < 0.80f ? 0f : MathF.Sin((t - 0.80f) * 55f) * 0.16f;
            useSpiked = true;
        }
        else
        {
            float p = Clamp((t - 1.22f) / 0.50f, 0f, 1f);
            float ep = MathF.Pow(p, 2.25f);
            headScale = (3.95f + 7.8f * ep) * unit;
            lHand = new Vector2(bL - (42f + 120f * ep) * unit, ovH * 0.5f - 10f * unit);
            rHand = new Vector2(bR + (42f + 120f * ep) * unit, ovH * 0.5f - 10f * unit);
            lLow = new Vector2(bL - (28f + 90f * ep) * unit, bB + 22f * unit);
            rLow = new Vector2(bR + (28f + 90f * ep) * unit, bB + 22f * unit);
            armScale = (2.02f + 1.35f * ep) * unit;
            shadowY = 96f * unit;
            headRot = MathF.Sin(p * 24f) * 0.24f;
            useSpiked = true;
        }

        // Deep drop shadow projected back onto receding desktop (3D Z-elevation illusion!)
        int headFrame = useSpiked ? Math.Min(2, _headFrames - 1) : 0;
        DrawFrameSprite(_texHead, _headFrames, headFrame, new Vector2(headCx, headCy + shadowY), headRot, headScale * 1.05f, false, new Color(0, 0, 0, 145));

        // 4 REAL vanilla metallic BoneArm2 chains + 4 hands gripping PAST the 84% desktop border onto black bezel!
        float shOff = 26f * MathF.Min(2.3f, headScale / unit) * unit;
        DrawTwoBoneChain(_texBone2, new Vector2(headCx - shOff, headCy + 10f * unit), lHand, -1f, armScale * 0.92f);
        DrawTwoBoneChain(_texBone2, new Vector2(headCx + shOff, headCy + 10f * unit), rHand, +1f, armScale * 0.92f);
        DrawTwoBoneChain(_texBone2, new Vector2(headCx - shOff * 0.8f, headCy + 24f * unit), lLow, -1f, armScale * 0.85f);
        DrawTwoBoneChain(_texBone2, new Vector2(headCx + shOff * 0.8f, headCy + 24f * unit), rLow, +1f, armScale * 0.85f);

        int sawF = (int)(t * 32f) % Math.Max(1, _sawFrames);
        int viceF = (int)(t * 10f) % Math.Max(1, _viceFrames);
        DrawFrameSprite(_texVice, _viceFrames, viceF, lHand, 1.35f, armScale * 1.15f, false, Color.White);
        DrawFrameSprite(_texSaw, _sawFrames, sawF, rHand, -1.35f + MathF.Sin(t * 40f) * 0.12f, armScale * 1.18f, false, Color.White);
        DrawFrameSprite(_texLaser, _laserFrames, 0, lLow, +0.55f, armScale * 1.02f, false, Color.White);
        DrawFrameSprite(_texCannon, _cannonFrames, 0, rLow, -0.55f, armScale * 1.02f, false, Color.White);

        // 7-layer vanilla metallic Z-depth zoom trails during leaps (NO artificial red tint!)
        if (t >= 0.40f)
        {
            for (int ti = 7; ti >= 1; ti--)
            {
                float frac = ti / 8f;
                byte ta = (byte)Clamp((1f - frac) * 78f, 0f, 255f);
                DrawFrameSprite(_texHead, _headFrames, headFrame, new Vector2(headCx, headCy), headRot - ti * 0.22f,
                    headScale * (1f - frac * 0.50f), false, new Color((byte)220, (byte)228, (byte)240, ta));
            }
        }

        // Pure 100% vanilla Terraria Skeletron Prime head sprite (Color.White, zero fake red tint!)
        if (t < 1.22f)
        {
            DrawFrameSprite(_texHead, _headFrames, headFrame, new Vector2(headCx, headCy), headRot, headScale, false, Color.White);
        }

        // Shattered Monitor Glass Spiderweb (appears on Impact #1 at 0.70s!)
        float crackRadius = MathF.Max(ovW, ovH) * 0.56f;
        if (t >= 0.70f)
        {
            if (t < 1.22f)
            {
                DrawSpiderwebCracks(ovW * 0.5f + shakeX * 0.5f, ovH * 0.5f + shakeY * 0.5f, crackRadius, 1f);
            }
            else
            {
                float p = Clamp((t - 1.22f) / 0.50f, 0f, 1f);
                DrawSpiderwebCracks(ovW * 0.5f + shakeX, ovH * 0.5f + shakeY, crackRadius, 1f + p * 0.55f);

                DrawFrameSprite(_texHead, _headFrames, headFrame, new Vector2(headCx, headCy), headRot, headScale, false, Color.White);

                foreach (var s in _glassShards)
                {
                    float rr = s.BaseR + p * (ovW * 0.62f);
                    float sx = ovW * 0.5f + MathF.Cos(s.Ang) * rr;
                    float sy = ovH * 0.5f + MathF.Sin(s.Ang) * rr;
                    float sz = s.Size + p * 42f;
                    float a = s.Rot + p * 5f;
                    var v1 = new Vector2(sx + MathF.Cos(a) * sz, sy + MathF.Sin(a) * sz);
                    var v2 = new Vector2(sx + MathF.Cos(a + 2.1f) * sz * 0.75f, sy + MathF.Sin(a + 2.1f) * sz * 0.75f);
                    var v3 = new Vector2(sx + MathF.Cos(a + 4.3f) * sz * 0.65f, sy + MathF.Sin(a + 4.3f) * sz * 0.65f);
                    Raylib.DrawTriangle(v1, v3, v2, new Color(220, 245, 255, 215));
                    Raylib.DrawTriangleLines(v1, v3, v2, new Color(255, 255, 255, 245));
                }
            }
        }

        if (t >= 0.70f && t < 0.76f)
            Raylib.DrawRectangle(0, 0, ovW, ovH, new Color(255, 245, 248, 135));
    }

    private void DrawSpiderwebCracks(float cx, float cy, float radius, float scaleExp)
    {
        var center = new Vector2(cx, cy);
        float r = radius * scaleExp;
        int n = _crackRays.Count;

        foreach (int rIdx in new[] { 1, 2, 3 })
        {
            for (int i = 0; i < n; i++)
            {
                if ((i + rIdx) % 5 == 0) continue;
                Vector2 p1 = center + _crackRays[i].Pts[rIdx] * r;
                Vector2 p2 = center + _crackRays[(i + 1) % n].Pts[rIdx] * r;
                Raylib.DrawLineEx(p1 + new Vector2(2f, 2f), p2 + new Vector2(2f, 2f), 3.4f, new Color(0, 0, 0, 220));
                Raylib.DrawLineEx(p1, p2, 1.8f, new Color(235, 248, 255, 235));
            }
        }

        foreach (var ray in _crackRays)
        {
            for (int k = 0; k < ray.Pts.Length - 1; k++)
            {
                Vector2 a = center + ray.Pts[k] * r;
                Vector2 b = center + ray.Pts[k + 1] * r;
                float lw = k < 2 ? 4.2f : (k < 4 ? 2.8f : 1.8f);
                Raylib.DrawLineEx(a + new Vector2(2f, 2f), b + new Vector2(2f, 2f), lw + 1.8f, new Color(0, 0, 0, 235));
                Raylib.DrawLineEx(a, b, lw, new Color(245, 252, 255, 245));
            }
            foreach (var (fa, fb) in ray.Forks)
            {
                Vector2 a = center + fa * r;
                Vector2 b = center + fb * r;
                Raylib.DrawLineEx(a + new Vector2(1.5f, 1.5f), b + new Vector2(1.5f, 1.5f), 2.8f, new Color(0, 0, 0, 200));
                Raylib.DrawLineEx(a, b, 1.4f, new Color(235, 248, 255, 220));
            }
        }

        Raylib.DrawCircle((int)cx, (int)cy, 22f * scaleExp, new Color(255, 255, 255, 165));
    }

    private static void DrawDiagonalSawFissure(float winX, float winY, float winW, float winH, float progress, double now)
    {
        if (progress < 0.005f) return;

        const int steps = 28;
        int maxIdx = Math.Max(1, (int)MathF.Ceiling(progress * steps));
        Vector2 prev = Vector2.Zero;
        Vector2 tip = Vector2.Zero;

        for (int i = 0; i <= maxIdx; i++)
        {
            float frac = MathF.Min(progress, (float)i / steps);
            Vector2 norm = WindowSplitController.SampleCutCurveNorm(frac, out _);
            Vector2 pt = new(winX + norm.X * winW, winY + norm.Y * winH);
            if (i > 0)
            {
                byte hotA = (byte)(195 + 60 * MathF.Sin((float)now * 38f + i * 0.6f));
                Raylib.DrawLineEx(prev, pt, 28f, new Color((byte)255, (byte)85, (byte)20, (byte)88));
                Raylib.DrawLineEx(prev, pt, 13f, new Color((byte)10, (byte)6, (byte)12, (byte)242));
                Raylib.DrawLineEx(prev, pt, 5f, new Color((byte)255, (byte)195, (byte)75, hotA));
            }
            prev = pt;
            tip = pt;
        }

        Raylib.DrawCircle((int)tip.X, (int)tip.Y, 20f, new Color((byte)255, (byte)145, (byte)35, (byte)175));
        Raylib.DrawCircle((int)tip.X, (int)tip.Y, 9f, new Color((byte)255, (byte)250, (byte)220, (byte)245));
    }

    private static void DrawSpriteCentered(Texture2D tex, Vector2 center, float rotRad, float scale, bool flipX, Color tint)
    {
        var src = new Rectangle(0, 0, flipX ? -tex.Width : tex.Width, tex.Height);
        float w = tex.Width * scale;
        float h = tex.Height * scale;
        var dst = new Rectangle(center.X, center.Y, w, h);
        Raylib.DrawTexturePro(tex, src, dst, new Vector2(w * 0.5f, h * 0.5f), rotRad * (180f / MathF.PI), tint);
    }

    private static void DrawFrameSprite(Texture2D tex, int frameCount, int frameIdx, Vector2 center, float rotRad, float scale, bool flipX, Color tint)
    {
        int fc = Math.Max(1, frameCount);
        int fh = Math.Max(1, tex.Height / fc);
        int fi = Math.Clamp(frameIdx, 0, fc - 1);
        var src = new Rectangle(0, fi * fh, flipX ? -tex.Width : tex.Width, fh);
        float w = tex.Width * scale;
        float h = fh * scale;
        var dst = new Rectangle(center.X, center.Y, w, h);
        Raylib.DrawTexturePro(tex, src, dst, new Vector2(w * 0.5f, h * 0.5f), rotRad * (180f / MathF.PI), tint);
    }

    private static void DrawTwoBoneChain(Texture2D boneTex, Vector2 shoulder, Vector2 hand, float bendSign, float scale)
    {
        Vector2 delta = hand - shoulder;
        float d = delta.Length();
        if (d < 4f) return;

        float segLen = MathF.Max(16f, boneTex.Height * scale * 0.90f);
        Vector2 dir = delta / d;
        Vector2 perp = bendSign < 0f ? new Vector2(-dir.Y, dir.X) : new Vector2(dir.Y, -dir.X);

        float halfD = d * 0.5f;
        float elbowOffset = halfD < segLen
            ? MathF.Sqrt(MathF.Max(0f, segLen * segLen - halfD * halfD))
            : MathF.Min(32f * scale, d * 0.08f);
        Vector2 elbow = (shoulder + hand) * 0.5f + perp * elbowOffset;

        DrawBoneSegment(boneTex, shoulder, elbow, scale);
        DrawBoneSegment(boneTex, elbow, hand, scale);
    }

    /// <summary>
    /// Draws EXACTLY ONE unstretched original-proportion BoneArm2 sprite centered on a -> b!
    /// Combined with DrawTwoBoneChain, every Skeletron Prime arm ALWAYS has strictly 2 bone segments (100% faithful to vanilla Terraria!).
    /// </summary>
    private static void DrawBoneSegment(Texture2D boneTex, Vector2 a, Vector2 b, float scale)
    {
        Vector2 d = b - a;
        float len = d.Length();
        if (len < 2f) return;
        float rot = MathF.Atan2(d.Y, d.X) - MathF.PI * 0.5f;
        Vector2 mid = (a + b) * 0.5f;
        float drawW = boneTex.Width * scale;
        float drawH = boneTex.Height * scale;
        var src = new Rectangle(0, 0, boneTex.Width, boneTex.Height);
        var origin = new Vector2(drawW * 0.5f, drawH * 0.5f);
        Raylib.DrawTexturePro(boneTex, src, new Rectangle(mid.X, mid.Y, drawW, drawH), origin, rot * (180f / MathF.PI), Color.White);
    }

    public void Dispose()
    {
        _taskbarCtrl.Dispose();
        UnloadDesktopSnap();
        if (TexturesLoaded)
        {
            Raylib.UnloadTexture(_texHead);
            Raylib.UnloadTexture(_texCannon);
            Raylib.UnloadTexture(_texSaw);
            Raylib.UnloadTexture(_texVice);
            Raylib.UnloadTexture(_texLaser);
            Raylib.UnloadTexture(_texBone2);
            TexturesLoaded = false;
        }
        if (_projTexLoaded)
        {
            Raylib.UnloadTexture(_texBomb);
            Raylib.UnloadTexture(_texProjLaser);
            _projTexLoaded = false;
        }
        if (_bubbleConfusedLoaded)
        {
            Raylib.UnloadTexture(_texBubbleConfused);
            _bubbleConfusedLoaded = false;
        }
    }
}
