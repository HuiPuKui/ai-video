using System;
using System.IO;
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
    ///   - Captures a crisp 4-frame transparent GPU RenderTarget2D strip of the REAL local player (exact armor/hair/vanity, zero fake art)
    ///     so jumping onto the real Win11 title bar preserves 100% authentic player appearance!
    ///   - Suppresses in-window WoF body/eyes/Hungry drawing while DesktopOverlay renders the full-screen 1080p Wall of Flesh seamlessly.
    ///   - Locks camera &amp; hides in-window player while the player walks &amp; shoots on top of the real Win11 title bar.
    ///   - Drives real horizontal crush damage, real death/tombstone, and arms automatic Guide Revenge on respawn!
    /// </summary>
    public class WofBreakoutSystem : ModSystem
    {
        public static bool WofAssetsExported { get; private set; }
        public static bool PlayerSpriteExported { get; private set; }
        public static bool GunSpriteExported { get; private set; }
        public static string ExportedGunName { get; private set; } = "";

        // Synced from DesktopOverlay over UDP (cleared automatically if overlay heartbeat drops)
        public static bool WofBreakoutMode { get; private set; }
        public static bool WofOverlayOwnsDraw { get; private set; }
        public static bool WofRooftopActive { get; private set; }
        public static bool WofLeftBounceActive { get; private set; }
        public static bool WofHorizontalCrushActive { get; private set; }
        public static int WofCrushStage { get; private set; }
        public static float WofFrontVx { get; private set; }

        public static bool GuideSacrificedFlag { get; set; }

        private static bool _cameraLockActive;
        private static Vector2 _lockedScreenPos;
        private static bool _requestPlayerSnapshot;
        private static int _lastExportedGunType = -1;
        private static bool _savedGodmodeForCrush;
        private static bool _didSaveCrushGodmode;

        public override void Load()
        {
            if (Main.dedServ) return;
            On_Main.DoDraw += Hook_DoDrawCapturePlayerSnapshot;
        }

        public override void Unload()
        {
            if (!Main.dedServ)
                On_Main.DoDraw -= Hook_DoDrawCapturePlayerSnapshot;
            ClearOverlayControlFlags();
            GuideSacrificedFlag = false;
            _cameraLockActive = false;
            _requestPlayerSnapshot = false;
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

        public static void ClearOverlayControlFlags()
        {
            WofBreakoutMode = false;
            WofOverlayOwnsDraw = false;
            WofRooftopActive = false;
            WofLeftBounceActive = false;
            WofHorizontalCrushActive = false;
            WofCrushStage = 0;
            _cameraLockActive = false;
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
                    Main.instance.LoadItem(ItemID.Minishark);

                    bool okMouth = ExportAssetSafe(TextureAssets.Npc[NPCID.WallofFlesh], "wof_mouth.png");
                    bool okEye = ExportAssetSafe(TextureAssets.Npc[NPCID.WallofFleshEye], "wof_eye.png");
                    bool okHungry = ExportAssetSafe(TextureAssets.Npc[NPCID.TheHungry], "wof_hungry.png");
                    ExportAssetSafe(TextureAssets.Item[ItemID.Minishark], "wof_minishark.png");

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
        /// Captures a 4-frame transparent PNG strip (64x72 x 4) of the REAL local player's exact equipped armor/hair/vanity
        /// on the GPU right before Main.DoDraw begins, so SpriteBatch &amp; backbuffer state are 100% clean!
        /// </summary>
        private void Hook_DoDrawCapturePlayerSnapshot(On_Main.orig_DoDraw orig, Main self, GameTime gameTime)
        {
            if (_requestPlayerSnapshot && !Main.gameMenu && !Main.dedServ)
            {
                Player p = Main.LocalPlayer;
                if (p != null && p.active && !p.dead && Main.graphics?.GraphicsDevice != null)
                {
                    _requestPlayerSnapshot = false;
                    CaptureRealPlayerWalkStrip(p);
                }
            }

            orig(self, gameTime);
        }

        private static void CaptureRealPlayerWalkStrip(Player p)
        {
            const int frameW = 64;
            const int frameH = 72;
            const int frameCount = 4;
            int[] legFrameIndices = { 0, 7, 10, 14 }; // Vanilla Terraria idle + crisp 3-step run cycle!

            GraphicsDevice gd = Main.graphics.GraphicsDevice;
            if (gd == null || Main.spriteBatch == null || Main.PlayerRenderer == null)
                return;

            RenderTarget2D rt = null;
            Vector2 savedScreenPos = Main.screenPosition;
            int savedDir = p.direction;
            bool savedInvis = p.invis;
            int savedItemAnim = p.itemAnimation;
            float savedFullRot = p.fullRotation;
            Rectangle savedLegFrame = p.legFrame;
            Rectangle savedBodyFrame = p.bodyFrame;
            Vector2 savedVel = p.velocity;
            float savedStealth = p.stealth;

            try
            {
                rt = new RenderTarget2D(gd, frameW * frameCount, frameH, false, SurfaceFormat.Color, DepthFormat.None, 0, RenderTargetUsage.DiscardContents);
                gd.SetRenderTarget(rt);
                gd.Clear(Color.Transparent);

                p.direction = 1;
                p.invis = false;
                p.itemAnimation = 0;
                p.fullRotation = 0f;
                p.velocity = Vector2.Zero;
                p.stealth = 1f;
                p.bodyFrame = new Rectangle(0, 0, 40, 56);

                Main.spriteBatch.Begin(
                    SpriteSortMode.Immediate,
                    BlendState.AlphaBlend,
                    SamplerState.PointClamp,
                    DepthStencilState.None,
                    RasterizerState.CullNone
                );

                for (int i = 0; i < frameCount; i++)
                {
                    p.legFrame = new Rectangle(0, legFrameIndices[i] * 56, 40, 56);
                    float cellOriginX = i * frameW + (frameW - p.width) * 0.5f;
                    float cellOriginY = frameH - p.height - 6f;
                    Main.screenPosition = p.position - new Vector2(cellOriginX, cellOriginY);

                    Main.PlayerRenderer.DrawPlayer(
                        Main.Camera,
                        p,
                        p.position,
                        0f,
                        p.fullRotationOrigin,
                        0f,
                        1f
                    );
                }

                Main.spriteBatch.End();
                gd.SetRenderTarget(null);

                Directory.CreateDirectory(TerrariaChaosLab.SharedAssetDir);
                string outPath = Path.Combine(TerrariaChaosLab.SharedAssetDir, "wof_player_walk.png");
                using (var fs = File.Create(outPath))
                {
                    rt.SaveAsPng(fs, rt.Width, rt.Height);
                }

                PlayerSpriteExported = true;
            }
            catch
            {
                try { Main.spriteBatch.End(); } catch { }
                try { gd.SetRenderTarget(null); } catch { }
            }
            finally
            {
                Main.screenPosition = savedScreenPos;
                p.direction = savedDir;
                p.invis = savedInvis;
                p.itemAnimation = savedItemAnim;
                p.fullRotation = savedFullRot;
                p.legFrame = savedLegFrame;
                p.bodyFrame = savedBodyFrame;
                p.velocity = savedVel;
                p.stealth = savedStealth;
                rt?.Dispose();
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

            // Keep player safely hidden and stationary inside window while walking & shooting on the Win11 title bar!
            if (WofRooftopActive && !player.dead)
            {
                player.invis = true;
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
                    SoundEngine.PlaySound(SoundID.Item11 with { Volume = 0.72f, Pitch = Main.rand.NextFloat(-0.08f, 0.12f) }, player.Center);
                    return true;

                case "WOF_BOSS_HIT":
                {
                    int dmg = pkt.ThrowFileDamage > 0 ? pkt.ThrowFileDamage : 42;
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
                    SoundEngine.PlaySound(SoundID.NPCHit4 with { Volume = 0.88f, Pitch = Main.rand.NextFloat(0.18f, 0.42f) }, player.Center);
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
