using System;
using System.IO;
using System.IO.MemoryMappedFiles;
using Microsoft.Xna.Framework;
using Microsoft.Xna.Framework.Graphics;
using ReLogic.Content;
using Terraria;
using Terraria.Audio;
using Terraria.DataStructures;
using Terraria.GameContent;
using Terraria.ID;
using Terraria.Localization;
using Terraria.ModLoader;

namespace TerrariaChaosLab.Systems
{
    /// <summary>
    /// Episode 5 Wall of Flesh (血肉墙) Real-Desktop Breakout System:
    ///   - Exports 100% authentic vanilla Wall of Flesh PNGs (Wof tiled wall, Mouth, Eye, Hungry, Chain12, Minishark/HeldGun).
    ///   - Streams a LIVE 60fps 160x160 transparent RenderTarget2D mirror of the REAL local player (exact armor, vanity, dyes,
    ///     wings, shield, cape, boots, 14-frame walk cycle, jump pose, AND native Terraria held weapon aiming!) over zero-disk-I/O
    ///     Windows shared memory (MemoryMappedFile) so the character on the Win11 title bar is 100% identical to in-game!
    ///   - Completely hides the in-window player via BreakoutPlayer.HideDrawLayers while on the Win11 title bar (zero double player!).
    ///   - Suppresses in-window WoF body/eyes/Hungry drawing while DesktopOverlay renders the full-screen 1080p Wall of Flesh seamlessly.
    ///   - Drives real horizontal crush damage, real death/tombstone, and arms automatic Guide Revenge on respawn!
    /// </summary>
    public class WofBreakoutSystem : ModSystem
    {
        public const string LivePlayerMmfName = "TerrariaBreakout_LivePlayerFrame";
        public const int LiveFrameW = 160;
        public const int LiveFrameH = 160;
        public const int LiveAnchorX = 80;   // Exact horizontal center of player hitbox in 160x160 frame
        public const int LiveAnchorY = 128;  // Exact bottom of player's boot soles in 160x160 frame
        public const int LiveMmfMagic = 0x54504C52; // "RLPT"
        public const int LiveMmfHeaderBytes = 16;
        public const int LiveMmfTotalBytes = LiveMmfHeaderBytes + LiveFrameW * LiveFrameH * 4;

        public static bool WofAssetsExported { get; private set; }
        public static bool PlayerSpriteExported { get; private set; }
        public static bool GunSpriteExported { get; private set; }
        public static string ExportedGunName { get; private set; } = "";
        public static bool IsCapturingLivePlayer { get; private set; }

        // Synced from DesktopOverlay over UDP (cleared automatically if overlay heartbeat drops)
        public static bool WofBreakoutMode { get; private set; }
        public static bool WofOverlayOwnsDraw { get; private set; }
        public static bool WofRooftopActive { get; private set; }
        public static bool WofLeftBounceActive { get; private set; }
        public static bool WofHorizontalCrushActive { get; private set; }
        public static int WofCrushStage { get; private set; }
        public static float WofFrontVx { get; private set; }

        // Live rooftop pose inputs synced at 60Hz from DesktopOverlay
        public static int WofRooftopFacing { get; private set; } = -1;
        public static float WofRooftopMoveSpeed { get; private set; }
        public static float WofRooftopVelY { get; private set; }
        public static bool WofRooftopShooting { get; private set; }
        public static float WofRooftopAimAngle { get; private set; } = MathHelper.Pi;

        public static bool GuideSacrificedFlag { get; set; }

        private static bool _cameraLockActive;
        private static Vector2 _lockedScreenPos;
        private static bool _requestPlayerSnapshot;
        private static int _lastExportedGunType = -1;
        private static bool _savedGodmodeForCrush;
        private static bool _didSaveCrushGodmode;

        // Reusable GPU RenderTarget2D + zero-GC pixel buffer + Windows Shared Memory (MMF) for 60fps live player mirror
        private static RenderTarget2D _livePlayerRt;
        private static byte[] _livePixelBuf;
        private static MemoryMappedFile _liveMmf;
        private static MemoryMappedViewAccessor _liveMmfView;
        private static int _liveFrameSeq;
        private static int _idleCaptureCountdown;

        // Persistent vanilla Space Gun item used if player shoots on rooftop while another hotbar slot is selected
        private static Item _cachedSpaceGunItem;

        // Persistent vanilla animation state for smooth 60fps rooftop walking, jumping, wing flapping & shooting
        private static int _rooftopLegFrameY;
        private static double _rooftopLegCounter;
        private static int _rooftopUseAnimTick;
        private static int _rooftopWingFrame;
        private static int _rooftopWingCounter;

        public override void Load()
        {
            if (Main.dedServ) return;
            On_Main.DoDraw += Hook_DoDrawCapturePlayerSnapshot;
            On_PlayerDrawLayers.DrawPlayer_27_HeldItem += Hook_BrightenCapturedHeldItem;
        }

        public override void Unload()
        {
            if (!Main.dedServ)
            {
                On_Main.DoDraw -= Hook_DoDrawCapturePlayerSnapshot;
                On_PlayerDrawLayers.DrawPlayer_27_HeldItem -= Hook_BrightenCapturedHeldItem;
            }
            DisposeLiveCaptureResources();
            ClearOverlayControlFlags();
            GuideSacrificedFlag = false;
            _cameraLockActive = false;
            _requestPlayerSnapshot = false;
        }

        private static void Hook_BrightenCapturedHeldItem(On_PlayerDrawLayers.orig_DrawPlayer_27_HeldItem orig, ref PlayerDrawSet drawinfo)
        {
            int beforeCount = drawinfo.DrawDataCache?.Count ?? 0;
            orig(ref drawinfo);
            if (IsCapturingLivePlayer && drawinfo.DrawDataCache != null)
            {
                for (int i = beforeCount; i < drawinfo.DrawDataCache.Count; i++)
                {
                    DrawData dd = drawinfo.DrawDataCache[i];
                    dd.color = Color.White;
                    drawinfo.DrawDataCache[i] = dd;
                }
            }
        }

        public override void OnWorldUnload()
        {
            ClearOverlayControlFlags();
            GuideSacrificedFlag = false;
            _cameraLockActive = false;
            _requestPlayerSnapshot = false;
            PlayerSpriteExported = false;
            GunSpriteExported = false;
            _lastExportedGunType = -1;
        }

        private static void DisposeLiveCaptureResources()
        {
            try { _livePlayerRt?.Dispose(); } catch { }
            _livePlayerRt = null;
            _livePixelBuf = null;
            try { _liveMmfView?.Dispose(); } catch { }
            _liveMmfView = null;
            try { _liveMmf?.Dispose(); } catch { }
            _liveMmf = null;
        }

        public static void ClearOverlayControlFlags()
        {
            WofBreakoutMode = false;
            WofOverlayOwnsDraw = false;
            WofRooftopActive = false;
            WofLeftBounceActive = false;
            WofHorizontalCrushActive = false;
            WofCrushStage = 0;
            WofRooftopFacing = -1;
            WofRooftopMoveSpeed = 0f;
            WofRooftopVelY = 0f;
            WofRooftopShooting = false;
            WofRooftopAimAngle = MathHelper.Pi;
            _cameraLockActive = false;
            IsCapturingLivePlayer = false;
        }

        public static void SyncOverlayControl(OverlayToTmlPacket pkt)
        {
            if (pkt == null) return;

            bool prevRooftop = WofRooftopActive;
            bool prevCrush = WofHorizontalCrushActive;

            WofBreakoutMode = pkt.WofBreakoutMode;
            WofOverlayOwnsDraw = pkt.WofOverlayOwnsDraw;
            WofRooftopActive = pkt.WofRooftopActive;
            WofLeftBounceActive = pkt.WofLeftBounceActive;
            WofHorizontalCrushActive = pkt.WofHorizontalCrushActive;
            WofCrushStage = pkt.WofCrushStage;
            WofFrontVx = pkt.WofFrontVx;
            WofRooftopFacing = pkt.WofRooftopFacing >= 0 ? 1 : -1;
            WofRooftopMoveSpeed = pkt.WofRooftopMoveSpeed;
            WofRooftopVelY = pkt.WofRooftopVelY;
            WofRooftopShooting = pkt.WofRooftopShooting;
            WofRooftopAimAngle = pkt.WofRooftopAimAngle;

            if ((WofRooftopActive && !prevRooftop) || (WofHorizontalCrushActive && !prevCrush))
            {
                _lockedScreenPos = Main.screenPosition;
                _cameraLockActive = true;
            }
            else if (!WofRooftopActive && !WofHorizontalCrushActive)
            {
                _cameraLockActive = false;
            }

            if (WofBreakoutMode && !PlayerSpriteExported)
            {
                _requestPlayerSnapshot = true;
            }
        }

        public static void RequestPlayerSnapshotExport()
        {
            _requestPlayerSnapshot = true;
        }

        public static void TryExportWofVanillaTextures()
        {
            if (Main.dedServ) return;

            try
            {
                Directory.CreateDirectory(TerrariaChaosLab.SharedAssetDir);

                if (!WofAssetsExported)
                {
                    bool okWall = ExportAssetSafe(TextureAssets.Wof, "wof_wall.png");
                    bool okChain = ExportAssetSafe(TextureAssets.Chain12, "wof_chain.png");

                    Main.instance.LoadNPC(NPCID.WallofFlesh);
                    Main.instance.LoadNPC(NPCID.WallofFleshEye);
                    Main.instance.LoadNPC(NPCID.TheHungry);
                    Main.instance.LoadNPC(NPCID.TheHungryII);
                    Main.instance.LoadItem(ItemID.SpaceGun);
                    Main.instance.LoadProjectile(ProjectileID.GreenLaser);

                    bool okMouth = ExportAssetSafe(TextureAssets.Npc[NPCID.WallofFlesh], "wof_mouth.png");
                    bool okEye = ExportAssetSafe(TextureAssets.Npc[NPCID.WallofFleshEye], "wof_eye.png");
                    bool okHungry = ExportAssetSafe(TextureAssets.Npc[NPCID.TheHungry], "wof_hungry.png");
                    ExportAssetSafe(TextureAssets.Item[ItemID.SpaceGun], "wof_space_gun.png");
                    ExportAssetSafe(TextureAssets.Projectile[ProjectileID.GreenLaser], "wof_green_laser.png");

                    File.WriteAllText(
                        Path.Combine(TerrariaChaosLab.SharedAssetDir, "wof_meta.txt"),
                        $"wallFrames=3\n" +
                        $"mouthFrames={Math.Max(1, Main.npcFrameCount[NPCID.WallofFlesh])}\n" +
                        $"eyeFrames={Math.Max(1, Main.npcFrameCount[NPCID.WallofFleshEye])}\n" +
                        $"hungryFrames={Math.Max(1, Main.npcFrameCount[NPCID.TheHungry])}\n"
                    );

                    WofAssetsExported = okWall && okMouth && okEye && okHungry;
                    File.WriteAllText(
                        Path.Combine(TerrariaChaosLab.SharedAssetDir, "wof_export_status.txt"),
                        $"time={DateTime.Now:O}\nok={WofAssetsExported}\nwall={okWall} mouth={okMouth} eye={okEye} hungry={okHungry} chain={okChain}\n"
                    );
                }

                // Also export the player's currently held gun sprite whenever it changes
                Player p = Main.LocalPlayer;
                if (p != null && p.active && p.HeldItem != null && !p.HeldItem.IsAir && p.HeldItem.type != _lastExportedGunType)
                {
                    int itemType = p.HeldItem.type;
                    Main.instance.LoadItem(itemType);
                    if (ExportAssetSafe(TextureAssets.Item[itemType], "wof_held_gun.png"))
                    {
                        _lastExportedGunType = itemType;
                        GunSpriteExported = true;
                        ExportedGunName = p.HeldItem.Name ?? "";
                    }
                }
            }
            catch (Exception ex)
            {
                try
                {
                    File.WriteAllText(
                        Path.Combine(TerrariaChaosLab.SharedAssetDir, "wof_export_status.txt"),
                        $"time={DateTime.Now:O}\nerror={ex}\n"
                    );
                }
                catch { }
            }
        }

        private static bool ExportAssetSafe(Asset<Texture2D> asset, string fileName)
        {
            if (asset == null) return false;
            try
            {
                if (!asset.IsLoaded && !string.IsNullOrEmpty(asset.Name))
                    Main.Assets.Request<Texture2D>(asset.Name, AssetRequestMode.ImmediateLoad);
                asset.Wait();
                if (asset.Value == null) return false;
                SaveTexture(asset.Value, Path.Combine(TerrariaChaosLab.SharedAssetDir, fileName));
                return true;
            }
            catch
            {
                return false;
            }
        }

        private static void SaveTexture(Texture2D tex, string path)
        {
            if (tex == null) return;
            using var fs = File.Create(path);
            tex.SaveAsPng(fs, tex.Width, tex.Height);
        }

        /// <summary>
        /// Streams a LIVE 60fps 160x160 transparent RenderTarget2D mirror of the REAL local player (exact armor, vanity, dyes,
        /// wings, cape, shield, boots, 14-frame vanilla walk cycle, jump pose, AND native Terraria held weapon aiming!)
        /// into zero-disk-I/O Windows shared memory (MemoryMappedFile) right before Main.DoDraw begins!
        /// </summary>
        private void Hook_DoDrawCapturePlayerSnapshot(On_Main.orig_DoDraw orig, Main self, GameTime gameTime)
        {
            if (!Main.gameMenu && !Main.dedServ)
            {
                Player p = Main.LocalPlayer;
                if (p != null && p.active && !p.dead && Main.graphics?.GraphicsDevice != null)
                {
                    bool captureNow = false;
                    bool savePngFallback = false;

                    if (WofRooftopActive)
                    {
                        captureNow = true;
                        if (_requestPlayerSnapshot)
                        {
                            _requestPlayerSnapshot = false;
                            savePngFallback = true;
                        }
                    }
                    else if (_requestPlayerSnapshot)
                    {
                        _requestPlayerSnapshot = false;
                        captureNow = true;
                        savePngFallback = true;
                    }
                    else if (WofBreakoutMode)
                    {
                        _idleCaptureCountdown--;
                        if (_idleCaptureCountdown <= 0)
                        {
                            _idleCaptureCountdown = 12;
                            captureNow = true;
                        }
                    }

                    if (captureNow)
                    {
                        CaptureLivePlayerFrame(p, savePngFallback);
                    }
                }
            }

            orig(self, gameTime);
        }

        private static bool EnsureLiveCaptureResources(GraphicsDevice gd)
        {
            try
            {
                if (_livePlayerRt == null || _livePlayerRt.IsDisposed || _livePlayerRt.IsContentLost)
                {
                    try { _livePlayerRt?.Dispose(); } catch { }
                    _livePlayerRt = new RenderTarget2D(
                        gd,
                        LiveFrameW,
                        LiveFrameH,
                        false,
                        SurfaceFormat.Color,
                        DepthFormat.None,
                        0,
                        RenderTargetUsage.DiscardContents
                    );
                }

                if (_livePixelBuf == null || _livePixelBuf.Length != LiveFrameW * LiveFrameH * 4)
                    _livePixelBuf = new byte[LiveFrameW * LiveFrameH * 4];

                if (_liveMmf == null)
                {
                    if (!OperatingSystem.IsWindows()) return false;
                    _liveMmf = MemoryMappedFile.CreateOrOpen(LivePlayerMmfName, LiveMmfTotalBytes, MemoryMappedFileAccess.ReadWrite);
                }

                if (_liveMmfView == null)
                    _liveMmfView = _liveMmf.CreateViewAccessor(0, LiveMmfTotalBytes, MemoryMappedFileAccess.ReadWrite);

                return true;
            }
            catch
            {
                return false;
            }
        }

        // Returns the player's actual Space Gun (respecting prefix/scale/damage) or a vanilla Space Gun fallback
        public static Item GetSpaceGunItem(Player player)
        {
            if (player != null && player.active)
            {
                if (player.HeldItem != null && player.HeldItem.type == ItemID.SpaceGun)
                    return player.HeldItem;
                for (int i = 0; i < 10 && i < player.inventory.Length; i++)
                {
                    if (player.inventory[i] != null && player.inventory[i].type == ItemID.SpaceGun)
                        return player.inventory[i];
                }
            }

            if (_cachedSpaceGunItem == null || _cachedSpaceGunItem.type != ItemID.SpaceGun)
            {
                _cachedSpaceGunItem = new Item();
                _cachedSpaceGunItem.SetDefaults(ItemID.SpaceGun);
            }
            return _cachedSpaceGunItem;
        }

        private static void CaptureLivePlayerFrame(Player p, bool savePngFallback)
        {
            GraphicsDevice gd = Main.graphics?.GraphicsDevice;
            if (gd == null || Main.spriteBatch == null || Main.PlayerRenderer == null)
                return;
            if (!EnsureLiveCaptureResources(gd))
                return;

            Vector2 savedScreenPos = Main.screenPosition;
            int savedDir = p.direction;
            bool savedInvis = p.invis;
            float savedStealth = p.stealth;
            float savedGfxOffY = p.gfxOffY;
            float savedFullRot = p.fullRotation;
            Vector2 savedVel = p.velocity;
            bool savedControlJump = p.controlJump;
            Rectangle savedLegFrame = p.legFrame;
            double savedLegCounter = p.legFrameCounter;
            Rectangle savedBodyFrame = p.bodyFrame;
            double savedBodyCounter = p.bodyFrameCounter;
            int savedItemAnim = p.itemAnimation;
            int savedItemAnimMax = p.itemAnimationMax;
            float savedItemRot = p.itemRotation;
            Vector2 savedItemLoc = p.itemLocation;
            Item savedLastVisItem = p.lastVisualizedSelectedItem;
            int savedWingFrame = p.wingFrame;
            int savedWingCounter = p.wingFrameCounter;
            Player.CompositeArmData savedCompFront = p.compositeFrontArm;
            Player.CompositeArmData savedCompBack = p.compositeBackArm;
            bool savedInanimate = p.isDisplayDollOrInanimate;

            bool spriteBatchBegun = false;
            try
            {
                int facing = WofRooftopActive ? (WofRooftopFacing >= 0 ? 1 : -1) : p.direction;
                if (facing == 0) facing = -1;

                bool airborne = WofRooftopActive && MathF.Abs(WofRooftopVelY) > 0.15f;
                bool moving = WofRooftopActive && !airborne && WofRooftopMoveSpeed > 0.15f;

                p.direction = facing;
                p.invis = false;
                p.stealth = 1f;
                p.gfxOffY = 0f;
                p.fullRotation = 0f;
                p.compositeFrontArm = default;
                p.compositeBackArm = default;
                p.velocity = new Vector2(moving ? facing * WofRooftopMoveSpeed : 0f, airborne ? WofRooftopVelY : 0f);
                p.controlJump = airborne && WofRooftopVelY < 0f;
                p.legFrame = new Rectangle(0, _rooftopLegFrameY, 40, 56);
                p.legFrameCounter = _rooftopLegCounter;
                p.bodyFrame = new Rectangle(0, 0, 40, 56);

                if (airborne && p.wings > 0)
                {
                    _rooftopWingCounter++;
                    if (_rooftopWingCounter >= 5)
                    {
                        _rooftopWingCounter = 0;
                        _rooftopWingFrame = (_rooftopWingFrame + 1) % 4;
                    }
                    p.wingFrame = _rooftopWingFrame;
                }
                else
                {
                    _rooftopWingFrame = 0;
                    _rooftopWingCounter = 0;
                    p.wingFrame = 0;
                }

                // Space Gun (太空枪) is locked as the EP05 weapon for rooftop shooting!
                Item held = p.HeldItem;
                if (WofRooftopActive && WofRooftopShooting)
                {
                    held = GetSpaceGunItem(p);
                    Main.instance.LoadItem(ItemID.SpaceGun);
                    p.lastVisualizedSelectedItem = held;

                    _rooftopUseAnimTick++;
                    int animMax = Math.Max(8, held.useAnimation > 0 ? held.useAnimation : 17);
                    p.itemAnimationMax = animMax;
                    p.itemAnimation = animMax - (_rooftopUseAnimTick % animMax);
                    if (p.itemAnimation <= 0) p.itemAnimation = animMax;

                    float aimLocal = facing == 1
                        ? MathHelper.WrapAngle(WofRooftopAimAngle)
                        : MathHelper.WrapAngle(WofRooftopAimAngle - MathHelper.Pi);
                    aimLocal = MathHelper.Clamp(aimLocal, -1.35f, 1.35f);
                    p.itemRotation = aimLocal;

                    Rectangle itemBox = Item.GetDrawHitbox(ItemID.SpaceGun, p);
                    // Call tModLoader 1.4.4's exact native ItemCheck_ApplyUseStyle (no -Width/2 offset!) so Space Gun sits 100% identically in the player's hand!
                    p.ItemCheck_ApplyUseStyle(0f, held, itemBox);
                }
                else
                {
                    if (held != null && !held.IsAir)
                        p.lastVisualizedSelectedItem = held;
                    _rooftopUseAnimTick = 0;
                    p.itemAnimation = 0;
                    p.itemRotation = 0f;
                }

                // Compute 100% genuine vanilla Terraria legFrame + bodyFrame + accessories without emitting walk-dust in-world!
                p.isDisplayDollOrInanimate = true;
                p.PlayerFrame();
                p.isDisplayDollOrInanimate = false;

                if (WofRooftopActive)
                {
                    _rooftopLegFrameY = p.legFrame.Y;
                    _rooftopLegCounter = p.legFrameCounter;
                }
                else
                {
                    _rooftopLegFrameY = 0;
                    _rooftopLegCounter = 0.0;
                }

                // Anchor player horizontal center at LiveAnchorX (80) and boot soles flush at LiveAnchorY (128)!
                float originX = LiveAnchorX - p.width * 0.5f;
                float originY = LiveAnchorY - p.height;
                Main.screenPosition = p.position - new Vector2(originX, originY);

                IsCapturingLivePlayer = true;

                gd.SetRenderTarget(_livePlayerRt);
                gd.Clear(Color.Transparent);

                Main.spriteBatch.Begin(
                    SpriteSortMode.Immediate,
                    BlendState.AlphaBlend,
                    SamplerState.PointClamp,
                    DepthStencilState.None,
                    RasterizerState.CullNone,
                    null,
                    Matrix.Identity
                );
                spriteBatchBegun = true;

                Main.PlayerRenderer.DrawPlayer(
                    Main.Camera,
                    p,
                    p.position,
                    0f,
                    p.fullRotationOrigin,
                    0f,
                    1f
                );

                Main.spriteBatch.End();
                spriteBatchBegun = false;
                gd.SetRenderTarget(null);

                // Read 160x160 RGBA pixels & un-premultiply semi-transparent edges for crisp straight-alpha Raylib blending
                _livePlayerRt.GetData(_livePixelBuf);
                for (int idx = 0; idx < _livePixelBuf.Length; idx += 4)
                {
                    byte a = _livePixelBuf[idx + 3];
                    if (a > 0 && a < 255)
                    {
                        float inv = 255f / a;
                        _livePixelBuf[idx + 0] = (byte)Math.Min(255, (int)(_livePixelBuf[idx + 0] * inv));
                        _livePixelBuf[idx + 1] = (byte)Math.Min(255, (int)(_livePixelBuf[idx + 1] * inv));
                        _livePixelBuf[idx + 2] = (byte)Math.Min(255, (int)(_livePixelBuf[idx + 2] * inv));
                    }
                }

                // Publish to zero-disk-I/O Windows Shared Memory with lock-free seqlock (odd seq while writing, even when complete)
                int writingSeq = ++_liveFrameSeq;
                if ((writingSeq & 1) == 0) writingSeq = ++_liveFrameSeq;
                _liveMmfView.Write(0, LiveMmfMagic);
                _liveMmfView.Write(4, LiveFrameW);
                _liveMmfView.Write(8, LiveFrameH);
                _liveMmfView.Write(12, writingSeq);
                _liveMmfView.WriteArray(LiveMmfHeaderBytes, _livePixelBuf, 0, _livePixelBuf.Length);
                int doneSeq = ++_liveFrameSeq;
                _liveMmfView.Write(12, doneSeq);

                if (savePngFallback)
                {
                    Directory.CreateDirectory(TerrariaChaosLab.SharedAssetDir);
                    string outPath = Path.Combine(TerrariaChaosLab.SharedAssetDir, "wof_player_live.png");
                    using var fs = File.Create(outPath);
                    _livePlayerRt.SaveAsPng(fs, LiveFrameW, LiveFrameH);
                }

                PlayerSpriteExported = true;
            }
            catch
            {
                if (spriteBatchBegun)
                {
                    try { Main.spriteBatch.End(); } catch { }
                }
                try { gd.SetRenderTarget(null); } catch { }
            }
            finally
            {
                IsCapturingLivePlayer = false;
                Main.screenPosition = savedScreenPos;
                p.direction = savedDir;
                p.invis = savedInvis;
                p.stealth = savedStealth;
                p.gfxOffY = savedGfxOffY;
                p.fullRotation = savedFullRot;
                p.velocity = savedVel;
                p.controlJump = savedControlJump;
                p.legFrame = savedLegFrame;
                p.legFrameCounter = savedLegCounter;
                p.bodyFrame = savedBodyFrame;
                p.bodyFrameCounter = savedBodyCounter;
                p.itemAnimation = savedItemAnim;
                p.itemAnimationMax = savedItemAnimMax;
                p.itemRotation = savedItemRot;
                p.itemLocation = savedItemLoc;
                p.lastVisualizedSelectedItem = savedLastVisItem;
                p.wingFrame = savedWingFrame;
                p.wingFrameCounter = savedWingCounter;
                p.compositeFrontArm = savedCompFront;
                p.compositeBackArm = savedCompBack;
                p.isDisplayDollOrInanimate = savedInanimate;
            }
        }

        public override void ModifyScreenPosition()
        {
            if (_cameraLockActive)
            {
                Main.screenPosition = _lockedScreenPos;
            }
        }

        public override void PostUpdateEverything()
        {
            if (Main.dedServ || Main.gameMenu) return;

            TryExportWofVanillaTextures();

            Player player = Main.LocalPlayer;
            if (player == null || !player.active) return;

            // Keep real in-window player safely stationary & suppress armor shadow/outline echoes while on the Win11 title bar!
            // (Actual visual hiding of 100% of player layers is handled cleanly by BreakoutPlayer.HideDrawLayers!)
            if (WofRooftopActive && !player.dead)
            {
                player.armorEffectDrawShadow = false;
                player.armorEffectDrawShadowSubtle = false;
                player.armorEffectDrawOutlines = false;
                player.armorEffectDrawShadowEOCShield = false;
                player.itemAnimation = 0;
                player.velocity = Vector2.Zero;
                player.fallStart = (int)(player.position.Y / 16f);
            }
            else if (WofBreakoutMode && WofLeftBounceActive && !player.dead && player.velocity.Y < -1.5f)
            {
                // Natural jump-out: jumping upward to the top glass edge of the game window automatically hops the player onto the real Win11 title bar!
                Vector2 vp = BreakoutBridgeSystem.WorldToViewport(player.Top);
                if (vp.Y <= 44f)
                {
                    _requestPlayerSnapshot = true;
                    BreakoutBridgeSystem.PushBorderEvent("wof_player_climb_out", player.Center, 1f);
                }
            }

            // Clear vanilla Horrified / The Tongue while Overlay owns WoF choreography so vanilla never auto-kills prematurely
            if (WofBreakoutMode && !player.dead)
            {
                int hIdx = player.FindBuffIndex(BuffID.Horrified);
                if (hIdx != -1) player.DelBuff(hIdx);
                int tIdx = player.FindBuffIndex(BuffID.TheTongue);
                if (tIdx != -1) player.DelBuff(tIdx);
            }
        }

        public static int FindWallOfFlesh()
        {
            if (Main.wofNPCIndex >= 0 && Main.wofNPCIndex < Main.maxNPCs
                && Main.npc[Main.wofNPCIndex].active
                && Main.npc[Main.wofNPCIndex].type == NPCID.WallofFlesh)
            {
                return Main.wofNPCIndex;
            }

            for (int i = 0; i < Main.maxNPCs; i++)
            {
                if (Main.npc[i].active && Main.npc[i].type == NPCID.WallofFlesh)
                    return i;
            }
            return -1;
        }

        public static bool IsWofPart(int npcType)
        {
            return npcType == NPCID.WallofFlesh
                || npcType == NPCID.WallofFleshEye
                || npcType == NPCID.TheHungry
                || npcType == NPCID.TheHungryII
                || npcType == NPCID.LeechHead
                || npcType == NPCID.LeechBody
                || npcType == NPCID.LeechTail;
        }

        public static void DespawnAllWofParts()
        {
            for (int i = 0; i < Main.maxNPCs; i++)
            {
                if (Main.npc[i].active && IsWofPart(Main.npc[i].type))
                    Main.npc[i].active = false;
            }
            Main.wofNPCIndex = -1;
        }

        public static bool HandleCommand(Player player, BreakoutPlayer bp, OverlayToTmlPacket pkt)
        {
            if (player == null || !player.active) return false;

            switch (pkt.Command)
            {
                case "WOF_SPAWN_BREAKOUT":
                    WofBreakoutMode = true;
                    WofOverlayOwnsDraw = true;
                    WofLeftBounceActive = true;
                    _requestPlayerSnapshot = true;
                    TryExportWofVanillaTextures();
                    // Ensure a real vanilla WoF exists (if director pressed Num 1 without throwing Guide first)
                    if (FindWallOfFlesh() == -1 && player.Center.Y > (Main.maxTilesY - 220) * 16f)
                    {
                        NPC.SpawnWOF(player.Center);
                    }
                    SoundEngine.PlaySound(SoundID.Roar with { Volume = 1.0f, Pitch = -0.20f }, player.Center);
                    SoundEngine.PlaySound(SoundID.Shatter with { Volume = 0.85f, Pitch = -0.15f }, player.Center);
                    return true;

                case "WOF_PREP_SNAPSHOT":
                    _requestPlayerSnapshot = true;
                    TryExportWofVanillaTextures();
                    return true;

                case "WOF_ENTER_ROOFTOP":
                    _requestPlayerSnapshot = true;
                    TryExportWofVanillaTextures();
                    WofRooftopActive = true;
                    WofLeftBounceActive = false;
                    _lockedScreenPos = Main.screenPosition;
                    _cameraLockActive = true;
                    SoundEngine.PlaySound(SoundID.Shatter with { Volume = 0.9f, Pitch = 0.15f }, player.Center);
                    SoundEngine.PlaySound(SoundID.Item1 with { Volume = 0.85f, Pitch = 0.35f }, player.Center);
                    for (int i = 0; i < 20; i++)
                    {
                        int d = Dust.NewDust(new Vector2(player.Center.X - 24f, Main.screenPosition.Y + 4f), 48, 12, DustID.Glass, Main.rand.NextFloat(-4f, 4f), Main.rand.NextFloat(1f, 5f), 0, default, 1.3f);
                        Main.dust[d].noGravity = false;
                    }
                    return true;

                case "WOF_ROOFTOP_SHOT_SFX":
                {
                    // 100% bit-identical vanilla Space Gun UseSound (SoundID.Item157 in Terraria 1.4.4, zero custom pitch override)!
                    Item sg = GetSpaceGunItem(player);
                    SoundEngine.PlaySound(sg.UseSound ?? SoundID.Item157, player.Center);
                    return true;
                }

                case "WOF_BOSS_HIT":
                {
                    int dmg = pkt.ThrowFileDamage > 0 ? pkt.ThrowFileDamage : 22;
                    int wofIdx = FindWallOfFlesh();
                    if (wofIdx != -1)
                    {
                        NPC wof = Main.npc[wofIdx];
                        wof.life = Math.Max(Math.Max(1, wof.lifeMax / 6), wof.life - dmg);
                    }
                    SoundEngine.PlaySound(SoundID.NPCHit1 with { Volume = 0.78f, Pitch = Main.rand.NextFloat(-0.18f, 0.08f) }, player.Center);
                    return true;
                }

                case "WOF_SHIELD_CLANG_SFX":
                    // Authentic GreenLaser wall-deflect sound (SoundID.Item10) + crisp metallic shield tint
                    SoundEngine.PlaySound(SoundID.Item10, player.Center);
                    SoundEngine.PlaySound(SoundID.NPCHit4 with { Volume = 0.45f, Pitch = Main.rand.NextFloat(0.20f, 0.40f) }, player.Center);
                    return true;

                case "WOF_TONGUE_SFX":
                    SoundEngine.PlaySound(SoundID.Roar with { Volume = 0.95f, Pitch = -0.10f }, player.Center);
                    SoundEngine.PlaySound(SoundID.Item17 with { Volume = 0.85f, Pitch = -0.25f }, player.Center);
                    return true;

                case "WOF_WINDOW_SLAM_SFX":
                    SoundEngine.PlaySound(SoundID.Item14 with { Volume = 1.0f, Pitch = -0.35f }, player.Center);
                    SoundEngine.PlaySound(SoundID.Shatter with { Volume = 0.85f, Pitch = -0.20f }, player.Center);
                    return true;

                case "WOF_DUNK_RETURN":
                {
                    WofRooftopActive = false;
                    WofLeftBounceActive = false;
                    player.invis = false;
                    // Drop the REAL player back into the top-center of the game window with dramatic downward slam!
                    float vpX = pkt.ThrowFileVx > 0f ? pkt.ThrowFileVx : Main.screenWidth * 0.5f;
                    float vpY = pkt.ThrowFileVy > 0f ? pkt.ThrowFileVy : 72f;
                    Vector2 worldDrop = BreakoutBridgeSystem.ViewportToWorld(new Vector2(vpX, vpY));
                    // Keep drop inside solid-free area around player's original X if viewport drop overlaps solid tiles
                    if (!Collision.SolidCollision(worldDrop - new Vector2(player.width * 0.5f, player.height * 0.5f), player.width, player.height))
                    {
                        player.Center = worldDrop;
                    }
                    player.velocity = new Vector2(0f, 11.5f);
                    SoundEngine.PlaySound(SoundID.Shatter with { Volume = 0.95f, Pitch = -0.15f }, player.Center);
                    SoundEngine.PlaySound(SoundID.Item14 with { Volume = 0.85f, Pitch = -0.30f }, player.Center);
                    for (int i = 0; i < 24; i++)
                    {
                        int d = Dust.NewDust(player.TopLeft, player.width, 14, DustID.Glass, Main.rand.NextFloat(-4f, 4f), Main.rand.NextFloat(1f, 5f), 0, default, 1.35f);
                        Main.dust[d].noGravity = false;
                    }
                    BreakoutBridgeSystem.DealRealDramaDamage(player, 35, 1, $"{player.name} 被血肉墙狠狠扣回游戏窗口里！", allowKill: false);
                    return true;
                }

                case "WOF_CRUSH_HIT_1":
                    if (!_didSaveCrushGodmode)
                    {
                        _savedGodmodeForCrush = player.creativeGodMode;
                        _didSaveCrushGodmode = true;
                    }
                    bp.KeepSafe = false;
                    WofHorizontalCrushActive = true;
                    WofCrushStage = 1;
                    SoundEngine.PlaySound(SoundID.Item14 with { Volume = 0.9f, Pitch = -0.30f }, player.Center);
                    BreakoutBridgeSystem.DealRealDramaDamage(player, 65, 1, $"{player.name} 被血肉墙用窗口夹伤了！", allowKill: false);
                    return true;

                case "WOF_CRUSH_HIT_2":
                    if (!_didSaveCrushGodmode)
                    {
                        _savedGodmodeForCrush = player.creativeGodMode;
                        _didSaveCrushGodmode = true;
                    }
                    bp.KeepSafe = false;
                    WofHorizontalCrushActive = true;
                    WofCrushStage = 2;
                    SoundEngine.PlaySound(SoundID.Roar with { Volume = 0.9f, Pitch = -0.15f }, player.Center);
                    SoundEngine.PlaySound(SoundID.Item14 with { Volume = 1.0f, Pitch = -0.45f }, player.Center);
                    BreakoutBridgeSystem.DealRealDramaDamage(player, 120, 1, $"{player.name} 快被血肉墙挤扁在屏幕边缘了！", allowKill: false);
                    return true;

                case "WOF_CRUSH_KILL":
                    bp.KeepSafe = false;
                    WofHorizontalCrushActive = false;
                    WofCrushStage = 0;
                    _cameraLockActive = false;
                    WofRooftopActive = false;
                    player.invis = false;
                    SoundEngine.PlaySound(SoundID.Item14 with { Volume = 1.0f, Pitch = -0.55f }, player.Center);
                    SoundEngine.PlaySound(SoundID.NPCDeath1 with { Volume = 0.95f, Pitch = -0.25f }, player.Center);
                    for (int i = 0; i < 60; i++)
                    {
                        int d = Dust.NewDust(player.position, player.width, player.height, DustID.Blood, Main.rand.NextFloat(-6f, 6f), Main.rand.NextFloat(-6f, 4f), 0, default, 1.9f);
                        Main.dust[d].noGravity = false;
                    }
                    // Arm automatic Guide Revenge right after player respawns!
                    GuideSacrificeSystem.ArmGuideRevengeOnRespawn();
                    // Clear vanilla WoF cleanly as player dies (matches vanilla behavior so Guide can respawn immediately!)
                    DespawnAllWofParts();
                    BreakoutBridgeSystem.DealRealDramaDamage(player, 9999, 1, $"{player.name} 被血肉墙在屏幕边缘活活挤死了！", allowKill: true);
                    if (player.dead)
                        player.respawnTimer = 75; // Snappy 1.25s respawn right into Guide Revenge!
                    return true;

                case "WOF_GUIDE_REVENGE":
                    WofRooftopActive = false;
                    WofHorizontalCrushActive = false;
                    _cameraLockActive = false;
                    player.invis = false;
                    DespawnAllWofParts();
                    GuideSacrificeSystem.TriggerGuideRevengeNow(player);
                    return true;

                case "WOF_RESET":
                case "WOF_DESPAWN":
                    ClearOverlayControlFlags();
                    GuideSacrificedFlag = false;
                    player.invis = false;
                    if (_didSaveCrushGodmode)
                    {
                        player.creativeGodMode = _savedGodmodeForCrush;
                        _didSaveCrushGodmode = false;
                    }
                    DespawnAllWofParts();
                    GuideSacrificeSystem.CancelGuideRevenge(player);
                    return true;
            }

            return false;
        }
    }
}
