using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Numerics;
using Microsoft.VisualBasic.FileIO;
using Raylib_cs;
using Color = Raylib_cs.Color;
using Rectangle = Raylib_cs.Rectangle;

namespace DesktopOverlay;

/// <summary>
/// Renders Eye of Cthulhu (EP02), pixel emote bubbles, dizzy halo, mouth puff,
/// spat Mana Stars, and regurgitated Hearts seamlessly across the Win11 desktop,
/// and handles global out-of-window mouse dragging + real Recycle Bin drop!
/// </summary>
internal sealed class EocOverlayController : IDisposable
{
    private readonly string _sharedAssetDir;
    private double _lastTexCheck = -10;

    private bool _eocLoaded;
    private Texture2D _texEoc;
    private int _eocFrames = 6;

    private bool _servantLoaded;
    private Texture2D _texServant;
    private int _servantFrames = 2;

    private bool _uiIconsLoaded;
    private Texture2D _texHeart;
    private Texture2D _texHeart2;
    private Texture2D _texMana;

    private bool _fxLoaded;
    private Texture2D _texBubbleRetch;
    private Texture2D _texBubbleDisgust;
    private Texture2D _texBubbleConfused;
    private Texture2D _texBubbleThinkHeart;
    private Texture2D _texBubbleThinkMana;
    private Texture2D _texDizzyRing;
    private Texture2D _texRetchPuff;

    private bool _prevMouseDown;
    private Vector2 _grabOffsetOv;
    private Vector2 _localDragPosOv;
    private float _binHoverScale = 1f;
    private int _suppressBounceTicks;
    private bool _autoRecycleSent;
    private float _hitFlashTimer;

    public bool MouseGrabbed { get; private set; }
    public bool OverRecycleBin { get; private set; }
    public bool SuppressInnerBounce => MouseGrabbed || _suppressBounceTicks > 0;
    public Vector2 TargetViewport { get; private set; }
    public Vector2 TargetVelViewport { get; private set; }
    public bool AllCoreTexturesLoaded => _eocLoaded;

    public EocOverlayController(string sharedAssetDir)
    {
        _sharedAssetDir = sharedAssetDir;
    }

    public void ResetState()
    {
        MouseGrabbed = false;
        OverRecycleBin = false;
        _binHoverScale = 1f;
        _suppressBounceTicks = 0;
        _autoRecycleSent = false;
        TargetVelViewport = Vector2.Zero;
        _hitFlashTimer = 0f;
    }

    public void TryLoadTextures(double now)
    {
        if (_eocLoaded && _servantLoaded && _uiIconsLoaded && _fxLoaded) return;
        if (now - _lastTexCheck < 0.5) return;
        _lastTexCheck = now;

        if (!_eocLoaded)
        {
            string eocPath = Path.Combine(_sharedAssetDir, "eoc.png");
            string metaPath = Path.Combine(_sharedAssetDir, "eoc_meta.txt");
            if (File.Exists(eocPath))
            {
                _texEoc = LoadPointTexture(eocPath);
                if (File.Exists(metaPath))
                {
                    foreach (string line in File.ReadAllLines(metaPath))
                    {
                        if (line.StartsWith("frames=", StringComparison.OrdinalIgnoreCase) &&
                            int.TryParse(line.Substring(7).Trim(), out int f) && f > 0)
                        {
                            _eocFrames = f;
                        }
                        else if (line.StartsWith("servantFrames=", StringComparison.OrdinalIgnoreCase) &&
                                 int.TryParse(line.Substring(14).Trim(), out int sf) && sf > 0)
                        {
                            _servantFrames = sf;
                        }
                    }
                }
                _eocLoaded = _texEoc.Id != 0;
                if (_eocLoaded)
                    Console.WriteLine($"[OK] EoC PNG loaded! {_texEoc.Width}x{_texEoc.Height} ({_eocFrames} frames)");
            }
        }

        if (!_servantLoaded)
        {
            string svPath = Path.Combine(_sharedAssetDir, "servant.png");
            if (File.Exists(svPath))
            {
                _texServant = LoadPointTexture(svPath);
                _servantLoaded = _texServant.Id != 0;
                if (_servantLoaded)
                    Console.WriteLine($"[OK] Servant PNG loaded! {_texServant.Width}x{_texServant.Height} ({_servantFrames} frames)");
            }
        }

        if (!_uiIconsLoaded)
        {
            string h1 = Path.Combine(_sharedAssetDir, "ui_heart.png");
            string h2 = Path.Combine(_sharedAssetDir, "ui_heart2.png");
            string mn = Path.Combine(_sharedAssetDir, "ui_mana.png");
            if (File.Exists(h1) && File.Exists(h2) && File.Exists(mn))
            {
                _texHeart = LoadPointTexture(h1);
                _texHeart2 = LoadPointTexture(h2);
                _texMana = LoadPointTexture(mn);
                _uiIconsLoaded = _texHeart.Id != 0 && _texHeart2.Id != 0 && _texMana.Id != 0;
            }
        }

        if (!_fxLoaded)
        {
            string br = Path.Combine(_sharedAssetDir, "bubble_retch.png");
            string bd = Path.Combine(_sharedAssetDir, "bubble_disgust.png");
            string bc = Path.Combine(_sharedAssetDir, "bubble_confused.png");
            string bt = Path.Combine(_sharedAssetDir, "bubble_think_heart.png");
            string bm = Path.Combine(_sharedAssetDir, "bubble_think_mana.png");
            string dz = Path.Combine(_sharedAssetDir, "eoc_dizzy_ring.png");
            string pf = Path.Combine(_sharedAssetDir, "eoc_retch_puff.png");
            if (File.Exists(br) && File.Exists(bd) && File.Exists(bc) && File.Exists(bt) && File.Exists(bm) && File.Exists(dz) && File.Exists(pf))
            {
                _texBubbleRetch = LoadPointTexture(br);
                _texBubbleDisgust = LoadPointTexture(bd);
                _texBubbleConfused = LoadPointTexture(bc);
                _texBubbleThinkHeart = LoadPointTexture(bt);
                _texBubbleThinkMana = LoadPointTexture(bm);
                _texDizzyRing = LoadPointTexture(dz);
                _texRetchPuff = LoadPointTexture(pf);
                _fxLoaded = _texBubbleRetch.Id != 0 && _texBubbleDisgust.Id != 0 &&
                            _texBubbleConfused.Id != 0 && _texBubbleThinkHeart.Id != 0 &&
                            _texBubbleThinkMana.Id != 0 && _texDizzyRing.Id != 0 && _texRetchPuff.Id != 0;
                if (_fxLoaded)
                    Console.WriteLine("[OK] EoC pixel emote bubbles & FX PNGs loaded!");
            }
        }
    }

    private static Texture2D LoadPointTexture(string path)
    {
        var tex = Raylib.LoadTexture(path);
        if (tex.Id != 0)
            Raylib.SetTextureFilter(tex, TextureFilter.Point);
        return tex;
    }

    /// <summary>
    /// Saves a single crisp Phase 2 Eye of Cthulhu frame as "克苏鲁之眼.png" and moves it into the
    /// REAL Windows Recycle Bin so the user can open Recycle Bin, see it inside, and empty it!
    /// </summary>
    public void SendEocPngToRealRecycleBin()
    {
        try
        {
            string eocSheetPath = Path.Combine(_sharedAssetDir, "eoc.png");
            string desktopDir = Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory);
            string targetPath = Path.Combine(desktopDir, "克苏鲁之眼.png");

            if (File.Exists(eocSheetPath))
            {
                using var sheet = new Bitmap(eocSheetPath);
                int frames = Math.Max(1, _eocFrames);
                int fh = Math.Max(1, sheet.Height / frames);
                int frameIdx = Math.Min(4, frames - 1); // Iconic open toothed Phase 2 mouth!
                using var crop = new Bitmap(sheet.Width * 2, fh * 2, System.Drawing.Imaging.PixelFormat.Format32bppArgb);
                using (var g = Graphics.FromImage(crop))
                {
                    g.InterpolationMode = InterpolationMode.NearestNeighbor;
                    g.PixelOffsetMode = PixelOffsetMode.Half;
                    g.Clear(System.Drawing.Color.Transparent);
                    g.DrawImage(
                        sheet,
                        new System.Drawing.Rectangle(0, 0, crop.Width, crop.Height),
                        new System.Drawing.Rectangle(0, frameIdx * fh, sheet.Width, fh),
                        GraphicsUnit.Pixel);
                }
                crop.Save(targetPath, ImageFormat.Png);
            }
            else
            {
                File.WriteAllBytes(targetPath, Array.Empty<byte>());
            }

            FileSystem.DeleteFile(targetPath, UIOption.OnlyErrorDialogs, RecycleOption.SendToRecycleBin);
            Console.WriteLine("[OK] Sent real 克苏鲁之眼.png into Windows Recycle Bin!");
        }
        catch (Exception ex)
        {
            Console.WriteLine($"[WARN] Could not send 克苏鲁之眼.png to Recycle Bin: {ex.Message}");
        }
    }

    public void HandleBorderEvent(
        BorderEventDto ev,
        Vector2 epOv,
        Action<float, float, int, string> spawnBurst,
        ref float shakeTime,
        ref float shakeAmp)
    {
        switch (ev.Kind)
        {
            case "eoc_phase2":
                spawnBurst(epOv.X, epOv.Y, 26, "blood");
                shakeTime = MathF.Max(shakeTime, 0.24f);
                shakeAmp = MathF.Max(shakeAmp, 9f);
                break;
            case "eoc_eat_heart":
                spawnBurst(epOv.X, epOv.Y, 18, "blood");
                break;
            case "eoc_eat_mana":
            case "eoc_spit_mana":
                spawnBurst(epOv.X, epOv.Y, 16, "glass");
                break;
            case "eoc_spit_heart":
                spawnBurst(epOv.X, epOv.Y, 14, "blood");
                break;
            case "eoc_heart_restored":
                spawnBurst(epOv.X, epOv.Y, 12, "blood");
                break;
            case "eoc_grabbed":
                _hitFlashTimer = 0.08f;
                break;
            case "eoc_border_slam":
                spawnBurst(epOv.X, epOv.Y, 28, "glass");
                spawnBurst(epOv.X, epOv.Y, 14, "blood");
                shakeTime = MathF.Max(shakeTime, 0.28f);
                shakeAmp = MathF.Max(shakeAmp, 16f);
                break;
            case "eoc_border_breach":
                spawnBurst(epOv.X, epOv.Y, 42, "glass");
                spawnBurst(epOv.X, epOv.Y, 22, "blood");
                shakeTime = MathF.Max(shakeTime, 0.42f);
                shakeAmp = MathF.Max(shakeAmp, 24f);
                break;
            case "eoc_recycled":
                spawnBurst(epOv.X, epOv.Y, 24, "paper");
                break;
            case "eoc_weapon_clang":
                spawnBurst(epOv.X, epOv.Y, 20, "glass");
                shakeTime = MathF.Max(shakeTime, 0.16f);
                shakeAmp = MathF.Max(shakeAmp, 8f);
                break;
            case "eoc_bite_title":
                spawnBurst(epOv.X, epOv.Y + 6f, 16, "paper");
                shakeTime = MathF.Max(shakeTime, 0.15f);
                shakeAmp = MathF.Max(shakeAmp, 7f);
                break;
        }
    }

    public void Update(
        bool eocMode,
        bool hasFreshTml,
        TmlToOverlayPacket? latestTml,
        Vector2 mouseOv,
        Vector2 smoothMouseVel,
        bool mouseDown,
        float dt,
        int ovX,
        int ovY,
        float clientScaleX,
        float clientScaleY,
        int recycleBinScreenX,
        int recycleBinScreenY,
        Func<float, float, Vector2> vpToOv,
        Func<float, float, Vector2> ovToVp,
        Action<string> queueCmd,
        Action<float, float, int, string> spawnBurst)
    {
        if (_hitFlashTimer > 0f) _hitFlashTimer -= dt;
        if (_suppressBounceTicks > 0) _suppressBounceTicks--;

        bool justPressed = mouseDown && !_prevMouseDown;
        bool justReleased = !mouseDown && _prevMouseDown;
        _prevMouseDown = mouseDown;

        if (!eocMode || !hasFreshTml || latestTml == null || !latestTml.InWorld || !latestTml.Eoc.Active)
        {
            if (MouseGrabbed)
            {
                MouseGrabbed = false;
                OverRecycleBin = false;
                TargetVelViewport = Vector2.Zero;
            }
            _binHoverScale = Lerp(_binHoverScale, 1f, 0.25f);
            _autoRecycleSent = false;
            return;
        }

        var eoc = latestTml.Eoc;
        float zoomX = latestTml.ZoomX > 0.1f ? latestTml.ZoomX : 1f;
        float drawScale = zoomX * clientScaleX * (eoc.Scale > 0.1f ? eoc.Scale : 1f);
        Vector2 eocOv = vpToOv(eoc.Vx, eoc.Vy);
        Vector2 binOv = new(recycleBinScreenX - ovX, recycleBinScreenY - ovY);

        // Keep TargetViewport synced to live mouse cursor while Confused so EoC stares at desktop cursor!
        if (!MouseGrabbed)
        {
            TargetViewport = ovToVp(mouseOv.X, mouseOv.Y);
        }

        bool grabbable = eoc.Phase2 || eoc.ActionState != "Vanilla";
        if (!MouseGrabbed && grabbable && justPressed && latestTml.PlayerEmptyHand)
        {
            float baseR = (eoc.ActionState == "HeartDashPass" || eoc.ActionState == "Dashing" || eoc.ActionState == "DashWindup") ? 132f : 112f;
            float hitR = baseR * MathF.Max(0.85f, drawScale);
            if (Vector2.Distance(mouseOv, eocOv) <= hitR)
            {
                MouseGrabbed = true;
                _autoRecycleSent = false;
                _grabOffsetOv = ClampVec(eocOv - mouseOv, 44f);
                _localDragPosOv = eocOv;
                TargetVelViewport = Vector2.Zero;
                TargetViewport = ovToVp(_localDragPosOv.X, _localDragPosOv.Y);
            }
        }
        else if (MouseGrabbed && mouseDown)
        {
            Vector2 targetPos = mouseOv + _grabOffsetOv;
            // Subtle reluctant struggle wiggle while dragging toward the Recycle Bin side!
            float distBinRaw = Vector2.Distance(mouseOv, binOv);
            if (distBinRaw < 480f)
            {
                Vector2 toBinDir = distBinRaw > 1f ? (binOv - mouseOv) / distBinRaw : Vector2.UnitX;
                Vector2 perp = new(-toBinDir.Y, toBinDir.X);
                float tug = MathF.Sin((float)(Environment.TickCount64 * 0.036)) * (OverRecycleBin ? 3.5f : 7.5f);
                targetPos += perp * tug;
            }
            _localDragPosOv = Vector2.Lerp(_localDragPosOv, targetPos, 0.55f);
            float distBin = MathF.Min(
                Vector2.Distance(_localDragPosOv, binOv),
                distBinRaw);
            OverRecycleBin = distBin <= 95f;
            TargetViewport = ovToVp(_localDragPosOv.X, _localDragPosOv.Y);
            TargetVelViewport = Vector2.Zero;
        }
        else if (MouseGrabbed && justReleased)
        {
            MouseGrabbed = false;
            if (OverRecycleBin)
            {
                OverRecycleBin = false;
                spawnBurst(binOv.X, binOv.Y, 28, "paper");
                SendEocPngToRealRecycleBin();
                queueCmd("EOC_RECYCLE_BIN");
                TargetVelViewport = Vector2.Zero;
            }
            else
            {
                float sx = MathF.Max(0.1f, clientScaleX);
                float sy = MathF.Max(0.1f, clientScaleY);
                Vector2 flingVp = new(smoothMouseVel.X / (60f * sx), smoothMouseVel.Y / (60f * sy));
                float maxFling = 26f;
                if (flingVp.Length() > maxFling)
                    flingVp = Vector2.Normalize(flingVp) * maxFling;
                TargetVelViewport = flingVp;

                // If flung roughly toward the real Recycle Bin, suppress inner window border bounce so it flies straight out!
                Vector2 toBin = binOv - _localDragPosOv;
                if (smoothMouseVel.Length() > 260f && toBin.LengthSquared() > 1f)
                {
                    float align = Vector2.Dot(Vector2.Normalize(smoothMouseVel), Vector2.Normalize(toBin));
                    _suppressBounceTicks = align > 0.35f ? 35 : 0;
                }
                else
                {
                    _suppressBounceTicks = 0;
                }
            }
        }
        else if (MouseGrabbed && !mouseDown)
        {
            MouseGrabbed = false;
            OverRecycleBin = false;
        }

        // Also allow tossing EoC straight into the Recycle Bin when Flung!
        if (!MouseGrabbed && !_autoRecycleSent && eoc.ActionState == "Flung")
        {
            if (Vector2.Distance(eocOv, binOv) <= 95f)
            {
                _autoRecycleSent = true;
                spawnBurst(binOv.X, binOv.Y, 28, "paper");
                SendEocPngToRealRecycleBin();
                queueCmd("EOC_RECYCLE_BIN");
            }
        }
        else if (eoc.ActionState != "Flung")
        {
            _autoRecycleSent = false;
        }

        float wantScale = (MouseGrabbed && OverRecycleBin) ? 0.72f : 1f;
        _binHoverScale = Lerp(_binHoverScale, wantScale, 0.25f);
    }

    public void Render(
        TmlToOverlayPacket latestTml,
        float clientScaleX,
        int ovX,
        int ovY,
        int recycleBinScreenX,
        int recycleBinScreenY,
        double now,
        Func<float, float, Vector2> vpToOv)
    {
        var eoc = latestTml.Eoc;
        float zoomX = latestTml.ZoomX > 0.1f ? latestTml.ZoomX : 1f;
        float drawScale = zoomX * clientScaleX * (eoc.Scale > 0.1f ? eoc.Scale : 1f);

        // (No circle ring drawn over Recycle Bin — clean raw desktop recording!)

        // 2. Mirrored EoC projectiles (spat Mana Star & regurgitated Hearts) above window border
        if (_uiIconsLoaded)
        {
            foreach (var pr in latestTml.Projectiles)
            {
                Vector2 pp = vpToOv(pr.Vx, pr.Vy);
                if (pr.Kind == "mana_star")
                {
                    float s = drawScale * (pr.Scale > 0.1f ? pr.Scale : 1.25f);
                    DrawCentered(_texMana, pp, pr.Rot, s, s, new Color(80, 200, 255, 115), 1.25f);
                    DrawCentered(_texMana, pp, pr.Rot, s, s, Color.White, 1f);
                }
                else if (pr.Kind == "heart")
                {
                    Texture2D ht = pr.Frame == 1 ? _texHeart2 : _texHeart;
                    float s = drawScale * (pr.Scale > 0.1f ? pr.Scale : 1.2f);
                    Color glow = pr.Frame == 1 ? new Color(255, 215, 60, 115) : new Color(255, 105, 180, 115);
                    DrawCentered(ht, pp, pr.Rot, s, s, glow, 1.25f);
                    DrawCentered(ht, pp, pr.Rot, s, s, Color.White, 1f);
                }
            }
        }

        // 2.5 Real vanilla Servants of Cthulhu mirrored seamlessly across window borders!
        if (_servantLoaded && latestTml.Servants.Count > 0)
        {
            int sfh = Math.Max(1, _texServant.Height / Math.Max(1, _servantFrames));
            foreach (var sv in latestTml.Servants)
            {
                Vector2 sp = vpToOv(sv.Vx, sv.Vy);
                int f = Math.Clamp(sv.Frame, 0, Math.Max(0, _servantFrames - 1));
                Rectangle sSrc = new(0, f * sfh, sv.FlipX ? -_texServant.Width : _texServant.Width, sfh);
                float ss = drawScale * (sv.Scale > 0.1f ? sv.Scale : 1f);
                float sw = _texServant.Width * ss;
                float sh = sfh * ss;
                Raylib.DrawTexturePro(_texServant, sSrc, new Rectangle(sp.X, sp.Y, sw, sh), new Vector2(sw * 0.5f, sh * 0.5f), sv.Rot * (180f / MathF.PI), Color.White);
            }
        }

        if (!eoc.Active || !_eocLoaded) return;

        // 3. Eye of Cthulhu sprite (0-latency position while dragged!)
        Vector2 eocPos = MouseGrabbed ? _localDragPosOv : vpToOv(eoc.Vx, eoc.Vy);
        int fh = Math.Max(1, _texEoc.Height / Math.Max(1, _eocFrames));
        int fIdx = Math.Clamp(eoc.Frame, 0, Math.Max(0, _eocFrames - 1));
        Rectangle src = new(0, fIdx * fh, _texEoc.Width, fh);

        float greenMix = Math.Clamp(MathF.Max(eoc.RetchProgress, eoc.GagProgress) * 0.72f, 0f, 0.75f);
        Color tint = LerpColor(Color.White, new Color(152, 248, 156, 255), greenMix);
        if (_hitFlashTimer > 0f)
            tint = new Color(255, 185, 185, 255);

        float sx = drawScale * eoc.ScaleX * _binHoverScale;
        float sy = drawScale * eoc.ScaleY * _binHoverScale;
        float w = _texEoc.Width * sx;
        float h = fh * sy;
        Raylib.DrawTexturePro(_texEoc, src, new Rectangle(eocPos.X, eocPos.Y, w, h), new Vector2(w * 0.5f, h * 0.5f), eoc.Rot * (180f / MathF.PI), tint);

        if (!_fxLoaded) return;

        // 4. Mouth-front retch / spit puff
        if (eoc.PuffFrame >= 0)
        {
            int pfH = Math.Max(1, _texRetchPuff.Height / 4);
            Rectangle pfSrc = new(0, Math.Clamp(eoc.PuffFrame, 0, 3) * pfH, _texRetchPuff.Width, pfH);
            float mouthAng = eoc.Rot + MathF.PI * 0.5f;
            Vector2 mouthPos = eocPos + new Vector2(MathF.Cos(mouthAng), MathF.Sin(mouthAng)) * (56f * drawScale);
            Color pfCol = eoc.PuffTint == "blue" ? new Color(125, 225, 255, 255) : Color.White;
            float pw = _texRetchPuff.Width * drawScale * 1.15f;
            float ph = pfH * drawScale * 1.15f;
            Raylib.DrawTexturePro(_texRetchPuff, pfSrc, new Rectangle(mouthPos.X, mouthPos.Y, pw, ph), new Vector2(pw * 0.5f, ph * 0.2f), eoc.Rot * (180f / MathF.PI), pfCol);
        }

        // 5. Spinning dizzy halo
        if (eoc.DizzyFrame >= 0)
        {
            int dzH = Math.Max(1, _texDizzyRing.Height / 6);
            Rectangle dzSrc = new(0, Math.Clamp(eoc.DizzyFrame, 0, 5) * dzH, _texDizzyRing.Width, dzH);
            Vector2 dzPos = eocPos + new Vector2(0f, -82f * drawScale);
            float dw = _texDizzyRing.Width * drawScale * 1.05f;
            float dh = dzH * drawScale * 1.05f;
            Raylib.DrawTexturePro(_texDizzyRing, dzSrc, new Rectangle(dzPos.X, dzPos.Y, dw, dh), new Vector2(dw * 0.5f, dh * 0.5f), 0f, Color.White);
        }

        // 6. Crisp pixel speech bubble ("呕" / "呸" / "❤️" / "? ?? ???") cleared well above dizzy halo
        if (eoc.BubbleKind != "none" && eoc.BubbleFrame >= 0)
        {
            Texture2D bTex = eoc.BubbleKind switch
            {
                "retch" => _texBubbleRetch,
                "disgust" => _texBubbleDisgust,
                "think_heart" => _texBubbleThinkHeart,
                "think_mana" => _texBubbleThinkMana,
                _ => _texBubbleConfused
            };
            int frames = (eoc.BubbleKind == "disgust" || eoc.BubbleKind == "think_heart" || eoc.BubbleKind == "think_mana") ? 4 : 6;
            int bh = Math.Max(1, bTex.Height / frames);
            Rectangle bSrc = new(0, Math.Clamp(eoc.BubbleFrame, 0, frames - 1) * bh, bTex.Width, bh);
            float bob = MathF.Sin((float)now * 12f) * 3f;
            float yOff = eoc.DizzyFrame >= 0 ? -116f : -88f;
            Vector2 bPos = eocPos + new Vector2(0f, yOff * drawScale + bob);
            float bw = bTex.Width * drawScale * 1.08f;
            float bhd = bh * drawScale * 1.08f;
            Raylib.DrawTexturePro(bTex, bSrc, new Rectangle(bPos.X, bPos.Y, bw, bhd), new Vector2(bw * 0.5f, bhd), 0f, Color.White);
        }
    }

    private static void DrawCentered(Texture2D tex, Vector2 pos, float rotRad, float sx, float sy, Color tint, float mul)
    {
        float w = tex.Width * sx * mul;
        float h = tex.Height * sy * mul;
        Raylib.DrawTexturePro(tex, new Rectangle(0, 0, tex.Width, tex.Height), new Rectangle(pos.X, pos.Y, w, h), new Vector2(w * 0.5f, h * 0.5f), rotRad * (180f / MathF.PI), tint);
    }

    private static float Lerp(float a, float b, float t) => a + (b - a) * Math.Clamp(t, 0f, 1f);

    private static Color LerpColor(Color a, Color b, float t)
    {
        t = Math.Clamp(t, 0f, 1f);
        return new Color(
            (byte)(a.R + (b.R - a.R) * t),
            (byte)(a.G + (b.G - a.G) * t),
            (byte)(a.B + (b.B - a.B) * t),
            (byte)(a.A + (b.A - a.A) * t));
    }

    private static Vector2 ClampVec(Vector2 v, float maxAbs) =>
        new(Math.Clamp(v.X, -maxAbs, maxAbs), Math.Clamp(v.Y, -maxAbs, maxAbs));

    public void Dispose()
    {
        if (_eocLoaded) { Raylib.UnloadTexture(_texEoc); _eocLoaded = false; }
        if (_servantLoaded) { Raylib.UnloadTexture(_texServant); _servantLoaded = false; }
        if (_uiIconsLoaded)
        {
            Raylib.UnloadTexture(_texHeart);
            Raylib.UnloadTexture(_texHeart2);
            Raylib.UnloadTexture(_texMana);
            _uiIconsLoaded = false;
        }
        if (_fxLoaded)
        {
            Raylib.UnloadTexture(_texBubbleRetch);
            Raylib.UnloadTexture(_texBubbleDisgust);
            Raylib.UnloadTexture(_texBubbleConfused);
            Raylib.UnloadTexture(_texBubbleThinkHeart);
            Raylib.UnloadTexture(_texBubbleThinkMana);
            Raylib.UnloadTexture(_texDizzyRing);
            Raylib.UnloadTexture(_texRetchPuff);
            _fxLoaded = false;
        }
    }
}
