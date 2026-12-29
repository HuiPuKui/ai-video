using System.IO.MemoryMappedFiles;
using System.Numerics;
using Raylib_cs;
using Color = Raylib_cs.Color;
using Rectangle = Raylib_cs.Rectangle;

namespace DesktopOverlay;

public enum WofPhase
{
    Idle,
    EmergingAndBounce,      // Beat 1-2: 1080p Wall of Flesh emerges from far-left screen edge; gun bullets bounce off left window border!
    PlayerRooftopCombat,    // Beat 3-4 (Num 2): Player leaps onto real Win11 title bar, walks (A/D) & shoots left across desktop!
    FirewallShieldDeploy,   // Beat 5   (Num 3 / auto after 10 hits): WoF drags out REAL Win11 Firewall window to block bullets!
    BehindBackAttack,       // Beat 6   (User drags real window LEFT behind WoF, or Num 4): Rooftop player turns right & shoots WoF's back!
    TongueWhipRight,        // Beat 7   (Auto 1.25s after drag-behind): WoF eyes snap 180°, Tongue whips real window flying back to right edge!
    DunkBackInWindow,       // Beat 8a  (Auto / Num 5): Tentacle grabs rooftop player, dunks back through title bar & slaps lid!
    HorizontalCrushAndSweep,// Beat 8b  (Auto): WoF squeezes real window horizontally to Windows min width -> kills player -> sweeps right off screen!
    PostSweepGuideRevenge   // Beat 9   (Auto / Num 6): Window restores cleanly -> player respawns -> Guide hoists & throws player into real lava!
}

public sealed class WofOverlayController : IDisposable
{
    private const string LivePlayerMmfName = "TerrariaBreakout_LivePlayerFrame";
    private const int LiveFrameW = 160;
    private const int LiveFrameH = 160;
    private const int LiveAnchorX = 80;
    private const int LiveAnchorY = 128;
    private const int LiveMmfMagic = 0x54504C52;
    private const int LiveMmfHeaderBytes = 16;
    private const int LiveMmfTotalBytes = LiveMmfHeaderBytes + LiveFrameW * LiveFrameH * 4;

    private readonly string _sharedAssetDir;
    private readonly RealFirewallWindowController _firewall = new();
    private readonly Random _rng = new();

    private double _lastTexCheck = -10;
    private DateTime _lastPlayerTexWriteUtc = DateTime.MinValue;
    private DateTime _lastGunTexWriteUtc = DateTime.MinValue;

    // Live 60fps 160x160 real-player mirror streamed via zero-disk-I/O Windows Shared Memory
    private MemoryMappedFile? _livePlayerMmf;
    private MemoryMappedViewAccessor? _livePlayerView;
    private readonly byte[] _livePlayerPixels = new byte[LiveFrameW * LiveFrameH * 4];
    private Texture2D _texLivePlayer;
    private bool _livePlayerTexAllocated;
    private bool _livePlayerHasFrame;
    private int _lastLivePlayerSeq = -1;
    private double _lastMmfRetryAt = -10;

    private Texture2D _texWall;
    private Texture2D _texMouth;
    private Texture2D _texEye;
    private Texture2D _texHungry;
    private Texture2D _texChain;
    private Texture2D _texGreenLaser;
    private Texture2D _texHeldGun;
    private Texture2D _texPlayerWalk;

    private int _wallFrames = 3;
    private int _mouthFrames = 2;
    private int _eyeFrames = 2;
    private int _hungryFrames = 6;

    public bool TexturesLoaded { get; private set; }
    private bool _playerTexLoaded;
    private bool _gunTexLoaded;
    private bool _greenLaserLoaded;
    private bool _chainTexLoaded;
    private bool _loadedFromRepoFallback;

    public WofPhase Phase { get; private set; } = WofPhase.Idle;
    private double _phaseTime;
    private double _totalTime;

    // Wall of Flesh horizontal front edge in overlay coordinates (0 = left edge of monitor)
    private float _wofFrontX = -260f;
    private float _wofTargetX = 250f;
    private float _wofScale = 1.45f;
    private bool _eyesLookBackward;
    private float _eyeRageGlow;

    // 6 writhing Hungry tentacles anchored to Wall of Flesh
    private readonly Vector2[] _hungryPos = new Vector2[6];
    private readonly float[] _hungryPhase = { 0.0f, 1.1f, 2.3f, 3.4f, 4.7f, 5.6f };
    private readonly float[] _hungryYFrac = { 0.14f, 0.28f, 0.42f, 0.58f, 0.72f, 0.86f };
    private bool _ateLeftFiles;

    // Rooftop player state (100% live real in-game character walking, jumping & shooting on real Win11 title bar!)
    private bool _rooftopPlayerVisible;
    private float _rooftopRelX = 220f; // Relative to winLeft
    private float _rooftopJumpYOffset; // Negative = jumping above title bar; 0 = boots flush on winTop!
    private float _rooftopVelXTml;     // Terraria world horizontal velocity (px/tick)
    private float _rooftopVelYTml;     // Terraria world vertical velocity (px/tick)
    private float _rooftopJumpTicks;   // Remaining vanilla variable-height jump hold ticks (max 15)
    private bool _prevJumpDown;
    private int _rooftopFacing = -1;   // -1 = facing left (toward WoF), +1 = facing right (behind WoF!)
    private float _rooftopMoveSpeedTml;
    private bool _rooftopShooting;
    private float _rooftopShootHoldTimer;
    private float _rooftopAimAngle = MathF.PI;
    private float _muzzleFlashTimer;
    private double _nextShotAt;
    private int _bossHitsCount;
    private bool _autoFirewallTriggered;
    private float _lastGameScale = 1.0f;

    // Live player movement & Space Gun parameters mirrored from Main.LocalPlayer!
    private float _plrMaxRunSpeed = 3.0f;
    private float _plrAccRunSpeed = 6.0f;
    private float _plrRunAccel = 0.10f;
    private float _plrRunSlowdown = 0.20f;
    private float _plrJumpSpeed = 5.01f;
    private float _plrGravity = 0.40f;
    private int _spaceGunUseTime = 17;
    private int _spaceGunDamage = 22;
    private float _spaceGunScale = 1.0f;

    // Desktop Space Gun green laser beams & authentic floating damage popups
    private struct DesktopBullet
    {
        public Vector2 Origin; // Exact muzzle (or bounce point) so beam tail NEVER pokes backwards through gun/player!
        public Vector2 Pos;
        public Vector2 Vel;
        public float Life;
        public bool Bounced;
    }

    private struct DamagePopup
    {
        public Vector2 Pos;
        public Vector2 Vel;
        public string Text;
        public Color Color;
        public float Life;
        public float MaxLife;
        public int FontSize;
    }

    private readonly List<DesktopBullet> _bullets = new();
    private readonly List<DamagePopup> _popups = new();

    // Real window drag detection & whip-back state
    private RECT _origWinRect;
    private bool _hasOrigWinRect;
    private int _prevWinLeft;
    private int _prevWinTop;
    private bool _prevLmbDown;
    private double _behindReleaseElapsed;
    private bool _assistGlideLeft;
    private RECT _glideStartRect;
    private float _glideTimer;

    private RECT _whipStartRect;
    private float _whipTargetLeft;
    private float _whipTargetTop;
    private bool _didTongueSfx;
    private bool _didKnockFirewall;
    private bool _didWhipSlamSfx;
    private Vector2 _tongueTipOv;
    private bool _tongueVisible;

    // Dunk back into window state
    private Vector2 _dunkPlayerPos;
    private Vector2 _dunkStartPos;
    private bool _didDunkReturnCmd;
    private bool _didLidSlapSfx;
    private RECT _dunkBaseWinRect;

    // Horizontal squeeze to Windows real minimum width -> sweep right off screen!
    private RECT _crushBaseWinRect;
    private int _crushStage;
    private bool _crushHit1;
    private bool _crushHit2;
    private bool _crushKilled;
    private bool _crushHitMinWidth;
    private int _crushMinObservedW = 9999;
    private bool _crushWindowRestored;
    private double _postSweepElapsed;

    // Shield blue ripple visual right on the real Firewall window's right edge
    private float _shieldFlashTimer;
    private Vector2 _shieldFlashPos;

    public bool WofBreakoutMode => Phase != WofPhase.Idle && Phase != WofPhase.PostSweepGuideRevenge;
    public bool WofOverlayOwnsDraw => Phase != WofPhase.Idle && Phase != WofPhase.PostSweepGuideRevenge;
    public bool WofRooftopActive =>
        Phase == WofPhase.PlayerRooftopCombat
        || Phase == WofPhase.FirewallShieldDeploy
        || Phase == WofPhase.BehindBackAttack
        || Phase == WofPhase.TongueWhipRight
        || (Phase == WofPhase.DunkBackInWindow && !_didDunkReturnCmd);
    public bool WofLeftBounceActive => Phase == WofPhase.EmergingAndBounce;
    public bool WofHorizontalCrushActive => Phase == WofPhase.HorizontalCrushAndSweep && !_crushKilled;
    public int WofCrushStage => _crushStage;
    public float WofFrontOvX => _wofFrontX;
    public int WofRooftopFacing => _rooftopFacing;
    public float WofRooftopMoveSpeed => _rooftopMoveSpeedTml;
    public float WofRooftopVelY => _rooftopVelYTml;
    public bool WofRooftopShooting => _rooftopShooting;
    public float WofRooftopAimAngle => _rooftopAimAngle;

    public WofOverlayController(string sharedAssetDir)
    {
        _sharedAssetDir = sharedAssetDir;
    }

    public void PrepareFirewallAndAssets(IntPtr tmlHwnd, RECT mon, RECT workR, Action<string, int, float, float, int> queueCmd)
    {
        queueCmd("WOF_PREP_SNAPSHOT", 0, 0f, 0f, 0);
        _firewall.PrepareAsync(tmlHwnd, mon, workR);
        Console.WriteLine("[WOF PREP] Pre-opening REAL Windows Defender Firewall window & exporting player/WoF textures...");
    }

    public void TryLoadTextures(double now)
    {
        if (now - _lastTexCheck < 0.45) return;
        _lastTexCheck = now;

        if (!TexturesLoaded || _loadedFromRepoFallback)
        {
            string pWall = Path.Combine(_sharedAssetDir, "wof_wall.png");
            string pMouth = Path.Combine(_sharedAssetDir, "wof_mouth.png");
            string pEye = Path.Combine(_sharedAssetDir, "wof_eye.png");
            string pHungry = Path.Combine(_sharedAssetDir, "wof_hungry.png");
            string pChain = Path.Combine(_sharedAssetDir, "wof_chain.png");
            string pMeta = Path.Combine(_sharedAssetDir, "wof_meta.txt");

            if (File.Exists(pWall) && File.Exists(pMouth) && File.Exists(pEye) && File.Exists(pHungry))
            {
                UnloadCoreWofTextures();
                _texWall = LoadPointTex(pWall);
                _texMouth = LoadPointTex(pMouth);
                _texEye = LoadPointTex(pEye);
                _texHungry = LoadPointTex(pHungry);
                if (File.Exists(pChain))
                {
                    _texChain = LoadPointTex(pChain);
                    _chainTexLoaded = _texChain.Id != 0;
                }

                if (File.Exists(pMeta))
                {
                    foreach (var line in File.ReadAllLines(pMeta))
                    {
                        var parts = line.Split('=');
                        if (parts.Length != 2 || !int.TryParse(parts[1].Trim(), out int v) || v <= 0) continue;
                        switch (parts[0].Trim())
                        {
                            case "wallFrames": _wallFrames = v; break;
                            case "mouthFrames": _mouthFrames = v; break;
                            case "eyeFrames": _eyeFrames = v; break;
                            case "hungryFrames": _hungryFrames = v; break;
                        }
                    }
                }

                TexturesLoaded = _texWall.Id != 0 && _texMouth.Id != 0 && _texEye.Id != 0 && _texHungry.Id != 0;
                _loadedFromRepoFallback = false;
                if (TexturesLoaded)
                    Console.WriteLine($"[OK] Loaded exported vanilla Wall of Flesh PNGs from tModLoader! (Wall={_texWall.Width}x{_texWall.Height}, Mouth={_texMouth.Width}x{_texMouth.Height})");
            }
            else if (!TexturesLoaded)
            {
                // Fallback: load 100% authentic vanilla PNGs directly from repo sprite pack so Overlay NEVER shows a blank screen!
                string? repoSpritesRoot = FindRepoSpritePackDir();
                if (!string.IsNullOrEmpty(repoSpritesRoot))
                {
                    string fbWall = Path.Combine(repoSpritesRoot, "01_Boss", "Boss额外配件", "血肉墙_额外配件_肉墙本体", "完整精灵图.png");
                    string fbMouth = Path.Combine(repoSpritesRoot, "01_Boss", "血肉墙_嘴部_NPC113", "完整精灵图.png");
                    string fbEye = Path.Combine(repoSpritesRoot, "01_Boss", "血肉墙_眼睛_NPC114", "完整精灵图.png");
                    string fbHungry = Path.Combine(repoSpritesRoot, "01_Boss", "饿鬼_NPC115", "完整精灵图.png");

                    if (File.Exists(fbWall) && File.Exists(fbMouth) && File.Exists(fbEye) && File.Exists(fbHungry))
                    {
                        _texWall = LoadPointTex(fbWall);
                        _texMouth = LoadPointTex(fbMouth);
                        _texEye = LoadPointTex(fbEye);
                        _texHungry = LoadPointTex(fbHungry);
                        _wallFrames = 3;
                        _mouthFrames = 2;
                        _eyeFrames = 2;
                        _hungryFrames = 3;
                        TexturesLoaded = _texWall.Id != 0 && _texMouth.Id != 0 && _texEye.Id != 0 && _texHungry.Id != 0;
                        _loadedFromRepoFallback = TexturesLoaded;
                        if (TexturesLoaded)
                            Console.WriteLine("[OK] Loaded vanilla Wall of Flesh PNGs from local sprite pack fallback (等待 tModLoader Build+Reload 同步最新 Mod).");
                    }
                }
            }
        }

        string pLaser = Path.Combine(_sharedAssetDir, "wof_green_laser.png");
        if (!_greenLaserLoaded && File.Exists(pLaser))
        {
            _texGreenLaser = LoadPointTex(pLaser);
            _greenLaserLoaded = _texGreenLaser.Id != 0;
        }
        if (!_greenLaserLoaded)
        {
            string? repoRoot = FindRepoSpritePackDir();
            if (!string.IsNullOrEmpty(repoRoot))
            {
                string fbLaser = Path.Combine(repoRoot, "06_弹幕与特效", "02_单帧弹幕与投射物", "绿激光_Proj0020.png");
                if (File.Exists(fbLaser))
                {
                    _texGreenLaser = LoadPointTex(fbLaser);
                    _greenLaserLoaded = _texGreenLaser.Id != 0;
                }
            }
        }

        string pGun = Path.Combine(_sharedAssetDir, "wof_held_gun.png");
        if (File.Exists(pGun))
        {
            DateTime wt = File.GetLastWriteTimeUtc(pGun);
            if (!_gunTexLoaded || wt > _lastGunTexWriteUtc)
            {
                if (_gunTexLoaded) Raylib.UnloadTexture(_texHeldGun);
                _texHeldGun = LoadPointTex(pGun);
                _gunTexLoaded = _texHeldGun.Id != 0;
                _lastGunTexWriteUtc = wt;
            }
        }

        string pPlayerLive = Path.Combine(_sharedAssetDir, "wof_player_live.png");
        if (File.Exists(pPlayerLive))
        {
            DateTime wt = File.GetLastWriteTimeUtc(pPlayerLive);
            if (!_playerTexLoaded || wt > _lastPlayerTexWriteUtc)
            {
                if (_playerTexLoaded) Raylib.UnloadTexture(_texPlayerWalk);
                _texPlayerWalk = LoadPointTex(pPlayerLive);
                _playerTexLoaded = _texPlayerWalk.Id != 0;
                _lastPlayerTexWriteUtc = wt;
            }
        }
        PollLivePlayerTexture(now);
    }

    private unsafe void PollLivePlayerTexture(double now)
    {
        if (_livePlayerView == null)
        {
            if (now - _lastMmfRetryAt < 0.35) return;
            _lastMmfRetryAt = now;
            try
            {
                _livePlayerMmf = MemoryMappedFile.OpenExisting(LivePlayerMmfName, MemoryMappedFileRights.Read);
                _livePlayerView = _livePlayerMmf.CreateViewAccessor(0, LiveMmfTotalBytes, MemoryMappedFileAccess.Read);
            }
            catch
            {
                return;
            }
        }

        try
        {
            int magic = _livePlayerView.ReadInt32(0);
            int w = _livePlayerView.ReadInt32(4);
            int h = _livePlayerView.ReadInt32(8);
            if (magic != LiveMmfMagic || w != LiveFrameW || h != LiveFrameH) return;

            int seq1 = _livePlayerView.ReadInt32(12);
            if ((seq1 & 1) != 0 || seq1 == _lastLivePlayerSeq) return;

            _livePlayerView.ReadArray(LiveMmfHeaderBytes, _livePlayerPixels, 0, _livePlayerPixels.Length);
            int seq2 = _livePlayerView.ReadInt32(12);
            if (seq2 != seq1) return;

            if (!_livePlayerTexAllocated)
            {
                Raylib_cs.Image blank = Raylib.GenImageColor(LiveFrameW, LiveFrameH, new Color(0, 0, 0, 0));
                _texLivePlayer = Raylib.LoadTextureFromImage(blank);
                Raylib.UnloadImage(blank);
                if (_texLivePlayer.Id != 0)
                {
                    Raylib.SetTextureFilter(_texLivePlayer, TextureFilter.Point);
                    _livePlayerTexAllocated = true;
                }
            }

            if (_livePlayerTexAllocated)
            {
                fixed (byte* ptr = _livePlayerPixels)
                {
                    Raylib.UpdateTexture(_texLivePlayer, ptr);
                }
                _lastLivePlayerSeq = seq1;
                if (!_livePlayerHasFrame)
                {
                    _livePlayerHasFrame = true;
                    Console.WriteLine($"[OK] Connected to LIVE 60fps real Player mirror ({LiveFrameW}x{LiveFrameH} RGBA shared memory)!");
                }
            }
        }
        catch
        {
            try { _livePlayerView?.Dispose(); } catch { }
            try { _livePlayerMmf?.Dispose(); } catch { }
            _livePlayerView = null;
            _livePlayerMmf = null;
        }
    }

    private static string? FindRepoSpritePackDir()
    {
        try
        {
            var dir = new DirectoryInfo(AppContext.BaseDirectory);
            for (int depth = 0; depth < 8 && dir != null; depth++)
            {
                string cand = Path.Combine(dir.FullName, "泰拉瑞亚贴图序列帧");
                if (Directory.Exists(cand)) return cand;
                dir = dir.Parent;
            }
        }
        catch { }
        return null;
    }

    private void UnloadCoreWofTextures()
    {
        if (TexturesLoaded)
        {
            Raylib.UnloadTexture(_texWall);
            Raylib.UnloadTexture(_texMouth);
            Raylib.UnloadTexture(_texEye);
            Raylib.UnloadTexture(_texHungry);
            if (_chainTexLoaded) { Raylib.UnloadTexture(_texChain); _chainTexLoaded = false; }
            TexturesLoaded = false;
        }
    }

    private static Texture2D LoadPointTex(string path)
    {
        var tex = Raylib.LoadTexture(path);
        if (tex.Id != 0)
            Raylib.SetTextureFilter(tex, TextureFilter.Point);
        return tex;
    }

    public void StartBreakoutFromLeft(IntPtr tmlHwnd, RECT winR, RECT mon, RECT workR, Action<string, int, float, float, int> queueCmd)
    {
        if (winR.Width >= 200 && winR.Height >= 200)
        {
            _origWinRect = winR;
            _hasOrigWinRect = true;
        }

        Phase = WofPhase.EmergingAndBounce;
        _phaseTime = 0;
        _wofFrontX = -220f;
        _wofTargetX = Math.Clamp(mon.Width * 0.145f, 210f, 300f);
        _eyesLookBackward = false;
        _eyeRageGlow = 0f;
        _rooftopPlayerVisible = false;
        _ateLeftFiles = false;
        _bossHitsCount = 0;
        _autoFirewallTriggered = false;
        _tongueVisible = false;
        _bullets.Clear();
        _popups.Clear();

        for (int i = 0; i < 6; i++)
            _hungryPos[i] = new Vector2(-180f, mon.Height * _hungryYFrac[i]);

        // Note: Do NOT launch the Firewall window during Beat 1! Only prepare on [Num 8] or deploy on Beat 3 ([Num 3]).
        queueCmd("WOF_SPAWN_BREAKOUT", 0, 0f, 0f, 0);
        Console.WriteLine("[WOF Act 1/6] 血肉墙从屏幕最左侧破壁而出！请在游戏窗口内朝左开枪测试子弹撞窗框弹回！");
    }

    public void StartPlayerRooftop(RECT winR, Action<string, int, float, float, int> queueCmd, Action<float, float, int, string> spawnBurst)
    {
        if (Phase == WofPhase.Idle)
        {
            _wofFrontX = 320f;
            _wofTargetX = 360f;
        }
        if (!_hasOrigWinRect && winR.Width >= 200)
        {
            _origWinRect = winR;
            _hasOrigWinRect = true;
        }

        Phase = WofPhase.PlayerRooftopCombat;
        _phaseTime = 0;
        _rooftopPlayerVisible = true;
        _rooftopRelX = Math.Clamp(winR.Width * 0.35f, 80f, Math.Max(120f, winR.Width - 80f));
        _rooftopJumpYOffset = 36f;
        _rooftopVelXTml = 0f;
        _rooftopVelYTml = -5f;
        _rooftopJumpTicks = 0f;
        _rooftopFacing = -1;
        _rooftopMoveSpeedTml = 0f;
        _rooftopShooting = false;
        _rooftopShootHoldTimer = 0f;
        _rooftopAimAngle = MathF.PI;
        _bossHitsCount = 0;
        _autoFirewallTriggered = false;
        _eyesLookBackward = false;

        queueCmd("WOF_ENTER_ROOFTOP", 0, 0f, 0f, 0);
        spawnBurst(winR.Left + _rooftopRelX, winR.Top + 4f, 26, "glass");
        Console.WriteLine("[WOF Act 2/6] 主角跳上真实窗口顶部！按 A/D 走动、Space 跳跃，按住左键瞄准扫射肉山！");
    }

    public void StartFirewallShield(IntPtr tmlHwnd, RECT mon, RECT workR)
    {
        if (Phase == WofPhase.Idle || Phase == WofPhase.EmergingAndBounce)
        {
            _rooftopPlayerVisible = true;
            _rooftopFacing = -1;
        }

        Phase = WofPhase.FirewallShieldDeploy;
        _phaseTime = 0;
        _autoFirewallTriggered = true;
        _eyesLookBackward = false;
        // Advance WoF toward screen center (~920px on 1080p) so there is a WIDE 850px+ gap on the LEFT for dragging the Terraria window behind WoF!
        _wofTargetX = Math.Clamp(mon.Width * 0.47f, 680f, 940f);

        if (!_firewall.HasValidWindow && !_firewall.IsLaunching)
            _firewall.PrepareAsync(tmlHwnd, mon, workR);
        _firewall.BeginDeploy(mon, workR);
        Console.WriteLine("[WOF Act 3/6] 血肉墙拽出真实 Win11《Windows Defender 防火墙》窗口挡子弹！现在直接用鼠标抓住泰拉标题栏拖到肉山左边绕后！");
    }

    public void TriggerDragLeftOrWhip(IntPtr tmlHwnd, RECT winR, RECT mon, Action<string, int, float, float, int> queueCmd)
    {
        if (Phase == WofPhase.BehindBackAttack)
        {
            StartTongueWhipRight(winR, mon, queueCmd);
            return;
        }

        // If user presses Num 4 manually instead of hand-dragging the window, smoothly assist-glide the real window left behind WoF!
        if (_wofFrontX < mon.Width * 0.44f)
            _wofFrontX = Math.Clamp(mon.Width * 0.47f, 680f, 940f);
        _wofTargetX = _wofFrontX;

        _assistGlideLeft = true;
        _glideStartRect = winR;
        _glideTimer = 0f;
        Phase = WofPhase.FirewallShieldDeploy;
        Console.WriteLine("[WOF Act 4/6] 自动辅助把泰拉窗口滑到肉山左侧背后！");
    }

    private void EnterBehindBackAttack()
    {
        Phase = WofPhase.BehindBackAttack;
        _phaseTime = 0;
        _assistGlideLeft = false;
        _behindReleaseElapsed = 0;
        _rooftopFacing = 1; // Flip right to shoot Wall of Flesh's exposed back!
        Console.WriteLine("[WOF Act 4/6] 已绕到肉山背后！窗顶主角调头向右偷袭暴击 -> 1.3 秒后肉山暴怒甩回右边！");
    }

    private void StartTongueWhipRight(RECT winR, RECT mon, Action<string, int, float, float, int> queueCmd)
    {
        Phase = WofPhase.TongueWhipRight;
        _phaseTime = 0;
        _whipStartRect = winR;
        int w = winR.Width > 200 ? winR.Width : 800;
        int h = winR.Height > 200 ? winR.Height : 580;
        _whipTargetLeft = mon.Right - w - 8;
        _whipTargetTop = Math.Clamp(winR.Top, mon.Top + 140, mon.Bottom - h - 64);
        _eyesLookBackward = true;
        _eyeRageGlow = 1f;
        _didTongueSfx = false;
        _didKnockFirewall = false;
        _didWhipSlamSfx = false;
        _tongueVisible = false;
        queueCmd("WOF_TONGUE_SFX", 0, 0f, 0f, 0);
        Console.WriteLine("[WOF Act 4b/6] 肉山双眼 180° 倒转！狂卷之舌把整个真窗口狠狠甩回最右边！");
    }

    public void StartDunkAndHorizontalCrush(RECT winR, RECT mon, int ovX, int ovY)
    {
        Phase = WofPhase.DunkBackInWindow;
        _phaseTime = 0;
        _eyesLookBackward = false;
        _eyeRageGlow = 0.6f;
        _dunkBaseWinRect = winR;
        _dunkStartPos = new Vector2((winR.Left - ovX) + _rooftopRelX, (winR.Top - ovY) + _rooftopJumpYOffset);
        _dunkPlayerPos = _dunkStartPos;
        _rooftopShooting = false;
        _rooftopShootHoldTimer = 0f;
        _rooftopMoveSpeedTml = 0f;
        _rooftopVelYTml = 6f;
        _didDunkReturnCmd = false;
        _didLidSlapSfx = false;
        _rooftopPlayerVisible = true;
        Console.WriteLine("[WOF Act 5/6] 触手把窗顶主角扣篮砸回游戏窗 -> 横向挤到最小宽度后肉山直接碾过去！");
    }

    private void StartHorizontalCrush(RECT winR, RECT mon)
    {
        Phase = WofPhase.HorizontalCrushAndSweep;
        _phaseTime = 0;
        _crushBaseWinRect = winR;
        _crushStage = 1;
        _crushHit1 = false;
        _crushHit2 = false;
        _crushKilled = false;
        _crushHitMinWidth = false;
        _crushMinObservedW = winR.Width;
        _crushWindowRestored = false;
        _rooftopPlayerVisible = false;
        _tongueVisible = false;
        // Start Wall of Flesh right beside the window's left edge if far away so crush is punchy
        float winLeftOv = winR.Left - mon.Left;
        if (_wofFrontX < winLeftOv - 180f)
            _wofFrontX = winLeftOv - 140f;
    }

    public void TriggerGuideRevengeManual(Action<string, int, float, float, int> queueCmd)
    {
        Phase = WofPhase.PostSweepGuideRevenge;
        _phaseTime = 0;
        _rooftopPlayerVisible = false;
        queueCmd("WOF_GUIDE_REVENGE", 0, 0f, 0f, 0);
        Console.WriteLine("[WOF Act 6/6] 触发结局：向导反抓主角扔岩浆！");
    }

    public void TriggerNextStep(IntPtr tmlHwnd, RECT winR, RECT mon, RECT workR, int ovX, int ovY, Action<string, int, float, float, int> queueCmd, Action<float, float, int, string> spawnBurst)
    {
        switch (Phase)
        {
            case WofPhase.Idle:
                StartBreakoutFromLeft(tmlHwnd, winR, mon, workR, queueCmd);
                break;
            case WofPhase.EmergingAndBounce:
                StartPlayerRooftop(winR, queueCmd, spawnBurst);
                break;
            case WofPhase.PlayerRooftopCombat:
                StartFirewallShield(tmlHwnd, mon, workR);
                break;
            case WofPhase.FirewallShieldDeploy:
                TriggerDragLeftOrWhip(tmlHwnd, winR, mon, queueCmd);
                break;
            case WofPhase.BehindBackAttack:
                StartTongueWhipRight(winR, mon, queueCmd);
                break;
            case WofPhase.TongueWhipRight:
                StartDunkAndHorizontalCrush(winR, mon, ovX, ovY);
                break;
            case WofPhase.DunkBackInWindow:
                StartHorizontalCrush(winR, mon);
                break;
            default:
                TriggerGuideRevengeManual(queueCmd);
                break;
        }
    }

    public void HandleBorderEvent(
        BorderEventDto ev,
        Vector2 overlayPos,
        IntPtr tmlHwnd,
        RECT winR,
        RECT mon,
        RECT workR,
        Action<string, int, float, float, int> queueCmd,
        Action<float, float, int, string> spawnBurst,
        ref float shakeTime,
        ref float shakeAmp)
    {
        if (ev.Kind == "wof_guide_sacrificed")
        {
            // Seamless auto-chain: throwing the real Guide into lava automatically triggers Wall of Flesh erupting from the left edge!
            if (Phase == WofPhase.Idle)
            {
                StartBreakoutFromLeft(tmlHwnd, winR, mon, workR, queueCmd);
                shakeTime = 0.36f;
                shakeAmp = 14f;
            }
        }
        else if (ev.Kind == "wof_left_bounce")
        {
            spawnBurst(winR.Left - mon.Left + 6f, overlayPos.Y, 12, "laser");
            spawnBurst(winR.Left - mon.Left + 10f, overlayPos.Y, 10, "glass");
            shakeTime = MathF.Max(shakeTime, 0.08f);
            shakeAmp = MathF.Max(shakeAmp, 4f);
        }
        else if (ev.Kind == "wof_player_climb_out")
        {
            if (Phase == WofPhase.EmergingAndBounce)
            {
                StartPlayerRooftop(winR, queueCmd, spawnBurst);
                _rooftopRelX = Math.Clamp(overlayPos.X - (winR.Left - mon.Left), 48f, Math.Max(90f, winR.Width - 48f));
            }
        }
    }

    public void Update(
        float dt,
        double now,
        IntPtr tmlHwnd,
        IntPtr overlayHwnd,
        string origTmlTitle,
        RECT winR,
        RECT mon,
        RECT workR,
        int ovX,
        int ovY,
        int ovW,
        int ovH,
        float gameScale,
        WofDto? wofTelemetry,
        RealDesktopProps props,
        Action<string, int, float, float, int> queueCmd,
        Action<float, float, int, string> spawnBurst,
        ref float shakeTime,
        ref float shakeAmp)
    {
        _totalTime += dt;
        _phaseTime += dt;
        _lastGameScale = Math.Clamp(gameScale, 0.5f, 3.0f);
        if (wofTelemetry != null)
        {
            if (wofTelemetry.MaxRunSpeed > 0.5f) _plrMaxRunSpeed = wofTelemetry.MaxRunSpeed;
            if (wofTelemetry.AccRunSpeed > 0.5f) _plrAccRunSpeed = MathF.Max(_plrMaxRunSpeed, wofTelemetry.AccRunSpeed);
            if (wofTelemetry.RunAccel > 0.01f) _plrRunAccel = wofTelemetry.RunAccel;
            if (wofTelemetry.RunSlowdown > 0.01f) _plrRunSlowdown = wofTelemetry.RunSlowdown;
            if (wofTelemetry.JumpSpeed > 1.0f) _plrJumpSpeed = wofTelemetry.JumpSpeed;
            if (wofTelemetry.Gravity > 0.05f) _plrGravity = wofTelemetry.Gravity;
            if (wofTelemetry.SpaceGunUseTime >= 6) _spaceGunUseTime = wofTelemetry.SpaceGunUseTime;
            if (wofTelemetry.SpaceGunDamage >= 10) _spaceGunDamage = wofTelemetry.SpaceGunDamage;
            if (wofTelemetry.SpaceGunScale > 0.2f) _spaceGunScale = wofTelemetry.SpaceGunScale;
        }
        if (_muzzleFlashTimer > 0f) _muzzleFlashTimer = MathF.Max(0f, _muzzleFlashTimer - dt);
        if (_shieldFlashTimer > 0f) _shieldFlashTimer = MathF.Max(0f, _shieldFlashTimer - dt);
        if (_rooftopShootHoldTimer > 0f) _rooftopShootHoldTimer = MathF.Max(0f, _rooftopShootHoldTimer - dt);

        if (WofBreakoutMode)
            PollLivePlayerTexture(now);

        UpdatePopups(dt);

        if (Phase == WofPhase.Idle)
        {
            _prevWinLeft = winR.Left;
            _prevWinTop = winR.Top;
            return;
        }

        float winLeftOv = winR.Left - ovX;
        float winTopOv = winR.Top - ovY;
        float winRightOv = winR.Right - ovX;
        float winCenterOvX = (winLeftOv + winRightOv) * 0.5f;

        bool lmbDown = (Win32.GetAsyncKeyState(0x01) & 0x8000) != 0;
        Win32.GetCursorPos(out POINT curPt);
        bool cursorOnTitleBar = curPt.X >= winR.Left && curPt.X <= winR.Right && curPt.Y >= winR.Top - 8 && curPt.Y <= winR.Top + 42;
        bool windowMovedThisFrame = Math.Abs(winR.Left - _prevWinLeft) > 2 || Math.Abs(winR.Top - _prevWinTop) > 2;

        // 1. Update Phase state machine
        if (Phase == WofPhase.EmergingAndBounce)
        {
            float k = EaseOutCubic((float)Math.Clamp(_phaseTime / 1.35, 0.0, 1.0));
            _wofFrontX = Lerp(-240f, _wofTargetX, k);

            // Chomp any calibrated left-side real desktop files once WoF crosses them!
            if (!_ateLeftFiles && _phaseTime > 0.75)
            {
                _ateLeftFiles = true;
                for (int i = 0; i < RealDesktopProps.FileCount; i++)
                {
                    var slot = props.Config.Files[i];
                    if (slot.ScreenX - ovX <= _wofFrontX + 120f && !slot.HiddenOnDesktop && File.Exists(slot.DesktopPath))
                    {
                        props.GrabRealFileFromDesktop(i);
                        spawnBurst(slot.ScreenX - ovX, slot.ScreenY - ovY, 24, "paper");
                        spawnBurst(slot.ScreenX - ovX, slot.ScreenY - ovY, 16, "blood");
                        Console.WriteLine($"[WOF] 饿鬼触手生吞桌面文件: {slot.FileName}");
                    }
                }
            }
        }
        else if (Phase == WofPhase.PlayerRooftopCombat)
        {
            // Gently advance WoF while player hops onto the title bar & shoots
            _wofFrontX = Lerp(_wofFrontX, MathF.Min(winLeftOv - 180f, Math.Max(_wofTargetX, 380f)), dt * 1.4f);

            // Initial leap arc onto title bar
            if (_phaseTime < 0.42)
            {
                float t = (float)(_phaseTime / 0.42);
                _rooftopJumpYOffset = -MathF.Sin(t * MathF.PI) * 95f + (1f - t) * 32f;
                _rooftopVelYTml = t < 0.5f ? -6.5f : 5.5f;
                _rooftopMoveSpeedTml = 0f;
                _rooftopShooting = false;
            }
            else
            {
                if (_phaseTime - dt < 0.42)
                {
                    _rooftopJumpYOffset = 0f;
                    _rooftopVelYTml = 0f;
                    _rooftopJumpTicks = 0f;
                }
                UpdateRooftopWalkAndShoot(dt, now, winR, ovX, ovY, curPt, lmbDown && !cursorOnTitleBar && !windowMovedThisFrame, queueCmd);
            }

            if (!_autoFirewallTriggered && _bossHitsCount >= 8)
            {
                StartFirewallShield(tmlHwnd, mon, workR);
            }
        }
        else if (Phase == WofPhase.FirewallShieldDeploy)
        {
            // Slowly advance WoF to center (~47% monitor width) so user has ample room on the LEFT to drag the Terraria window behind WoF!
            _wofFrontX = Lerp(_wofFrontX, _wofTargetX, dt * 1.55f);

            // Optional 1-button assist glide left (if triggered via Num 4)
            if (_assistGlideLeft)
            {
                _glideTimer += dt;
                float t = EaseInOutCubic(Math.Clamp(_glideTimer / 0.65f, 0f, 1f));
                int targetLeft = mon.Left + 14;
                int targetTop = Math.Clamp(_glideStartRect.Top, mon.Top + 120, workR.Bottom - _glideStartRect.Height - 20);
                int nx = (int)MathF.Round(Lerp(_glideStartRect.Left, targetLeft, t));
                int ny = (int)MathF.Round(Lerp(_glideStartRect.Top, targetTop, t) - MathF.Sin(t * MathF.PI) * 75f);
                Win32.SetWindowPos(tmlHwnd, IntPtr.Zero, nx, ny, 0, 0, Win32.SWP_NOSIZE | Win32.SWP_NOZORDER | Win32.SWP_NOACTIVATE);
                if (t >= 1f)
                {
                    _assistGlideLeft = false;
                    EnterBehindBackAttack();
                }
            }
            else
            {
                // Detect REAL user mouse drag of Terraria window behind (to the LEFT of) Wall of Flesh!
                if (winCenterOvX < _wofFrontX - 45f)
                {
                    EnterBehindBackAttack();
                }
            }

            // Deploy REAL Win11 Windows Defender Firewall window right in front of Wall of Flesh!
            float deployK = EaseOutCubic((float)Math.Clamp(_phaseTime / 0.65, 0.0, 1.0));
            float fwTargetX = mon.Left + _wofFrontX + 26f;
            float fwStartX = mon.Left - _firewall.Width - 20f;
            float fwDrawX = Lerp(fwStartX, fwTargetX, deployK);
            float fwDrawY = workR.Top + Math.Max(30f, (workR.Height - _firewall.Height) * 0.5f) + MathF.Sin((float)_totalTime * 2.5f) * 8f;
            _firewall.UpdatePosition(fwDrawX, fwDrawY, dt, overlayHwnd);

            // Allow rooftop player to keep walking & shooting right into the REAL Firewall shield!
            UpdateRooftopWalkAndShoot(dt, now, winR, ovX, ovY, curPt, lmbDown && !cursorOnTitleBar && !windowMovedThisFrame, queueCmd);
        }
        else if (Phase == WofPhase.BehindBackAttack)
        {
            // Keep real Firewall window parked in front of WoF (useless now because player is behind WoF!)
            float fwX = mon.Left + _wofFrontX + 26f;
            float fwY = workR.Top + Math.Max(30f, (workR.Height - _firewall.Height) * 0.5f);
            _firewall.UpdatePosition(fwX, fwY, dt, overlayHwnd);

            _rooftopFacing = 1; // Aim RIGHT into Wall of Flesh's back!
            bool autoSneakFire = _phaseTime >= 0.12 && _phaseTime < 1.35;
            UpdateRooftopWalkAndShoot(dt, now, winR, ovX, ovY, curPt, (lmbDown && !cursorOnTitleBar) || autoSneakFire, queueCmd);

            if (!lmbDown)
                _behindReleaseElapsed += dt;

            // After 1.25s of sneaky back-shots behind WoF -> WoF snaps 180° & whips the real window back right!
            if (_behindReleaseElapsed >= 1.25 || _phaseTime >= 2.15)
            {
                StartTongueWhipRight(winR, mon, queueCmd);
            }
        }
        else if (Phase == WofPhase.TongueWhipRight)
        {
            _rooftopShooting = false;
            _rooftopShootHoldTimer = 0f;
            _rooftopMoveSpeedTml = 0f;
            _rooftopVelXTml = 0f;
            _rooftopVelYTml = _phaseTime >= 0.72 && _phaseTime < 1.48 ? -4f : 0f;
            _rooftopJumpYOffset = 0f;
            _rooftopJumpTicks = 0f;

            // Update knocking-away real Firewall window physics if launched
            _firewall.UpdatePosition(mon.Left + _wofFrontX + 26f, workR.Top + (workR.Height - _firewall.Height) * 0.5f, dt, overlayHwnd);

            if (_phaseTime < 0.38)
            {
                // 0.38s beat: Giant eyes snap 180° backward glaring at the left window!
                _eyesLookBackward = true;
                _eyeRageGlow = 1f;
                _tongueVisible = false;
            }
            else if (_phaseTime < 0.72)
            {
                // Thick pink Tongue shoots left across desktop and latches onto real Terraria window right edge!
                float k = EaseOutCubic((float)((_phaseTime - 0.38) / 0.34));
                Vector2 mouthOv = new(_wofFrontX - 40f, ovH * 0.50f);
                Vector2 attachOv = new(winRightOv - 12f, winTopOv + winR.Height * 0.45f);
                _tongueTipOv = Vector2.Lerp(mouthOv, attachOv, k);
                _tongueVisible = true;

                if (!_didTongueSfx && k >= 0.85f)
                {
                    _didTongueSfx = true;
                    spawnBurst(attachOv.X, attachOv.Y, 20, "blood");
                    shakeTime = 0.16f;
                    shakeAmp = 8f;
                }
            }
            else if (_phaseTime < 1.48)
            {
                // WHIP the entire real Win11 Terraria window flying all the way back to the right edge of the monitor!
                float k = EaseInOutCubic((float)((_phaseTime - 0.72) / 0.76));
                int nx = (int)MathF.Round(Lerp(_whipStartRect.Left, _whipTargetLeft, k));
                int ny = (int)MathF.Round(Lerp(_whipStartRect.Top, _whipTargetTop, k) - MathF.Sin(k * MathF.PI) * 140f);
                Win32.SetWindowPos(tmlHwnd, IntPtr.Zero, nx, ny, 0, 0, Win32.SWP_NOSIZE | Win32.SWP_NOZORDER | Win32.SWP_NOACTIVATE);

                _tongueVisible = k < 0.82f;
                _tongueTipOv = new Vector2(nx - ovX + _whipStartRect.Width * 0.35f, ny - ovY + _whipStartRect.Height * 0.45f);
                _eyesLookBackward = k < 0.45f;

                // Knock the real Win11 Firewall window tumbling away as the Terraria window whips past it!
                if (!_didKnockFirewall && k >= 0.42f)
                {
                    _didKnockFirewall = true;
                    _firewall.KnockAway(-780f, -360f);
                    spawnBurst(_wofFrontX + 180f, ovH * 0.5f, 32, "glass");
                    queueCmd("WOF_WINDOW_SLAM_SFX", 0, 0f, 0f, 0);
                    shakeTime = 0.22f;
                    shakeAmp = 11f;
                }
            }
            else
            {
                _tongueVisible = false;
                _eyesLookBackward = false;
                if (!_didWhipSlamSfx)
                {
                    _didWhipSlamSfx = true;
                    Win32.SetWindowPos(tmlHwnd, IntPtr.Zero, (int)_whipTargetLeft, (int)_whipTargetTop, 0, 0, Win32.SWP_NOSIZE | Win32.SWP_NOZORDER | Win32.SWP_NOACTIVATE);
                    queueCmd("WOF_WINDOW_SLAM_SFX", 0, 0f, 0f, 0);
                    spawnBurst(ovW - 14f, _whipTargetTop - ovY + _whipStartRect.Height * 0.5f, 36, "glass");
                    shakeTime = 0.28f;
                    shakeAmp = 14f;
                }

                // Auto-chain right into dunking the rooftop player back inside the window!
                if (_phaseTime >= 1.82)
                {
                    Win32.GetWindowRect(tmlHwnd, out RECT landedR);
                    StartDunkAndHorizontalCrush(landedR, mon, ovX, ovY);
                }
            }
        }
        else if (Phase == WofPhase.DunkBackInWindow)
        {
            _firewall.UpdatePosition(0f, 0f, dt, overlayHwnd); // finish knock-away if still flying

            Vector2 mouthOv = new(_wofFrontX, ovH * 0.50f);
            float winMidX = (winLeftOv + winRightOv) * 0.5f;
            Vector2 apexPos = new(winMidX, MathF.Max(70f, winTopOv - 150f));
            Vector2 dunkInsidePos = new(winMidX, winTopOv + 72f);
            Vector2 torsoOff = new(0f, -22f * _lastGameScale);

            if (_phaseTime < 0.34)
            {
                // Tongue snaps onto the rooftop player standing on the title bar
                float k = EaseOutCubic((float)(_phaseTime / 0.34));
                _tongueVisible = true;
                _tongueTipOv = Vector2.Lerp(mouthOv, _dunkStartPos + torsoOff, k);
                _dunkPlayerPos = _dunkStartPos;
            }
            else if (_phaseTime < 0.72)
            {
                // Hoist player high above the title bar!
                float k = EaseOutCubic((float)((_phaseTime - 0.34) / 0.38));
                _dunkPlayerPos = Vector2.Lerp(_dunkStartPos, apexPos, k);
                _tongueVisible = true;
                _tongueTipOv = _dunkPlayerPos + torsoOff;
            }
            else if (_phaseTime < 0.98)
            {
                // SLAM DUNK straight down through the top of the real Win11 title bar back into the game!
                float k = EaseInCubic((float)((_phaseTime - 0.72) / 0.26));
                _dunkPlayerPos = Vector2.Lerp(apexPos, dunkInsidePos, k);
                _tongueVisible = true;
                _tongueTipOv = _dunkPlayerPos + torsoOff;
            }
            else
            {
                _tongueVisible = false;
                if (!_didDunkReturnCmd)
                {
                    _didDunkReturnCmd = true;
                    _rooftopPlayerVisible = false;
                    queueCmd("WOF_DUNK_RETURN", 0, _dunkBaseWinRect.Width * 0.5f, 75f, 0);
                    spawnBurst(winMidX, winTopOv + 8f, 34, "glass");
                    shakeTime = 0.24f;
                    shakeAmp = 12f;
                }

                // Elastic window dip-and-bounce ("slapping the lid shut"!)
                float slapT = (float)Math.Clamp((_phaseTime - 0.98) / 0.28, 0.0, 1.0);
                int dipY = (int)MathF.Round(MathF.Sin(slapT * MathF.PI) * 20f);
                Win32.SetWindowPos(tmlHwnd, IntPtr.Zero, _dunkBaseWinRect.Left, _dunkBaseWinRect.Top + dipY, 0, 0, Win32.SWP_NOSIZE | Win32.SWP_NOZORDER | Win32.SWP_NOACTIVATE);

                if (!_didLidSlapSfx && slapT >= 0.4f)
                {
                    _didLidSlapSfx = true;
                    queueCmd("WOF_WINDOW_SLAM_SFX", 0, 0f, 0f, 0);
                }

                if (_phaseTime >= 1.32)
                {
                    Win32.SetWindowPos(tmlHwnd, IntPtr.Zero, _dunkBaseWinRect.Left, _dunkBaseWinRect.Top, 0, 0, Win32.SWP_NOSIZE | Win32.SWP_NOZORDER | Win32.SWP_NOACTIVATE);
                    Win32.GetWindowRect(tmlHwnd, out RECT curR);
                    StartHorizontalCrush(curR, mon);
                }
            }
        }
        else if (Phase == WofPhase.HorizontalCrushAndSweep)
        {
            _firewall.UpdatePosition(0f, 0f, dt, overlayHwnd);

            // Wall of Flesh steadily marches right!
            float marchSpeed = _crushHitMinWidth ? 560f : 275f;
            _wofFrontX += marchSpeed * dt;

            int anchorRightScreen = mon.Right - 4;
            int wofFrontScreenX = ovX + (int)MathF.Round(_wofFrontX);

            if (!_crushHitMinWidth && wofFrontScreenX >= _crushBaseWinRect.Left)
            {
                int desiredW = Math.Max(80, anchorRightScreen - wofFrontScreenX);
                int newLeft = anchorRightScreen - desiredW;
                Win32.SetWindowPos(tmlHwnd, IntPtr.Zero, newLeft, _crushBaseWinRect.Top, desiredW, _crushBaseWinRect.Height, Win32.SWP_NOZORDER | Win32.SWP_NOACTIVATE);

                Win32.GetWindowRect(tmlHwnd, out RECT actualR);
                if (actualR.Width < _crushMinObservedW)
                    _crushMinObservedW = actualR.Width;

                float widthRatio = actualR.Width / (float)Math.Max(200, _crushBaseWinRect.Width);
                if (!_crushHit1 && widthRatio <= 0.68f)
                {
                    _crushHit1 = true;
                    _crushStage = 1;
                    Win32.SafeSetWindowText(tmlHwnd, "泰拉瑞亚：别挤了！！");
                    queueCmd("WOF_CRUSH_HIT_1", 0, 0f, 0f, 65);
                    spawnBurst(actualR.Left - ovX + 4f, actualR.Top - ovY + actualR.Height * 0.5f, 28, "glass");
                    shakeTime = 0.20f;
                    shakeAmp = 10f;
                }

                if (!_crushHit2 && widthRatio <= 0.44f)
                {
                    _crushHit2 = true;
                    _crushStage = 2;
                    Win32.SafeSetWindowText(tmlHwnd, "要扁了！！");
                    queueCmd("WOF_CRUSH_HIT_2", 0, 0f, 0f, 120);
                    spawnBurst(actualR.Left - ovX + 4f, actualR.Top - ovY + actualR.Height * 0.5f, 34, "blood");
                    shakeTime = 0.25f;
                    shakeAmp = 14f;
                }

                // Detect Windows native minimum width (no forcing to 0!) -> kill player & let Wall of Flesh sweep straight through!
                bool osClampedMinWidth = (desiredW <= actualR.Width - 22) || actualR.Width <= 210;
                if (osClampedMinWidth)
                {
                    _crushHitMinWidth = true;
                    _crushStage = 3;
                    if (!_crushKilled)
                    {
                        _crushKilled = true;
                        queueCmd("WOF_CRUSH_KILL", 0, 0f, 0f, 9999);
                        spawnBurst(actualR.Left - ovX + actualR.Width * 0.5f, actualR.Top - ovY + actualR.Height * 0.5f, 80, "blood");
                        spawnBurst(actualR.Left - ovX + actualR.Width * 0.5f, actualR.Top - ovY + actualR.Height * 0.5f, 30, "glass");
                        shakeTime = 0.36f;
                        shakeAmp = 20f;
                        Console.WriteLine($"[WOF] 已挤至系统真实最小宽度 ({actualR.Width}px) -> 挤死主角，血肉墙直接碾过去离开屏幕！");
                    }
                }
            }

            // Once Wall of Flesh completely sweeps off the right edge of the monitor -> smoothly restore window for Guide Revenge!
            if (_wofFrontX > ovW + 420f)
            {
                if (!_crushWindowRestored)
                {
                    _crushWindowRestored = true;
                    RestoreTerrariaWindow(tmlHwnd, origTmlTitle);
                }
                Phase = WofPhase.PostSweepGuideRevenge;
                _phaseTime = 0;
                _postSweepElapsed = 0;
                Console.WriteLine("[WOF Act 6/6] 血肉墙已离开屏幕并恢复窗口！主角 1 秒后复活撞见向导复仇！");
            }
        }
        else if (Phase == WofPhase.PostSweepGuideRevenge)
        {
            _postSweepElapsed += dt;
            if (_postSweepElapsed > 12.0)
            {
                Phase = WofPhase.Idle;
            }
        }

        // 2. Update bullets (hit detection against REAL Firewall window & Wall of Flesh!)
        UpdateDesktopBullets(dt, ovX, ovY, ovW, ovH, queueCmd, spawnBurst);

        // 3. Update Hungry tentacles positions (2 tentacles grip the REAL Firewall window when deployed!)
        UpdateHungryTentacles(dt, ovX, ovY, ovH);

        _prevWinLeft = winR.Left;
        _prevWinTop = winR.Top;
        _prevLmbDown = lmbDown;
    }

    private static float WrapAngle(float a)
    {
        while (a > MathF.PI) a -= MathF.PI * 2f;
        while (a < -MathF.PI) a += MathF.PI * 2f;
        return a;
    }

    private Vector2 ComputeSpaceGunMuzzlePos(Vector2 footPos, int facing, float aimAngle, float pScale)
    {
        // Verified exact match to Main.DrawPlayerItemPos(1f, ItemID.SpaceGun) = (4f, 14f) & PlayerDrawLayers.DrawPlayer_27_HeldItem
        // and scanned opaque nozzle pixels of 太空枪_Item0127.png (36x24, nozzle at x=35.5, y=9.5 -> -2.5px above center)!
        Vector2 gunPivot = new(footPos.X - facing * 2f * pScale, footPos.Y - 19f * pScale);
        Vector2 aimDir = new(MathF.Cos(aimAngle), MathF.Sin(aimAngle));
        Vector2 gunUp = facing >= 0 ? new Vector2(aimDir.Y, -aimDir.X) : new Vector2(-aimDir.Y, aimDir.X);
        float s = _spaceGunScale * pScale;
        return gunPivot + aimDir * (39.5f * s) + gunUp * (2.5f * s);
    }

    private void UpdateRooftopWalkAndShoot(
        float dt,
        double now,
        RECT winR,
        int ovX,
        int ovY,
        POINT curPt,
        bool wantShoot,
        Action<string, int, float, float, int> queueCmd)
    {
        bool leftDown = (Win32.GetAsyncKeyState(0x41) & 0x8000) != 0 || (Win32.GetAsyncKeyState(0x25) & 0x8000) != 0;  // A / Left
        bool rightDown = (Win32.GetAsyncKeyState(0x44) & 0x8000) != 0 || (Win32.GetAsyncKeyState(0x27) & 0x8000) != 0; // D / Right
        bool jumpDown = (Win32.GetAsyncKeyState(0x20) & 0x8000) != 0 || (Win32.GetAsyncKeyState(0x57) & 0x8000) != 0 || (Win32.GetAsyncKeyState(0x26) & 0x8000) != 0; // Space / W / Up
        bool jumpPressed = jumpDown && !_prevJumpDown;
        _prevJumpDown = jumpDown;

        // 1. 100% authentic vanilla Terraria Player.HorizontalMovement() speed, boots acceleration & slowdown!
        float tickDt = dt * 60f;
        float maxRun = _plrMaxRunSpeed;
        float accRun = _plrAccRunSpeed;
        float runAccel = _plrRunAccel;
        float runSlow = _plrRunSlowdown;

        if (leftDown && !rightDown)
        {
            if (_rooftopVelXTml > -maxRun)
            {
                if (_rooftopVelXTml > runSlow) _rooftopVelXTml -= runSlow * tickDt;
                _rooftopVelXTml -= runAccel * tickDt;
            }
            else if (_rooftopVelXTml > -accRun)
            {
                _rooftopVelXTml -= runAccel * 0.25f * tickDt;
                if (_rooftopVelXTml < -accRun) _rooftopVelXTml = -accRun;
            }
        }
        else if (rightDown && !leftDown)
        {
            if (_rooftopVelXTml < maxRun)
            {
                if (_rooftopVelXTml < -runSlow) _rooftopVelXTml += runSlow * tickDt;
                _rooftopVelXTml += runAccel * tickDt;
            }
            else if (_rooftopVelXTml < accRun)
            {
                _rooftopVelXTml += runAccel * 0.25f * tickDt;
                if (_rooftopVelXTml > accRun) _rooftopVelXTml = accRun;
            }
        }
        else
        {
            if (_rooftopVelXTml > runSlow * tickDt)
                _rooftopVelXTml -= runSlow * tickDt;
            else if (_rooftopVelXTml < -runSlow * tickDt)
                _rooftopVelXTml += runSlow * tickDt;
            else
                _rooftopVelXTml = 0f;
        }

        float prevRelX = _rooftopRelX;
        float minRelX = 16f * _lastGameScale;
        float maxRelX = MathF.Max(minRelX + 16f, winR.Width - 16f * _lastGameScale);
        _rooftopRelX = Math.Clamp(_rooftopRelX + _rooftopVelXTml * tickDt * _lastGameScale, minRelX, maxRelX);
        if (MathF.Abs(_rooftopRelX - prevRelX) < 0.01f && ((leftDown && _rooftopRelX <= minRelX + 0.5f) || (rightDown && _rooftopRelX >= maxRelX - 0.5f)))
            _rooftopVelXTml = 0f;
        _rooftopMoveSpeedTml = MathF.Abs(_rooftopVelXTml);

        // 2. 100% authentic vanilla Terraria Player.JumpMovement() variable-height jump & gravity!
        bool grounded = _rooftopJumpYOffset >= -0.5f && _rooftopVelYTml >= 0f;
        if (jumpPressed && grounded)
        {
            _rooftopJumpTicks = 15f;
            _rooftopVelYTml = -_plrJumpSpeed;
        }
        else if (jumpDown && _rooftopJumpTicks > 0f)
        {
            _rooftopVelYTml = -_plrJumpSpeed;
            _rooftopJumpTicks = MathF.Max(0f, _rooftopJumpTicks - tickDt);
        }
        else
        {
            _rooftopJumpTicks = 0f;
            if (!grounded || _rooftopVelYTml < 0f)
            {
                _rooftopVelYTml = MathF.Min(10f, _rooftopVelYTml + _plrGravity * tickDt);
            }
        }

        if (_rooftopJumpYOffset < 0f || _rooftopVelYTml < 0f)
        {
            _rooftopJumpYOffset += _rooftopVelYTml * tickDt * _lastGameScale;
            if (_rooftopJumpYOffset >= 0f)
            {
                _rooftopJumpYOffset = 0f;
                _rooftopVelYTml = 0f;
                _rooftopJumpTicks = 0f;
            }
        }

        float winLeftOv = winR.Left - ovX;
        float winTopOv = winR.Top - ovY;
        Vector2 footPos = new(winLeftOv + _rooftopRelX, winTopOv + _rooftopJumpYOffset);
        float pivotY = footPos.Y - 19f * _lastGameScale;

        if (Phase == WofPhase.BehindBackAttack)
        {
            _rooftopFacing = 1;
            _rooftopAimAngle = 0f;
        }
        else if (wantShoot)
        {
            float curOvX = curPt.X - ovX;
            float curOvY = curPt.Y - ovY;
            float dx = curOvX - footPos.X;
            float dy = curOvY - pivotY;
            if (MathF.Abs(dx) > 4f || MathF.Abs(dy) > 4f)
            {
                _rooftopFacing = dx < 0f ? -1 : 1;
                float rawAngle = MathF.Atan2(dy, dx);
                // Match exact [-1.35, +1.35] clamp used in WofBreakoutSystem so barrel & laser are 100% co-linear!
                float aimLocal = _rooftopFacing >= 0 ? WrapAngle(rawAngle) : WrapAngle(rawAngle - MathF.PI);
                aimLocal = Math.Clamp(aimLocal, -1.35f, 1.35f);
                _rooftopAimAngle = _rooftopFacing >= 0 ? aimLocal : WrapAngle(aimLocal + MathF.PI);
            }
            else
            {
                _rooftopFacing = _wofFrontX < footPos.X ? -1 : 1;
                _rooftopAimAngle = _rooftopFacing < 0 ? MathF.PI : 0f;
            }
        }
        else if (leftDown && !rightDown)
        {
            _rooftopFacing = -1;
            _rooftopAimAngle = MathF.PI;
        }
        else if (rightDown && !leftDown)
        {
            _rooftopFacing = 1;
            _rooftopAimAngle = 0f;
        }
        else if (_rooftopShootHoldTimer <= 0f)
        {
            _rooftopFacing = _wofFrontX < footPos.X ? -1 : 1;
            _rooftopAimAngle = _rooftopFacing < 0 ? MathF.PI : 0f;
        }

        if (wantShoot)
        {
            double shotInterval = Math.Clamp(_spaceGunUseTime / 60.0, 0.14, 0.40);
            _rooftopShootHoldTimer = (float)(shotInterval + 0.05);
            if (now >= _nextShotAt)
            {
                _nextShotAt = now + shotInterval;
                _muzzleFlashTimer = 0.06f;

                Vector2 aimDir = new(MathF.Cos(_rooftopAimAngle), MathF.Sin(_rooftopAimAngle));
                Vector2 muzzlePos = ComputeSpaceGunMuzzlePos(footPos, _rooftopFacing, _rooftopAimAngle, _lastGameScale);

                _bullets.Add(new DesktopBullet
                {
                    Origin = muzzlePos,
                    Pos = muzzlePos + aimDir * (14f * _lastGameScale), // Emerges cleanly out of exact Space Gun nozzle!
                    Vel = aimDir * (1800f * _lastGameScale),           // Exact vanilla GreenLaser speed (10 * 3 * 60 px/s)
                    Life = 1.6f,
                    Bounced = false
                });

                queueCmd("WOF_ROOFTOP_SHOT_SFX", 0, 0f, 0f, 0);
            }
        }

        _rooftopShooting = _rooftopShootHoldTimer > 0f;
    }

    private void UpdateDesktopBullets(
        float dt,
        int ovX,
        int ovY,
        int ovW,
        int ovH,
        Action<string, int, float, float, int> queueCmd,
        Action<float, float, int, string> spawnBurst)
    {
        bool shieldActive = _firewall.IsActiveOnScreen && Phase == WofPhase.FirewallShieldDeploy;
        RECT fwRect = shieldActive ? _firewall.CurrentScreenRect : default;
        float fwLeftOv = fwRect.Left - ovX;
        float fwTopOv = fwRect.Top - ovY;
        float fwRightOv = fwRect.Right - ovX;
        float fwBottomOv = fwRect.Bottom - ovY;

        for (int i = _bullets.Count - 1; i >= 0; i--)
        {
            var b = _bullets[i];
            b.Pos += b.Vel * dt;
            b.Life -= dt;

            // 1. Check collision against the REAL Win11 Windows Defender Firewall window!
            if (shieldActive && !b.Bounced
                && b.Pos.X >= fwLeftOv - 8f && b.Pos.X <= fwRightOv + 10f
                && b.Pos.Y >= fwTopOv - 8f && b.Pos.Y <= fwBottomOv + 8f)
            {
                b.Bounced = true;
                b.Pos.X = fwRightOv + 10f;
                b.Origin = b.Pos;
                b.Vel.X = MathF.Abs(b.Vel.X) * 0.65f;
                b.Vel.Y = ((float)_rng.NextDouble() - 0.5f) * 850f - 180f;
                b.Life = MathF.Min(b.Life, 0.35f);
                _bullets[i] = b;

                _firewall.OnBulletBlocked();
                _shieldFlashTimer = 0.14f;
                _shieldFlashPos = b.Pos;
                spawnBurst(b.Pos.X, b.Pos.Y, 9, "laser");
                spawnBurst(b.Pos.X, b.Pos.Y, 7, "glass");
                queueCmd("WOF_SHIELD_CLANG_SFX", 0, 0f, 0f, 0);
                continue;
            }

            // 2. Check hit against Wall of Flesh (single vertical column: front when shooting left, back when behind WoF!)
            float wofBackX = _wofFrontX - 230f;
            bool hitWall = !b.Bounced && b.Pos.X >= wofBackX && b.Pos.X <= _wofFrontX + 24f && b.Pos.Y >= 0 && b.Pos.Y <= ovH;
            if (hitWall)
            {
                _bullets.RemoveAt(i);
                _bossHitsCount++;
                bool crit = Phase == WofPhase.BehindBackAttack || _rng.Next(4) == 0;
                int baseDmg = Math.Max(12, _spaceGunDamage);
                int varied = (int)MathF.Round(baseDmg * (0.85f + (float)_rng.NextDouble() * 0.30f));
                int dmg = crit ? varied * 2 : varied;

                spawnBurst(b.Pos.X, b.Pos.Y, crit ? 12 : 8, "blood");
                spawnBurst(b.Pos.X, b.Pos.Y, crit ? 10 : 6, "laser");
                _popups.Add(new DamagePopup
                {
                    Pos = b.Pos + new Vector2(((float)_rng.NextDouble() - 0.5f) * 24f, -14f),
                    Vel = new Vector2(((float)_rng.NextDouble() - 0.5f) * 45f, -110f),
                    Text = crit ? $"{dmg}!" : $"{dmg}",
                    Color = crit ? new Color(255, 220, 60, 255) : new Color(255, 115, 55, 255),
                    Life = 0.72f,
                    MaxLife = 0.72f,
                    FontSize = crit ? 34 : 26
                });
                queueCmd("WOF_BOSS_HIT", 0, 0f, 0f, dmg);
                continue;
            }

            if (b.Life <= 0f || b.Pos.X < -80f || b.Pos.X > ovW + 80f || b.Pos.Y < -80f || b.Pos.Y > ovH + 80f)
            {
                _bullets.RemoveAt(i);
                continue;
            }

            _bullets[i] = b;
        }
    }

    private void UpdateHungryTentacles(float dt, int ovX, int ovY, int ovH)
    {
        bool holdingFirewall = _firewall.IsActiveOnScreen && Phase == WofPhase.FirewallShieldDeploy;
        RECT fwRect = holdingFirewall ? _firewall.CurrentScreenRect : default;

        for (int i = 0; i < 6; i++)
        {
            float baseY = ovH * _hungryYFrac[i];
            Vector2 desired;
            if (holdingFirewall && (i == 2 || i == 3))
            {
                // Tentacles 2 & 3 physically grip the upper-left & lower-left borders of the REAL Firewall window!
                float gripX = (fwRect.Left - ovX) + 12f;
                float gripY = i == 2 ? (fwRect.Top - ovY + 68f) : (fwRect.Bottom - ovY - 68f);
                desired = new Vector2(gripX, gripY);
            }
            else
            {
                float reach = 75f + MathF.Sin((float)_totalTime * 3.2f + _hungryPhase[i]) * 38f;
                float bobY = MathF.Cos((float)_totalTime * 2.4f + _hungryPhase[i]) * 26f;
                desired = new Vector2(_wofFrontX + reach, baseY + bobY);
            }

            _hungryPos[i] = Vector2.Lerp(_hungryPos[i], desired, Math.Clamp(dt * 12f, 0f, 1f));
        }
    }

    private void UpdatePopups(float dt)
    {
        for (int i = _popups.Count - 1; i >= 0; i--)
        {
            var p = _popups[i];
            p.Pos += p.Vel * dt;
            p.Vel.Y += 160f * dt;
            p.Life -= dt;
            if (p.Life <= 0f)
                _popups.RemoveAt(i);
            else
                _popups[i] = p;
        }
    }

    public void Render(RECT winR, int ovX, int ovY, int ovW, int ovH, float gameScale)
    {
        if (Phase == WofPhase.Idle || Phase == WofPhase.PostSweepGuideRevenge || !TexturesLoaded)
            return;

        float pScale = Math.Clamp(gameScale, 0.5f, 3.0f);
        float winLeftOv = winR.Left - ovX;
        float winTopOv = winR.Top - ovY;

        // 1. Thick pink Tongue (when whipping real Terraria window OR dunking player back inside!)
        if (_tongueVisible)
        {
            Vector2 mouthAnchor = new(_wofFrontX - 24f, ovH * 0.50f);
            DrawChainRope(_texChain, mouthAnchor, _tongueTipOv, 2.25f, new Color(255, 130, 175, 255));
            Raylib.DrawCircleV(_tongueTipOv, 16f, new Color(235, 78, 125, 255));
            Raylib.DrawCircleLines((int)_tongueTipOv.X, (int)_tongueTipOv.Y, 16f, new Color(120, 20, 48, 255));
        }

        // 2. Full-height 1080p Wall of Flesh body tiled cleanly top-to-bottom from monitor top (0) to monitor bottom (ovH)!
        DrawFullHeightWallBody(ovH);

        // 3. Hungry chains + chomping Hungry heads (drawn ON TOP of the real Firewall window border!)
        int hungryFrame = ((int)(_totalTime * 10.0)) % Math.Max(1, _hungryFrames);
        float hfh = _texHungry.Height / (float)Math.Max(1, _hungryFrames);
        for (int i = 0; i < 6; i++)
        {
            Vector2 anchor = new(_wofFrontX - 38f, ovH * _hungryYFrac[i]);
            DrawChainRope(_texChain, anchor, _hungryPos[i], 1.75f, Color.White);

            Vector2 d = _hungryPos[i] - anchor;
            float rotDeg = MathF.Atan2(d.Y, d.X) * (180f / MathF.PI) + 180f;
            float hw = _texHungry.Width * 1.9f;
            float hh = hfh * 1.9f;
            var src = new Rectangle(0, hungryFrame * hfh, _texHungry.Width, hfh);
            Raylib.DrawTexturePro(_texHungry, src, new Rectangle(_hungryPos[i].X, _hungryPos[i].Y, hw, hh), new Vector2(hw * 0.5f, hh * 0.5f), rotDeg, Color.White);
        }

        // 4. Giant Wall of Flesh Mouth (center) & Top/Bottom Eyes (snap 180° backward when behind!)
        int mouthFrame = ((int)(_totalTime * 6.5)) % Math.Max(1, _mouthFrames);
        float mfh = _texMouth.Height / (float)Math.Max(1, _mouthFrames);
        float mw = _texMouth.Width * _wofScale;
        float mh = mfh * _wofScale;
        var mouthSrc = new Rectangle(0, mouthFrame * mfh, -_texMouth.Width, mfh); // Flip horizontally to face RIGHT
        Raylib.DrawTexturePro(_texMouth, mouthSrc, new Rectangle(_wofFrontX - mw * 0.25f, ovH * 0.50f, mw, mh), new Vector2(mw * 0.5f, mh * 0.5f), 0f, Color.White);

        int eyeFrame = ((int)(_totalTime * 5.0)) % Math.Max(1, _eyeFrames);
        float efh = _texEye.Height / (float)Math.Max(1, _eyeFrames);
        float ew = _texEye.Width * _wofScale;
        float eh = efh * _wofScale;
        float eyeX = _wofFrontX - ew * 0.22f;
        float[] eyeYs = { ovH * 0.24f, ovH * 0.76f };
        Vector2 lookTarget = _eyesLookBackward
            ? new Vector2(winLeftOv + winR.Width * 0.5f, winTopOv + winR.Height * 0.4f)
            : new Vector2(winLeftOv + _rooftopRelX, winTopOv);

        Color eyeTint = _eyeRageGlow > 0.1f
            ? new Color((byte)255, (byte)Lerp(255f, 120f, _eyeRageGlow), (byte)Lerp(255f, 120f, _eyeRageGlow), (byte)255)
            : Color.White;

        foreach (float ey in eyeYs)
        {
            float angRad = MathF.Atan2(lookTarget.Y - ey, lookTarget.X - eyeX);
            // Vanilla WallofFleshEye texture faces LEFT natively -> add 180 deg so pupil tracks lookTarget accurately!
            float rotDeg = angRad * (180f / MathF.PI) + 180f;
            var eyeSrc = new Rectangle(0, eyeFrame * efh, _texEye.Width, efh);
            Raylib.DrawTexturePro(_texEye, eyeSrc, new Rectangle(eyeX, ey, ew, eh), new Vector2(ew * 0.5f, eh * 0.5f), rotDeg, eyeTint);
        }

        // 5. Real Firewall window bullet-deflect spark ripple + live intercept counter badge right beside the real window!
        if (_firewall.IsActiveOnScreen && Phase == WofPhase.FirewallShieldDeploy)
        {
            RECT fwR = _firewall.CurrentScreenRect;
            float rx = fwR.Right - ovX;
            float ty = fwR.Top - ovY;

            if (_shieldFlashTimer > 0f)
            {
                float r = 24f + (0.14f - _shieldFlashTimer) * 260f;
                byte a = (byte)Math.Clamp(_shieldFlashTimer / 0.14f * 230f, 0f, 255f);
                Raylib.DrawCircleLines((int)_shieldFlashPos.X, (int)_shieldFlashPos.Y, r, new Color((byte)60, (byte)185, (byte)255, a));
                Raylib.DrawCircleV(_shieldFlashPos, 10f, new Color((byte)180, (byte)240, (byte)255, a));
            }

            if (_firewall.InterceptCount > 0)
            {
                string badge = $"BLOCKED x{_firewall.InterceptCount}";
                int bx = (int)Math.Clamp(rx - 190f, 10f, ovW - 220f);
                int by = (int)Math.Max(12f, ty - 42f);
                Raylib.DrawRectangle(bx, by, 210, 36, new Color(0, 103, 192, 235));
                Raylib.DrawRectangleLinesEx(new Rectangle(bx, by, 210, 36), 2f, new Color(140, 225, 255, 255));
                Raylib.DrawText(badge, bx + 14, by + 6, 24, Color.White);
            }
        }

        // 6. Rooftop Player (100% live real in-game character mirror at exact 1:1 game scale, boots flush on winTop!)
        if (_rooftopPlayerVisible)
        {
            Vector2 footPos = Phase == WofPhase.DunkBackInWindow
                ? _dunkPlayerPos
                : new Vector2(winLeftOv + _rooftopRelX, winTopOv + _rooftopJumpYOffset);
            DrawRooftopPlayer(footPos, pScale);
        }

        // 7. Authentic vanilla Space Gun Green Laser beams (ProjectileID.GreenLaser, scale 1.4x) clipped cleanly at muzzle!
        foreach (var b in _bullets)
        {
            Vector2 dir = b.Vel.LengthSquared() > 1f ? Vector2.Normalize(b.Vel) : new Vector2(-1, 0);
            float fullBeamLen = 42f * 1.4f * pScale;
            float distFromOrigin = Vector2.Distance(b.Pos, b.Origin);
            float visLen = MathF.Min(fullBeamLen, MathF.Max(6f * pScale, distFromOrigin));
            float frac = Math.Clamp(visLen / fullBeamLen, 0.08f, 1f);
            Vector2 tail = b.Pos - dir * visLen;

            // Soft neon-green laser halo behind the crisp vanilla 2x42 GreenLaser sprite
            Color glowCol = b.Bounced ? new Color(110, 255, 210, 120) : new Color(65, 255, 65, 115);
            Raylib.DrawLineEx(tail, b.Pos, 8.0f * pScale, glowCol);

            if (_greenLaserLoaded)
            {
                float lw = _texGreenLaser.Width * 1.4f * pScale;
                // Vanilla Proj_20 has bright yellow-lime tip at top (Y=0) and fades toward bottom (Y=42) -> rotate by atan2 + 90 deg!
                float rotDeg = MathF.Atan2(dir.Y, dir.X) * (180f / MathF.PI) + 90f;
                var src = new Rectangle(0, 0, _texGreenLaser.Width, _texGreenLaser.Height * frac);
                var dst = new Rectangle(b.Pos.X, b.Pos.Y, lw, visLen);
                var origin = new Vector2(lw * 0.5f, 0f); // Tip anchored at b.Pos, tail clipped strictly at b.Origin!
                Color tint = b.Bounced ? new Color(180, 255, 235, 255) : Color.White;
                Raylib.DrawTexturePro(_texGreenLaser, src, dst, origin, rotDeg, tint);
            }
            else
            {
                Raylib.DrawLineEx(tail, b.Pos, 3.5f * pScale, new Color(95, 255, 65, 255));
                Raylib.DrawLineEx(b.Pos - dir * (visLen * 0.35f), b.Pos, 2.2f * pScale, new Color(225, 255, 130, 255));
            }
        }

        // 8. Authentic Terraria floating combat damage numbers!
        foreach (var pop in _popups)
        {
            byte a = (byte)Math.Clamp((pop.Life / pop.MaxLife) * 255f, 0f, 255f);
            Color shadow = new((byte)0, (byte)0, (byte)0, a);
            Color fg = new(pop.Color.R, pop.Color.G, pop.Color.B, a);
            Raylib.DrawText(pop.Text, (int)pop.Pos.X + 2, (int)pop.Pos.Y + 2, pop.FontSize, shadow);
            Raylib.DrawText(pop.Text, (int)pop.Pos.X, (int)pop.Pos.Y, pop.FontSize, fg);
        }
    }

    private void DrawFullHeightWallBody(int ovH)
    {
        int wFrame = ((int)(_totalTime * 6.0)) % Math.Max(1, _wallFrames);
        float wfh = _texWall.Height / (float)Math.Max(1, _wallFrames);
        float tileW = _texWall.Width * _wofScale;
        float tileH = wfh * _wofScale;

        // 100% authentic vanilla Terraria Wall of Flesh: ONE SINGLE vertical column from monitor top (0) to bottom (ovH)!
        // Flipping horizontally puts the smooth fleshy front edge on the RIGHT and the trailing red tentacles cleanly fading into transparent desktop on the LEFT.
        float frontTileLeft = _wofFrontX - tileW * 0.80f;
        for (float y = 0; y < ovH + tileH; y += tileH)
        {
            var src = new Rectangle(0, wFrame * wfh, -_texWall.Width, wfh);
            Raylib.DrawTexturePro(_texWall, src, new Rectangle(frontTileLeft, y, tileW, tileH), Vector2.Zero, 0f, Color.White);
        }
    }

    private void DrawRooftopPlayer(Vector2 footPos, float pScale)
    {
        if (_livePlayerHasFrame && _livePlayerTexAllocated)
        {
            // 100% LIVE real in-game character rendered by Terraria's own PlayerRenderer at exact 1:1 scale!
            // Includes exact armor, vanity, dyes, shield, cape, wings, boots, walk/jump frames AND native held weapon!
            float dw = LiveFrameW * pScale;
            float dh = LiveFrameH * pScale;
            var src = new Rectangle(0, 0, LiveFrameW, LiveFrameH);
            var dst = new Rectangle(footPos.X, footPos.Y, dw, dh);
            var origin = new Vector2(LiveAnchorX * pScale, LiveAnchorY * pScale);
            Raylib.DrawTexturePro(_texLivePlayer, src, dst, origin, 0f, Color.White);
        }
        else if (_playerTexLoaded)
        {
            // Crisp 160x160 static fallback only if shared memory stream hasn't connected yet
            float dw = _texPlayerWalk.Width * pScale;
            float dh = _texPlayerWalk.Height * pScale;
            var src = new Rectangle(0, 0, _rooftopFacing < 0 ? -_texPlayerWalk.Width : _texPlayerWalk.Width, _texPlayerWalk.Height);
            var dst = new Rectangle(footPos.X, footPos.Y, dw, dh);
            var origin = new Vector2(LiveAnchorX * pScale, LiveAnchorY * pScale);
            Raylib.DrawTexturePro(_texPlayerWalk, src, dst, origin, 0f, Color.White);
        }

        // Crisp neon-green Space Gun laser muzzle flash right at the exact black nozzle pixel only on fire frames
        if (_muzzleFlashTimer > 0f && Phase != WofPhase.DunkBackInWindow)
        {
            Vector2 muzzle = ComputeSpaceGunMuzzlePos(footPos, _rooftopFacing, _rooftopAimAngle, pScale);
            Raylib.DrawCircleV(muzzle, 6.5f * pScale, new Color(80, 255, 75, 215));
            Raylib.DrawCircleV(muzzle, 3.2f * pScale, new Color(230, 255, 185, 255));
        }
    }

    private static void DrawChainRope(Texture2D chainTex, Vector2 a, Vector2 b, float scale, Color tint)
    {
        Vector2 delta = b - a;
        float dist = delta.Length();
        if (dist < 4f) return;

        if (chainTex.Id == 0)
        {
            // Clean fleshy pixel-rope fallback before tML exports Chain12
            Raylib.DrawLineEx(a, b, 10f * scale * 0.5f, new Color((byte)115, (byte)22, (byte)45, (byte)255));
            Raylib.DrawLineEx(a, b, 5.5f * scale * 0.5f, new Color(tint.R, (byte)Math.Min(255, (int)tint.G), (byte)Math.Min(255, (int)tint.B), (byte)255));
            return;
        }

        Vector2 dir = delta / dist;
        float step = MathF.Max(10f, chainTex.Height * scale * 0.78f);
        float rotDeg = MathF.Atan2(dir.Y, dir.X) * (180f / MathF.PI) - 90f;
        float w = chainTex.Width * scale;
        float h = chainTex.Height * scale;
        var src = new Rectangle(0, 0, chainTex.Width, chainTex.Height);

        int count = Math.Min(90, (int)MathF.Ceiling(dist / step));
        for (int i = 0; i < count; i++)
        {
            Vector2 p = a + dir * (i * step + step * 0.5f);
            Raylib.DrawTexturePro(chainTex, src, new Rectangle(p.X, p.Y, w, h), new Vector2(w * 0.5f, h * 0.5f), rotDeg, tint);
        }
    }

    private void RestoreTerrariaWindow(IntPtr tmlHwnd, string origTmlTitle)
    {
        if (tmlHwnd == IntPtr.Zero || !Win32.IsWindow(tmlHwnd)) return;
        if (!string.IsNullOrEmpty(origTmlTitle))
            Win32.SafeSetWindowText(tmlHwnd, origTmlTitle);
        if (_hasOrigWinRect && _origWinRect.Width >= 200 && _origWinRect.Height >= 200)
        {
            Win32.SetWindowPos(tmlHwnd, IntPtr.Zero, _origWinRect.Left, _origWinRect.Top, _origWinRect.Width, _origWinRect.Height,
                Win32.SWP_NOZORDER | Win32.SWP_NOACTIVATE);
        }
    }

    public void ResetState(IntPtr tmlHwnd, string origTmlTitle, RECT mon, RECT workR, RealDesktopProps props, Action<string, int, float, float, int> queueCmd, bool despawn)
    {
        Phase = WofPhase.Idle;
        _phaseTime = 0;
        _rooftopPlayerVisible = false;
        _tongueVisible = false;
        _assistGlideLeft = false;
        _bullets.Clear();
        _popups.Clear();
        _firewall.ResetAndClose(mon, workR);
        props.RestoreAllHiddenFiles();
        RestoreTerrariaWindow(tmlHwnd, origTmlTitle);
        queueCmd(despawn ? "WOF_DESPAWN" : "WOF_RESET", 0, 0f, 0f, 0);
    }

    private static float Lerp(float a, float b, float t) => a + (b - a) * Math.Clamp(t, 0f, 1f);
    private static float EaseOutCubic(float t) { t = Math.Clamp(t, 0f, 1f); return 1f - MathF.Pow(1f - t, 3f); }
    private static float EaseInCubic(float t) { t = Math.Clamp(t, 0f, 1f); return t * t * t; }
    private static float EaseInOutCubic(float t) { t = Math.Clamp(t, 0f, 1f); return t < 0.5f ? 4f * t * t * t : 1f - MathF.Pow(-2f * t + 2f, 3f) / 2f; }

    public void Dispose()
    {
        _firewall.Dispose();
        try { _livePlayerView?.Dispose(); } catch { }
        try { _livePlayerMmf?.Dispose(); } catch { }
        _livePlayerView = null;
        _livePlayerMmf = null;
        if (_livePlayerTexAllocated) { Raylib.UnloadTexture(_texLivePlayer); _livePlayerTexAllocated = false; }
        UnloadCoreWofTextures();
        if (_greenLaserLoaded) { Raylib.UnloadTexture(_texGreenLaser); _greenLaserLoaded = false; }
        if (_gunTexLoaded) { Raylib.UnloadTexture(_texHeldGun); _gunTexLoaded = false; }
        if (_playerTexLoaded) { Raylib.UnloadTexture(_texPlayerWalk); _playerTexLoaded = false; }
    }
}
