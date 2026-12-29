using System;
using System.Collections.Generic;
using System.IO;
using System.Net;
using System.Net.Sockets;
using System.Reflection;
using System.Text;
using System.Text.Json;
using Microsoft.Xna.Framework;
using Microsoft.Xna.Framework.Graphics;
using MonoMod.Cil;
using Terraria;
using Terraria.Audio;
using Terraria.DataStructures;
using Terraria.GameContent;
using Terraria.GameContent.Creative;
using Terraria.ID;
using Terraria.Localization;
using Terraria.ModLoader;
using TerrariaChaosLab.Global;
using TerrariaChaosLab.Projectiles;

namespace TerrariaChaosLab.Systems
{
    public class BreakoutBridgeSystem : ModSystem
    {
        public static bool AssetsExported { get; private set; }
        public static bool EocAssetsExported { get; private set; }
        public static bool PrimeAssetsExported { get; private set; }
        public static bool BreakoutMode { get; private set; }
        public static bool BossTakeover { get; private set; }
        public static bool OverlayOwnsDraw { get; private set; }
        public static bool HeadSpin { get; private set; }
        public static bool CrushLockActive { get; private set; }
        public static int CrushStage { get; private set; }
        public static bool LockMidnight { get; private set; }

        // Skeletron Prime (Episode 3) control state
        public static bool PrimeBreakoutMode { get; private set; }
        public static bool PrimeTakeover { get; private set; }
        public static bool PrimeHeadSpin { get; private set; }
        public static Vector2 TargetPrimeHeadWorld { get; private set; }
        public static readonly Vector2[] TargetPrimeArmWorld = new Vector2[4];
        public static readonly float[] TargetPrimeArmRot = new float[4];

        public static float BreakoutHoverWorldY { get; private set; }

        public static Vector2 TargetHeadWorld { get; private set; }
        public static Vector2 TargetLeftHandWorld { get; private set; }
        public static Vector2 TargetRightHandWorld { get; private set; }
        public static float TargetLeftHandRot { get; private set; }
        public static float TargetRightHandRot { get; private set; }

        private static readonly List<BorderEventDto> EventRing = new List<BorderEventDto>();
        private static long _nextEventId;
        private static int _lastBounceSoundTick = -999;

        private UdpClient _sender;
        private UdpClient _receiver;
        private IPEndPoint _overlayEndPoint;
        private long _txSeq;
        private int _lastProcessedCommandId = -1;
        private int _overlayHeartbeatTicks;
        private int _exportRetryTicks;
        private static bool _hasLastNpcScreenPos;
        private static Vector2 _lastNpcScreenPos;
        private bool _savedGodmodeForReset;
        private bool _didSaveGodmode;
        private TimeSpan _origInactiveSleepTime;
        private bool _savedInactiveSleep;

        public override void Load()
        {
            if (Main.dedServ) return;

            On_Main.DrawNPCDirect += Hook_DrawNPCDirect;
            On_Main.DrawWoF += Hook_DrawWoF;
            IL_Main.DoUpdate += Hook_DoUpdateNoUnfocusPause;
            if (Main.instance != null)
            {
                _origInactiveSleepTime = Main.instance.InactiveSleepTime;
                _savedInactiveSleep = true;
            }

            try
            {
                _overlayEndPoint = new IPEndPoint(IPAddress.Loopback, TerrariaChaosLab.PortTmlToOverlay);
                _sender = new UdpClient();
                _receiver = new UdpClient(TerrariaChaosLab.PortOverlayToTml);
                _receiver.Client.Blocking = false;
                _receiver.Client.ReceiveTimeout = 1;
            }
            catch (Exception ex)
            {
                Mod.Logger.Warn($"[DesktopBreakout] UDP init warning: {ex.Message}");
            }
        }

        public override void Unload()
        {
            On_Main.DrawNPCDirect -= Hook_DrawNPCDirect;
            On_Main.DrawWoF -= Hook_DrawWoF;
            IL_Main.DoUpdate -= Hook_DoUpdateNoUnfocusPause;
            if (_savedInactiveSleep && Main.instance != null)
                Main.instance.InactiveSleepTime = _origInactiveSleepTime;
            try { _sender?.Dispose(); } catch { }
            try { _receiver?.Dispose(); } catch { }
            _sender = null;
            _receiver = null;
            _hasLastNpcScreenPos = false;
            ResetRuntimeFlags();
            EocBreakoutSystem.ClearOverlayControlFlags();
            WofBreakoutSystem.ClearOverlayControlFlags();
            EventRing.Clear();
        }

        public override void OnWorldUnload()
        {
            _hasLastNpcScreenPos = false;
            ResetRuntimeFlags();
            EocBreakoutSystem.ClearOverlayControlFlags();
            WofBreakoutSystem.ClearOverlayControlFlags();
            EventRing.Clear();
        }

        private void Hook_DrawWoF(On_Main.orig_DrawWoF orig, Main self)
        {
            if (WofBreakoutSystem.WofOverlayOwnsDraw)
                return;
            orig(self);
        }

        private void Hook_DrawNPCDirect(On_Main.orig_DrawNPCDirect orig, Main self, SpriteBatch spriteBatch, NPC rCurrentNPC, bool behindTiles, Vector2 screenPos)
        {
            _lastNpcScreenPos = screenPos;
            _hasLastNpcScreenPos = true;

            if (OverlayOwnsDraw && (rCurrentNPC.type == NPCID.SkeletronHead
                || rCurrentNPC.type == NPCID.SkeletronHand
                || rCurrentNPC.type == NPCID.EyeofCthulhu
                || rCurrentNPC.type == NPCID.ServantofCthulhu
                || PrimeGlobalNPC.IsPrimeNpc(rCurrentNPC.type)))
                return;

            if (rCurrentNPC.type == NPCID.EyeofCthulhu && EocBreakoutSystem.ModUiOwnsEocDraw)
                return;

            if (WofBreakoutSystem.WofOverlayOwnsDraw && WofBreakoutSystem.IsWofPart(rCurrentNPC.type))
                return;

            orig(self, spriteBatch, rCurrentNPC, behindTiles, screenPos);
        }

        // Prevent single-player Terraria from pausing when unfocused (e.g., clicking Skeletron on desktop or Notepad popup).
        // Keeps Main.hasFocus false so stray desktop clicks never bleed into gameplay, while world/HP/SFX/subtitles stay live!
        private void Hook_DoUpdateNoUnfocusPause(ILContext il)
        {
            try
            {
                var c = new ILCursor(il);
                if (c.TryGotoNext(
                    MoveType.After,
                    i => i.MatchLdsfld(typeof(Main), nameof(Main.hasFocus)),
                    i => i.MatchBrtrue(out _),
                    i => i.MatchLdsfld(typeof(Main), nameof(Main.netMode))
                ))
                {
                    c.EmitDelegate<Func<int, int>>(netMode => ((OverlayOwnsDraw || EocBreakoutSystem.IsGrabbed || EocBreakoutSystem.OverlayEocTakeover || PrimeBreakoutMode || PrimeTakeover || WofBreakoutSystem.WofBreakoutMode) && !Main.gameMenu) ? 1 : netMode);
                    Mod.Logger.Info("[DesktopBreakout] Installed unfocused no-pause IL hook.");
                }
                else
                {
                    Mod.Logger.Warn("[DesktopBreakout] Could not locate focus-pause branch in Main.DoUpdate.");
                }
            }
            catch (Exception ex)
            {
                Mod.Logger.Warn($"[DesktopBreakout] IL_Main.DoUpdate hook error: {ex.Message}");
            }
        }

        public static void PushBorderEvent(string kind, Vector2 worldPos, float power = 1f, int fileIndex = -1)
        {
            Vector2 vp = WorldToViewport(worldPos, Main.screenPosition, Main.GameViewMatrix.ZoomMatrix);
            EventRing.Add(new BorderEventDto
            {
                EventId = ++_nextEventId,
                Kind = kind,
                FileIndex = fileIndex,
                Vx = vp.X,
                Vy = vp.Y,
                Power = power
            });
            while (EventRing.Count > 10)
                EventRing.RemoveAt(0);
        }

        public static void TryPlayBounceSound(Vector2 worldPos)
        {
            int tick = (int)Main.GameUpdateCount;
            if (tick - _lastBounceSoundTick < 4) return;
            _lastBounceSoundTick = tick;
            SoundEngine.PlaySound(SoundID.Item10 with { Volume = 0.7f, Pitch = Main.rand.NextFloat(-0.15f, 0.25f) }, worldPos);
        }

        private static void ResetRuntimeFlags()
        {
            BreakoutMode = false;
            BossTakeover = false;
            OverlayOwnsDraw = false;
            HeadSpin = false;
            CrushLockActive = false;
            CrushStage = 0;
            LockMidnight = false;
            PrimeBreakoutMode = false;
            PrimeTakeover = false;
            PrimeHeadSpin = false;
        }

        private void TryExportVanillaTextures()
        {
            if (AssetsExported || Main.dedServ) return;

            try
            {
                Directory.CreateDirectory(TerrariaChaosLab.SharedAssetDir);

                Main.instance.LoadNPC(NPCID.SkeletronHead);
                Main.instance.LoadNPC(NPCID.SkeletronHand);
                Main.instance.LoadNPC(NPCID.EyeofCthulhu);
                Main.instance.LoadNPC(NPCID.ServantofCthulhu);
                Main.instance.LoadNPC(NPCID.SkeletronPrime);
                Main.instance.LoadNPC(NPCID.PrimeCannon);
                Main.instance.LoadNPC(NPCID.PrimeSaw);
                Main.instance.LoadNPC(NPCID.PrimeVice);
                Main.instance.LoadNPC(NPCID.PrimeLaser);
                Main.instance.LoadProjectile(ProjectileID.Skull);
                Main.instance.LoadProjectile(ProjectileID.BombSkeletronPrime);
                Main.instance.LoadProjectile(ProjectileID.DeathLaser);

                TextureAssets.Npc[NPCID.SkeletronHead].Wait();
                TextureAssets.Npc[NPCID.SkeletronHand].Wait();
                TextureAssets.Npc[NPCID.EyeofCthulhu].Wait();
                TextureAssets.Npc[NPCID.ServantofCthulhu].Wait();
                TextureAssets.Npc[NPCID.SkeletronPrime].Wait();
                TextureAssets.Npc[NPCID.PrimeCannon].Wait();
                TextureAssets.Npc[NPCID.PrimeSaw].Wait();
                TextureAssets.Npc[NPCID.PrimeVice].Wait();
                TextureAssets.Npc[NPCID.PrimeLaser].Wait();
                TextureAssets.BoneArm.Wait();
                TextureAssets.BoneArm2.Wait();
                TextureAssets.Projectile[ProjectileID.Skull].Wait();
                TextureAssets.Projectile[ProjectileID.BombSkeletronPrime].Wait();
                TextureAssets.Projectile[ProjectileID.DeathLaser].Wait();
                TextureAssets.Heart.Wait();
                TextureAssets.Heart2.Wait();
                TextureAssets.Mana.Wait();

                SaveTexture(TextureAssets.Npc[NPCID.SkeletronHead].Value, Path.Combine(TerrariaChaosLab.SharedAssetDir, "skeletron_head.png"));
                SaveTexture(TextureAssets.Npc[NPCID.SkeletronHand].Value, Path.Combine(TerrariaChaosLab.SharedAssetDir, "skeletron_hand.png"));
                SaveTexture(TextureAssets.BoneArm.Value, Path.Combine(TerrariaChaosLab.SharedAssetDir, "bone_arm.png"));
                SaveTexture(TextureAssets.Projectile[ProjectileID.Skull].Value, Path.Combine(TerrariaChaosLab.SharedAssetDir, "proj_skull.png"));

                // Skeletron Prime (EP03) authentic vanilla PNGs
                SaveTexture(TextureAssets.Npc[NPCID.SkeletronPrime].Value, Path.Combine(TerrariaChaosLab.SharedAssetDir, "prime_head.png"));
                SaveTexture(TextureAssets.Npc[NPCID.PrimeCannon].Value, Path.Combine(TerrariaChaosLab.SharedAssetDir, "prime_cannon.png"));
                SaveTexture(TextureAssets.Npc[NPCID.PrimeSaw].Value, Path.Combine(TerrariaChaosLab.SharedAssetDir, "prime_saw.png"));
                SaveTexture(TextureAssets.Npc[NPCID.PrimeVice].Value, Path.Combine(TerrariaChaosLab.SharedAssetDir, "prime_vice.png"));
                SaveTexture(TextureAssets.Npc[NPCID.PrimeLaser].Value, Path.Combine(TerrariaChaosLab.SharedAssetDir, "prime_laser.png"));
                SaveTexture(TextureAssets.BoneArm2.Value, Path.Combine(TerrariaChaosLab.SharedAssetDir, "bone_arm2.png"));
                SaveTexture(TextureAssets.Projectile[ProjectileID.BombSkeletronPrime].Value, Path.Combine(TerrariaChaosLab.SharedAssetDir, "proj_prime_bomb.png"));
                SaveTexture(TextureAssets.Projectile[ProjectileID.DeathLaser].Value, Path.Combine(TerrariaChaosLab.SharedAssetDir, "proj_prime_laser.png"));

                File.WriteAllText(
                    Path.Combine(TerrariaChaosLab.SharedAssetDir, "prime_meta.txt"),
                    $"headFrames={Math.Max(1, Main.npcFrameCount[NPCID.SkeletronPrime])}\n" +
                    $"cannonFrames={Math.Max(1, Main.npcFrameCount[NPCID.PrimeCannon])}\n" +
                    $"sawFrames={Math.Max(1, Main.npcFrameCount[NPCID.PrimeSaw])}\n" +
                    $"viceFrames={Math.Max(1, Main.npcFrameCount[NPCID.PrimeVice])}\n" +
                    $"laserFrames={Math.Max(1, Main.npcFrameCount[NPCID.PrimeLaser])}\n" +
                    $"bombFrames={Math.Max(1, Main.projFrames[ProjectileID.BombSkeletronPrime])}\n"
                );

                Texture2D eocTex = TextureAssets.Npc[NPCID.EyeofCthulhu].Value;
                SaveTexture(eocTex, Path.Combine(TerrariaChaosLab.SharedAssetDir, "eoc.png"));
                SaveTexture(TextureAssets.Npc[NPCID.ServantofCthulhu].Value, Path.Combine(TerrariaChaosLab.SharedAssetDir, "servant.png"));
                SaveTexture(TextureAssets.Heart.Value, Path.Combine(TerrariaChaosLab.SharedAssetDir, "ui_heart.png"));
                SaveTexture(TextureAssets.Heart2.Value, Path.Combine(TerrariaChaosLab.SharedAssetDir, "ui_heart2.png"));
                SaveTexture(TextureAssets.Mana.Value, Path.Combine(TerrariaChaosLab.SharedAssetDir, "ui_mana.png"));

                // Export custom pixel-art emote bubbles, dizzy halo & mouth retch puff for DesktopOverlay
                ExportModAsset(EocBreakoutSystem.TexBubbleRetch, "bubble_retch.png");
                ExportModAsset(EocBreakoutSystem.TexBubbleDisgust, "bubble_disgust.png");
                ExportModAsset(EocBreakoutSystem.TexBubbleConfused, "bubble_confused.png");
                ExportModAsset(EocBreakoutSystem.TexBubbleThinkHeart, "bubble_think_heart.png");
                ExportModAsset(EocBreakoutSystem.TexBubbleThinkMana, "bubble_think_mana.png");
                ExportModAsset(EocBreakoutSystem.TexDizzyRing, "eoc_dizzy_ring.png");
                ExportModAsset(EocBreakoutSystem.TexRetchPuff, "eoc_retch_puff.png");

                int eocFrames = Math.Max(1, Main.npcFrameCount[NPCID.EyeofCthulhu]);
                int eocFrameH = eocTex != null ? eocTex.Height / eocFrames : 166;
                int servantFrames = Math.Max(1, Main.npcFrameCount[NPCID.ServantofCthulhu]);
                File.WriteAllText(
                    Path.Combine(TerrariaChaosLab.SharedAssetDir, "eoc_meta.txt"),
                    $"width={(eocTex != null ? eocTex.Width : 110)}\n" +
                    $"height={(eocTex != null ? eocTex.Height : 996)}\n" +
                    $"frames={eocFrames}\n" +
                    $"frameHeight={eocFrameH}\n" +
                    $"servantFrames={servantFrames}\n" +
                    $"bubble_retch=80x64x6\n" +
                    $"bubble_disgust=80x64x4\n" +
                    $"bubble_confused=80x64x6\n" +
                    $"eoc_dizzy_ring=96x40x6\n" +
                    $"eoc_retch_puff=64x64x4\n"
                );

                File.WriteAllText(
                    Path.Combine(TerrariaChaosLab.SharedAssetDir, "ready.txt"),
                    $"exported={DateTime.Now:O}\neoc=true\nprime=true\nwof=true\n"
                );

                AssetsExported = true;
                EocAssetsExported = true;
                PrimeAssetsExported = true;
                WofBreakoutSystem.TryExportWofVanillaTextures();
                Mod.Logger.Info("[DesktopBreakout] Exported Skeletron + EoC + SkeletronPrime + WoF + UI PNGs.");
            }
            catch (Exception ex)
            {
                Mod.Logger.Warn($"[DesktopBreakout] Texture export retry later: {ex.Message}");
            }
        }

        private static void ExportModAsset(ReLogic.Content.Asset<Texture2D> asset, string fileName)
        {
            if (asset == null) return;
            asset.Wait();
            if (asset.Value != null)
                SaveTexture(asset.Value, Path.Combine(TerrariaChaosLab.SharedAssetDir, fileName));
        }

        private static void SaveTexture(Texture2D tex, string path)
        {
            if (tex == null) return;
            using var fs = File.Create(path);
            tex.SaveAsPng(fs, tex.Width, tex.Height);
        }

        public override void PostUpdateEverything()
        {
            if (Main.dedServ) return;

            if (!AssetsExported)
            {
                _exportRetryTicks++;
                if (_exportRetryTicks % 30 == 1)
                    TryExportVanillaTextures();
            }

            PollOverlayUdp();

            if (_savedInactiveSleep && Main.instance != null)
            {
                bool keepAwake = OverlayOwnsDraw || PrimeBreakoutMode || PrimeTakeover || EocBreakoutSystem.IsGrabbed || EocBreakoutSystem.OverlayEocTakeover || EocBreakoutSystem.OverlayEocMouseGrabbed || WofBreakoutSystem.WofBreakoutMode;
                TimeSpan want = keepAwake ? TimeSpan.Zero : _origInactiveSleepTime;
                if (Main.instance.InactiveSleepTime != want)
                    Main.instance.InactiveSleepTime = want;
            }

            if (_overlayHeartbeatTicks > 0)
            {
                _overlayHeartbeatTicks--;
            }
            else if (OverlayOwnsDraw || BossTakeover || BreakoutMode || PrimeBreakoutMode || PrimeTakeover || LockMidnight || EocBreakoutSystem.OverlayEocTakeover || EocBreakoutSystem.OverlayEocMouseGrabbed || WofBreakoutSystem.WofBreakoutMode)
            {
                ResetRuntimeFlags();
                EocBreakoutSystem.ClearOverlayControlFlags();
                WofBreakoutSystem.ClearOverlayControlFlags();
            }

            if (LockMidnight)
            {
                Main.dayTime = false;
                Main.time = 16200.0;
            }
        }

        private void PollOverlayUdp()
        {
            if (_receiver == null) return;

            try
            {
                OverlayToTmlPacket latest = null;
                while (_receiver.Available > 0)
                {
                    IPEndPoint remote = new IPEndPoint(IPAddress.Any, 0);
                    byte[] data = _receiver.Receive(ref remote);
                    if (data == null || data.Length == 0) continue;

                    string json = Encoding.UTF8.GetString(data);
                    var pkt = JsonSerializer.Deserialize<OverlayToTmlPacket>(json);
                    if (pkt != null)
                    {
                        latest = pkt;
                        if (!string.IsNullOrEmpty(pkt.Command) && pkt.CommandId != _lastProcessedCommandId)
                        {
                            _lastProcessedCommandId = pkt.CommandId;
                            HandleOverlayCommand(pkt);
                        }
                    }
                }

                if (latest != null)
                {
                    _overlayHeartbeatTicks = 90;
                    BreakoutMode = latest.BreakoutMode;
                    BossTakeover = latest.BossTakeover;
                    OverlayOwnsDraw = latest.OverlayOwnsDraw;
                    HeadSpin = latest.HeadSpin;
                    CrushLockActive = latest.CrushLockActive;
                    CrushStage = latest.CrushStage;

                    Matrix invZoom = Matrix.Invert(Main.GameViewMatrix.ZoomMatrix);
                    Vector2 activeScreenPos = _hasLastNpcScreenPos ? _lastNpcScreenPos : Main.screenPosition;
                    Vector2 hoverWorld = Vector2.Transform(new Vector2(Main.screenWidth * 0.5f, latest.BreakoutHoverVy), invZoom) + activeScreenPos;
                    BreakoutHoverWorldY = hoverWorld.Y;

                    TargetHeadWorld = Vector2.Transform(new Vector2(latest.TargetHeadVx, latest.TargetHeadVy), invZoom) + activeScreenPos;
                    TargetLeftHandWorld = Vector2.Transform(new Vector2(latest.TargetLeftHandVx, latest.TargetLeftHandVy), invZoom) + activeScreenPos;
                    TargetRightHandWorld = Vector2.Transform(new Vector2(latest.TargetRightHandVx, latest.TargetRightHandVy), invZoom) + activeScreenPos;
                    TargetLeftHandRot = latest.TargetLeftHandRot;
                    TargetRightHandRot = latest.TargetRightHandRot;

                    PrimeBreakoutMode = latest.PrimeBreakoutMode;
                    PrimeTakeover = latest.PrimeTakeover;
                    PrimeHeadSpin = latest.PrimeHeadSpin;
                    TargetPrimeHeadWorld = Vector2.Transform(new Vector2(latest.TargetPrimeHeadVx, latest.TargetPrimeHeadVy), invZoom) + activeScreenPos;
                    if (latest.TargetPrimeArmVx != null && latest.TargetPrimeArmVy != null && latest.TargetPrimeArmRot != null)
                    {
                        for (int k = 0; k < 4 && k < latest.TargetPrimeArmVx.Length && k < latest.TargetPrimeArmVy.Length && k < latest.TargetPrimeArmRot.Length; k++)
                        {
                            TargetPrimeArmWorld[k] = Vector2.Transform(new Vector2(latest.TargetPrimeArmVx[k], latest.TargetPrimeArmVy[k]), invZoom) + activeScreenPos;
                            TargetPrimeArmRot[k] = latest.TargetPrimeArmRot[k];
                        }
                    }

                    EocBreakoutSystem.SyncOverlayControl(latest);
                    WofBreakoutSystem.SyncOverlayControl(latest);
                }
            }
            catch (SocketException)
            {
            }
            catch (Exception ex)
            {
                Mod.Logger.Warn($"[DesktopBreakout] UDP recv error: {ex.Message}");
            }
        }

        private static bool GetJourneyGodmode(Player player)
        {
            var power = CreativePowerManager.Instance?.GetPower<CreativePowers.GodmodePower>();
            return power != null && power.IsEnabledForPlayer(player.whoAmI);
        }

        private static void SetJourneyGodmode(Player player, bool enabled)
        {
            var power = CreativePowerManager.Instance?.GetPower<CreativePowers.GodmodePower>();
            if (power != null && power.IsEnabledForPlayer(player.whoAmI) != enabled)
            {
                power.SetEnabledState(player.whoAmI, enabled);
            }
            player.creativeGodMode = enabled;
        }

        // Idempotently toggle HEROsMod GodMode via reflection (zero hard dependency!)
        private static void SetHerosModGodMode(bool enabled)
        {
            try
            {
                if (!ModLoader.TryGetMod("HEROsMod", out Mod heroMod) || heroMod?.Code == null) return;
                var godSvcType = heroMod.Code.GetType("HEROsMod.HEROsModServices.GodModeService");
                if (godSvcType == null) return;
                var enabledProp = godSvcType.GetProperty("Enabled", BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static);
                if (enabledProp != null && enabledProp.CanRead && enabledProp.CanWrite)
                {
                    if (enabledProp.GetValue(null) is bool cur && cur != enabled)
                        enabledProp.SetValue(null, enabled);
                }
                if (!enabled)
                {
                    var buddhaField = godSvcType.GetField("BuddhaMode", BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static);
                    if (buddhaField != null && buddhaField.FieldType == typeof(bool))
                    {
                        if (buddhaField.GetValue(null) is bool bCur && bCur)
                            buddhaField.SetValue(null, false);
                    }
                }
            }
            catch { }
        }

        private static bool IsHerosModGodModeEnabled()
        {
            try
            {
                if (ModLoader.TryGetMod("HEROsMod", out Mod heroMod) && heroMod?.Code != null)
                {
                    var godSvcType = heroMod.Code.GetType("HEROsMod.HEROsModServices.GodModeService");
                    var enabledProp = godSvcType?.GetProperty("Enabled", BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static);
                    if (enabledProp != null && enabledProp.CanRead && enabledProp.GetValue(null) is bool cur)
                        return cur;
                }
            }
            catch { }
            return false;
        }

        private static bool IsAnyGodModeActive(Player player)
        {
            return player.creativeGodMode || IsHerosModGodModeEnabled();
        }

        // Idempotently disable HEROsMod GodMode / BuddhaMode & unpause HEROsMod Time via reflection (zero hard dependency!)
        private static void ForceDisableHerosModGodModeAndUnpauseTime(bool disableGod, bool unpauseTime)
        {
            try
            {
                if (disableGod)
                    SetHerosModGodMode(false);

                if (!unpauseTime) return;
                if (!ModLoader.TryGetMod("HEROsMod", out Mod heroMod) || heroMod?.Code == null) return;
                var asm = heroMod.Code;

                var timeType = asm.GetType("HEROsMod.HEROsModServices.TimeWeatherChanger");
                if (timeType != null)
                {
                    var pausedProp = timeType.GetProperty("TimePaused", BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static);
                    if (pausedProp != null && pausedProp.CanWrite)
                        pausedProp.SetValue(null, false);
                    var pausedField = timeType.GetField("TimePaused", BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static);
                    if (pausedField != null && pausedField.FieldType == typeof(bool))
                        pausedField.SetValue(null, false);
                }
            }
            catch { }
        }

        public static void DealRealDramaDamage(Player player, int exactDamage, int hitDir, string deathText, bool allowKill = false)
        {
            if (player == null || !player.active || player.dead) return;

            bool hadGod = GetJourneyGodmode(player);
            if (hadGod) SetJourneyGodmode(player, false);

            player.immune = false;
            player.immuneTime = 0;

            if (allowKill)
            {
                player.KillMe(PlayerDeathReason.ByCustomReason(NetworkText.FromLiteral(deathText)), 9999.0, hitDir, pvp: false);
            }
            else
            {
                // Ensure non-lethal comedic hits (88 / 140 / 45) show exact juicy red damage without killing prematurely
                int safeLifeFloor = Math.Max(player.statLife, exactDamage + 30);
                if (player.statLife <= exactDamage + 20)
                    player.statLife = Math.Min(player.statLifeMax2, safeLifeFloor);

                var hurtInfo = new Player.HurtInfo
                {
                    Damage = exactDamage,
                    SourceDamage = exactDamage,
                    HitDirection = hitDir,
                    Knockback = 7.5f,
                    Dodgeable = false,
                    SoundDisabled = false,
                    DamageSource = PlayerDeathReason.ByCustomReason(NetworkText.FromLiteral(deathText))
                };
                player.Hurt(hurtInfo);

                // Restore godmode if player prefers to stay invincible between scripted hits
                if (hadGod) SetJourneyGodmode(player, true);
            }
        }

        private void HandleOverlayCommand(OverlayToTmlPacket pkt)
        {
            Player player = Main.LocalPlayer;
            if (player == null || !player.active) return;

            var bp = player.GetModPlayer<BreakoutPlayer>();

            if (!string.IsNullOrEmpty(pkt.Command) && pkt.Command.StartsWith("WOF_", StringComparison.Ordinal))
            {
                if (WofBreakoutSystem.HandleCommand(player, bp, pkt))
                    return;
            }

            switch (pkt.Command)
            {
                case "SPAWN_BREAKOUT":
                    LockMidnight = true;
                    Main.dayTime = false;
                    Main.time = 16200.0;
                    bp.KeepSafe = false;
                    EnsureVanillaSkeletronSpawned(player);
                    int hIdx = FindSkeletronHead();
                    if (hIdx != -1)
                        Main.npc[hIdx].velocity.Y = -12f;
                    SoundEngine.PlaySound(SoundID.Roar, player.Center);
                    SoundEngine.PlaySound(SoundID.Shatter with { Volume = 0.85f }, player.Center);
                    break;

                case "IMPACT_TITLEBAR":
                    SoundEngine.PlaySound(SoundID.Shatter with { Volume = 1.0f, Pitch = -0.1f }, player.Center);
                    SoundEngine.PlaySound(SoundID.Item14 with { Volume = 0.7f }, player.Center);
                    SpawnWindowBurstDust(player, 28, DustID.Bone);
                    SpawnWindowBurstDust(player, 18, DustID.Glass);
                    break;

                case "GRAB_FILE":
                    SoundEngine.PlaySound(SoundID.Dig with { Volume = 0.9f, Pitch = -0.25f }, player.Center);
                    break;

                case "THROW_FILE":
                    SpawnDesktopFileProjectile(player, pkt);
                    break;

                case "TRASH_FILE":
                    SoundEngine.PlaySound(SoundID.Roar with { Volume = 0.75f, Pitch = 0.2f }, player.Center);
                    SoundEngine.PlaySound(SoundID.Shatter with { Volume = 0.8f }, player.Center);
                    break;

                case "RIP_CLOSE_BTN":
                    SoundEngine.PlaySound(SoundID.Shatter with { Volume = 1.0f, Pitch = 0.2f }, player.Center);
                    SoundEngine.PlaySound(SoundID.Item14 with { Volume = 0.65f, Pitch = 0.3f }, player.Center);
                    SpawnWindowBurstDust(player, 22, DustID.Glass);
                    break;

                case "WINDOW_IMPULSE":
                    player.velocity.X = MathHelper.Clamp(player.velocity.X + pkt.ThrowFileVx, -22f, 22f);
                    player.velocity.Y = MathHelper.Clamp(player.velocity.Y + pkt.ThrowFileVy, -18f, 18f);
                    SoundEngine.PlaySound(SoundID.Item14 with { Volume = 0.55f, Pitch = -0.35f }, player.Center);
                    SpawnWindowBurstDust(player, 14, DustID.Glass);
                    break;

                case "CRUSH_HIT_1":
                    if (!_didSaveGodmode)
                    {
                        _savedGodmodeForReset = GetJourneyGodmode(player);
                        _didSaveGodmode = true;
                    }
                    bp.KeepSafe = false;
                    SoundEngine.PlaySound(SoundID.Item14 with { Volume = 0.9f, Pitch = -0.30f }, player.Center);
                    SpawnWindowBurstDust(player, 32, DustID.Bone);
                    DealRealDramaDamage(player, 55, 0, $"{player.name} 被游戏窗口夹伤了！", allowKill: false);
                    break;

                case "CRUSH_HIT_2":
                    if (!_didSaveGodmode)
                    {
                        _savedGodmodeForReset = GetJourneyGodmode(player);
                        _didSaveGodmode = true;
                    }
                    bp.KeepSafe = false;
                    SoundEngine.PlaySound(SoundID.Roar with { Volume = 0.9f, Pitch = -0.15f }, player.Center);
                    SoundEngine.PlaySound(SoundID.Item14 with { Volume = 1.0f, Pitch = -0.45f }, player.Center);
                    SpawnWindowBurstDust(player, 44, DustID.Smoke);
                    DealRealDramaDamage(player, 110, 0, $"{player.name} 快被游戏窗口压扁了！", allowKill: false);
                    break;

                case "CRUSH_HIT_3":
                    if (!_didSaveGodmode)
                    {
                        _savedGodmodeForReset = GetJourneyGodmode(player);
                        _didSaveGodmode = true;
                    }
                    bp.KeepSafe = false;
                    SoundEngine.PlaySound(SoundID.Item14 with { Volume = 1.0f, Pitch = -0.55f }, player.Center);
                    SpawnWindowBurstDust(player, 65, DustID.Blood);
                    DealRealDramaDamage(player, 9999, 0, $"{player.name} 被骷髅王用游戏窗口活活压扁了！", allowKill: true);
                    break;

                case "RAGDOLL_SLAM":
                    ApplyRagdollSlamDamage();
                    break;

                case "RAGDOLL_KILL":
                    KillSkeletronBySlam(player);
                    break;

                case "SOUND_TICK":
                    SoundEngine.PlaySound(SoundID.MenuTick with { Volume = 0.85f, Pitch = Main.rand.NextFloat(0.0f, 0.25f) });
                    break;

                case "RESET":
                    BossTakeover = false;
                    HeadSpin = false;
                    CrushLockActive = false;
                    CrushStage = 0;
                    if (_didSaveGodmode)
                    {
                        SetJourneyGodmode(player, _savedGodmodeForReset);
                        _didSaveGodmode = false;
                    }
                    EocBreakoutSystem.ResetEocState(player, restoreResources: true);
                    break;

                case "DESPAWN":
                    bp.KeepSafe = false;
                    ResetRuntimeFlags();
                    if (_didSaveGodmode)
                    {
                        SetJourneyGodmode(player, _savedGodmodeForReset);
                        _didSaveGodmode = false;
                    }
                    for (int i = 0; i < Main.maxNPCs; i++)
                    {
                        if (Main.npc[i].active && (Main.npc[i].type == NPCID.SkeletronHead || Main.npc[i].type == NPCID.SkeletronHand || PrimeGlobalNPC.IsPrimeNpc(Main.npc[i].type)))
                            Main.npc[i].active = false;
                    }
                    for (int i = 0; i < Main.maxProjectiles; i++)
                    {
                        if (Main.projectile[i].active && (Main.projectile[i].type == ProjectileID.Skull || Main.projectile[i].type == ProjectileID.BombSkeletronPrime || Main.projectile[i].type == ProjectileID.DeathLaser || Main.projectile[i].type == ModContent.ProjectileType<DesktopFileProjectile>()))
                            Main.projectile[i].active = false;
                    }
                    EocBreakoutSystem.DespawnEocAndProjectiles(player);
                    break;

                // =====================================================================
                // Eye of Cthulhu (Episode 2) UDP Commands
                // =====================================================================
                case "EOC_SPAWN":
                    LockMidnight = true;
                    EocBreakoutSystem.SpawnEoc(player);
                    break;

                case "EOC_SPAWN_PRE_PHASE2":
                    LockMidnight = true;
                    EocBreakoutSystem.SpawnPrePhase2(player);
                    break;

                case "EOC_FORCE_PHASE2":
                    LockMidnight = true;
                    EocBreakoutSystem.ForceEnterPhase2(player);
                    break;

                case "EOC_EAT_HEARTS":
                    EocBreakoutSystem.StartEatHearts(pkt.EocEatCount > 0 ? pkt.EocEatCount : EocBreakoutSystem.DefaultHeartsToEat, chainToManaAfter: false);
                    break;

                case "EOC_EAT_ONE_HEART":
                    EocBreakoutSystem.StartEatHearts(1, chainToManaAfter: false);
                    break;

                case "EOC_EAT_MANA_SPIT":
                    EocBreakoutSystem.StartEatManaAndSpit();
                    break;

                case "EOC_DASH_PLAYER":
                {
                    int eocIdx = EocBreakoutSystem.FindEoc();
                    if (eocIdx != -1)
                        EocBreakoutSystem.TriggerDashAtPlayer(Main.npc[eocIdx], player);
                    break;
                }

                case "EOC_DRAG_START":
                {
                    int eocIdx = EocBreakoutSystem.FindEoc();
                    if (eocIdx != -1)
                        EocBreakoutSystem.BeginMouseGrab(Main.npc[eocIdx], fromOverlay: true);
                    break;
                }

                case "EOC_DRAG_RELEASE":
                {
                    int eocIdx = EocBreakoutSystem.FindEoc();
                    if (eocIdx != -1)
                    {
                        float zx = Math.Max(0.1f, Main.GameViewMatrix.Zoom.X);
                        float zy = Math.Max(0.1f, Main.GameViewMatrix.Zoom.Y);
                        Vector2 flingWorld = new Vector2(pkt.TargetEocVelVx / zx, pkt.TargetEocVelVy / zy);
                        EocBreakoutSystem.ReleaseMouseGrab(Main.npc[eocIdx], flingWorld);
                    }
                    break;
                }

                case "EOC_CONFUSED":
                {
                    int eocIdx = EocBreakoutSystem.FindEoc();
                    if (eocIdx != -1)
                        EocBreakoutSystem.TriggerConfusedState(Main.npc[eocIdx], pkt.EocConfusionLevel > 0 ? pkt.EocConfusionLevel : 3);
                    break;
                }

                case "EOC_RECYCLE_BIN":
                    EocBreakoutSystem.RecycleBinVanish(showChatMessage: true);
                    break;

                case "EOC_SPIT_HEART":
                {
                    int eocIdx = EocBreakoutSystem.FindEoc();
                    if (eocIdx != -1)
                        EocBreakoutSystem.SpitOutEatenHearts(Main.npc[eocIdx], pkt.EocEatCount > 0 ? pkt.EocEatCount : 1);
                    break;
                }

                case "EOC_RETCH":
                {
                    int eocIdx = EocBreakoutSystem.FindEoc();
                    if (eocIdx != -1)
                        EocBreakoutSystem.StartRetching(Main.npc[eocIdx], pkt.EocEatCount > 0 ? pkt.EocEatCount : 1);
                    break;
                }

                case "EOC_BORDER_RAM":
                {
                    int eocIdx = EocBreakoutSystem.FindEoc();
                    if (eocIdx != -1)
                        EocBreakoutSystem.TriggerBorderRamDash(Main.npc[eocIdx], player);
                    break;
                }

                case "EOC_EAT_WEAPON":
                    EocBreakoutSystem.StartEatWeapon();
                    break;

                case "EOC_BITE_TITLE":
                    EocBreakoutSystem.StartBiteTitleBar();
                    break;

                case "EOC_SPIT_SERVANTS":
                    EocBreakoutSystem.StartSpitServants();
                    break;

                case "EOC_EAT_SEQUENCE":
                    LockMidnight = true;
                    EocBreakoutSystem.StartFullEatSequence(player);
                    break;

                case "EOC_HEART_DASHES":
                    LockMidnight = true;
                    EocBreakoutSystem.StartHeartDashLoop(player);
                    break;

                case "EOC_MANA_SEQUENCE":
                    LockMidnight = true;
                    EocBreakoutSystem.StartManaOnlySequence(player);
                    break;

                case "EOC_SFX_SERVANT_POP":
                    SoundEngine.PlaySound(SoundID.NPCDeath1 with { Volume = 0.85f, Pitch = Main.rand.NextFloat(0.25f, 0.55f) });
                    break;

                case "EOC_RESET":
                    EocBreakoutSystem.ResetEocState(player, restoreResources: true);
                    break;

                case "EOC_DESPAWN":
                    EocBreakoutSystem.DespawnEocAndProjectiles(player);
                    break;

                // =====================================================================
                // Skeletron Prime (Episode 3) UDP Commands
                // =====================================================================
                case "PRIME_SPAWN":
                    LockMidnight = true;
                    Main.dayTime = false;
                    Main.time = 16200.0;
                    bp.KeepSafe = false;
                    EnsureVanillaPrimeSpawned(player);
                    int pIdx = FindPrimeHead();
                    if (pIdx != -1)
                        Main.npc[pIdx].velocity.Y = -8f; // Gentle vanilla pop; vanilla aiStyle 32 takes over 100% natively!
                    SoundEngine.PlaySound(SoundID.Roar, player.Center);
                    SoundEngine.PlaySound(SoundID.Shatter with { Volume = 0.9f }, player.Center);
                    break;

                case "PRIME_SAW_SPARK_SFX":
                    SoundEngine.PlaySound(SoundID.Item22 with { Volume = 0.85f, Pitch = Main.rand.NextFloat(0.15f, 0.45f) }, player.Center);
                    SoundEngine.PlaySound(SoundID.NPCHit4 with { Volume = 0.55f, Pitch = Main.rand.NextFloat(0.1f, 0.4f) }, player.Center);
                    SpawnWindowBurstDust(player, 10, DustID.Torch);
                    break;

                case "PRIME_SPLIT_CRACK_SFX":
                    SoundEngine.PlaySound(SoundID.Shatter with { Volume = 1.0f, Pitch = -0.25f }, player.Center);
                    SoundEngine.PlaySound(SoundID.Item14 with { Volume = 1.0f, Pitch = -0.35f }, player.Center);
                    SoundEngine.PlaySound(SoundID.Roar with { Volume = 0.85f, Pitch = -0.1f }, player.Center);
                    SpawnWindowBurstDust(player, 42, DustID.Glass);
                    SpawnWindowBurstDust(player, 26, DustID.Torch);
                    break;

                case "PRIME_HEAL_SFX":
                    SoundEngine.PlaySound(SoundID.NPCHit4 with { Volume = 0.95f, Pitch = -0.35f }, player.Center);
                    SoundEngine.PlaySound(SoundID.Item14 with { Volume = 0.7f, Pitch = 0.15f }, player.Center);
                    break;

                case "PRIME_CANNON_BLAST_SFX":
                    SoundEngine.PlaySound(SoundID.Item62 with { Volume = 1.0f, Pitch = -0.2f }, player.Center);
                    SoundEngine.PlaySound(SoundID.Item14 with { Volume = 0.95f, Pitch = -0.3f }, player.Center);
                    SoundEngine.PlaySound(SoundID.Shatter with { Volume = 0.85f, Pitch = -0.15f }, player.Center);
                    SpawnWindowBurstDust(player, 35, DustID.Torch);
                    SpawnWindowBurstDust(player, 24, DustID.Smoke);
                    break;

                case "PRIME_LASER_HIJACK_SFX":
                    SoundEngine.PlaySound(SoundID.Item33 with { Volume = 1.0f, Pitch = -0.15f }, player.Center);
                    SoundEngine.PlaySound(SoundID.Item14 with { Volume = 0.9f, Pitch = -0.4f }, player.Center);
                    SoundEngine.PlaySound(SoundID.Roar with { Volume = 0.8f, Pitch = 0.1f }, player.Center);
                    SpawnWindowBurstDust(player, 30, DustID.Torch);
                    break;

                case "PRIME_ENABLE_GODMODE":
                    SetJourneyGodmode(player, true);
                    SetHerosModGodMode(true);
                    SoundEngine.PlaySound(SoundID.MenuOpen with { Volume = 1.0f, Pitch = 0.2f });
                    CombatText.NewText(player.Hitbox, Color.Cyan, "无敌已开启!", dramatic: true);
                    break;

                case "PRIME_ICON_HIT_PLAYER":
                    if (player != null && player.active && !player.dead)
                    {
                        if (IsAnyGodModeActive(player))
                        {
                            SoundEngine.PlaySound(SoundID.NPCHit4 with { Volume = 0.85f, Pitch = 0.4f }, player.Center);
                            SpawnWindowBurstDust(player, 12, DustID.Silver);
                            CombatText.NewText(player.Hitbox, Color.LightSkyBlue, "0 (无敌)", dramatic: false);
                        }
                        else
                        {
                            // Lighter crisp hit (~1 heart) when a plucked Win11 taskbar icon hits the player
                            int safeMax = Math.Max(0, player.statLife - 40);
                            int dmg = safeMax >= 20 ? 20 : (safeMax >= 10 ? safeMax : 8);
                            DealRealDramaDamage(player, dmg, Main.rand.NextBool() ? 1 : -1, "被 Win11 任务栏图标砸到了！", allowKill: false);
                        }
                    }
                    break;

                case "PRIME_SOFT_HIT_PLAYER":
                    if (player != null && player.active && !player.dead)
                    {
                        if (IsAnyGodModeActive(player))
                        {
                            SoundEngine.PlaySound(SoundID.NPCHit4 with { Volume = 0.9f, Pitch = 0.35f }, player.Center);
                            SpawnWindowBurstDust(player, 14, DustID.Silver);
                            CombatText.NewText(player.Hitbox, Color.LightSkyBlue, "0 (无敌)", dramatic: false);
                        }
                        else
                        {
                            int safeMax = Math.Max(0, player.statLife - 40);
                            int dmg = safeMax >= 32 ? 32 : (safeMax >= 14 ? safeMax : 10);
                            DealRealDramaDamage(player, dmg, Main.rand.NextBool() ? 1 : -1, "机械骷髅王", allowKill: false);
                        }
                    }
                    break;

                case "PRIME_BIG_HIT_PLAYER":
                    if (player != null && player.active && !player.dead)
                    {
                        if (IsAnyGodModeActive(player))
                        {
                            SoundEngine.PlaySound(SoundID.NPCHit4 with { Volume = 1.0f, Pitch = 0.15f }, player.Center);
                            SoundEngine.PlaySound(SoundID.Item14 with { Volume = 0.85f, Pitch = -0.2f }, player.Center);
                            SpawnWindowBurstDust(player, 24, DustID.Silver);
                            CombatText.NewText(player.Hitbox, Color.LightSkyBlue, "0 (无敌!)", dramatic: true);
                        }
                        else
                        {
                            int safeMax = Math.Max(0, player.statLife - 40);
                            int dmg = safeMax >= 45 ? 45 : (safeMax >= 18 ? safeMax : 12);
                            SoundEngine.PlaySound(SoundID.Item14 with { Volume = 0.95f, Pitch = -0.35f }, player.Center);
                            SpawnWindowBurstDust(player, 28, DustID.Glass);
                            DealRealDramaDamage(player, dmg, Main.rand.NextBool() ? 1 : -1, "机械骷髅王用你的 Win11 任务栏砸伤了你！", allowKill: false);
                            player.velocity.X += Main.rand.NextBool() ? 10f : -10f;
                            player.velocity.Y = MathF.Min(player.velocity.Y, -7.5f);
                        }
                    }
                    break;

                case "PRIME_WINDOW_SLAM_HIT":
                    if (player != null && player.active && !player.dead)
                    {
                        float ivx = pkt.ThrowFileVx != 0f ? pkt.ThrowFileVx : (Main.rand.NextBool() ? 16f : -16f);
                        float ivy = pkt.ThrowFileVy != 0f ? pkt.ThrowFileVy : -12f;
                        player.velocity.X = MathHelper.Clamp(player.velocity.X + ivx, -26f, 26f);
                        player.velocity.Y = MathHelper.Clamp(player.velocity.Y + ivy, -20f, 20f);
                        SoundEngine.PlaySound(SoundID.Item14 with { Volume = 1.0f, Pitch = -0.38f }, player.Center);
                        SoundEngine.PlaySound(SoundID.Shatter with { Volume = 0.9f, Pitch = -0.2f }, player.Center);
                        SpawnWindowBurstDust(player, 34, DustID.Glass);

                        // Physical broken-window whipping ALWAYS visibly deals real red HP damage (even bruising through Godmode!),
                        // safely stopping at 40 HP so the player never dies before Beat 4's Daytime Enrage!
                        bool hadHeroGod = IsHerosModGodModeEnabled();
                        if (hadHeroGod) SetHerosModGodMode(false);
                        int safeMax = Math.Max(0, player.statLife - 40);
                        int dmg = safeMax >= 36 ? 36 : (safeMax >= 16 ? safeMax : 12);
                        DealRealDramaDamage(player, dmg, ivx >= 0f ? 1 : -1, "被机械骷髅王拎着碎窗口狠狠甩了一顿！", allowKill: false);
                        if (hadHeroGod) SetHerosModGodMode(true);
                    }
                    break;

                case "PRIME_DISABLE_GODMODE":
                    bp.KeepSafe = false;
                    SetJourneyGodmode(player, false);
                    ForceDisableHerosModGodModeAndUnpauseTime(disableGod: true, unpauseTime: false);
                    SoundEngine.PlaySound(SoundID.MenuClose with { Volume = 1.0f, Pitch = -0.15f });
                    SoundEngine.PlaySound(SoundID.NPCHit4 with { Volume = 0.7f, Pitch = 0.25f }, player.Center);
                    CombatText.NewText(player.Hitbox, Color.OrangeRed, "无敌已关闭!", dramatic: true);
                    break;

                case "PRIME_DAYTIME_ENRAGE":
                    LockMidnight = false;
                    ForceDisableHerosModGodModeAndUnpauseTime(disableGod: true, unpauseTime: true);
                    Main.dayTime = true;
                    Main.time = 27000.0; // Bright noon blue sky so mobile viewers INSTANTLY read Night -> Day!
                    int pEnrage = FindPrimeHead();
                    if (pEnrage != -1)
                        Main.npc[pEnrage].ai[1] = 2f;
                    SoundEngine.PlaySound(SoundID.Roar with { Volume = 1.0f, Pitch = 0.18f }, player.Center);
                    SoundEngine.PlaySound(SoundID.Item4 with { Volume = 0.9f, Pitch = 0.3f }, player.Center);
                    Main.NewText("天亮了！机械骷髅王进入狂暴秒杀状态！", Color.OrangeRed);
                    break;

                case "PRIME_ENRAGE_KILL":
                    bp.KeepSafe = false;
                    SetJourneyGodmode(player, false);
                    ForceDisableHerosModGodModeAndUnpauseTime(disableGod: true, unpauseTime: false);
                    player.immune = false;
                    player.immuneTime = 0;
                    SoundEngine.PlaySound(SoundID.Item14 with { Volume = 1.0f, Pitch = -0.45f }, player.Center);
                    SoundEngine.PlaySound(SoundID.Roar with { Volume = 1.0f, Pitch = -0.1f }, player.Center);
                    SpawnWindowBurstDust(player, 70, DustID.Blood);
                    SpawnWindowBurstDust(player, 35, DustID.Torch);
                    CombatText.NewText(player.Hitbox, new Color(255, 35, 55), 99999, dramatic: true);
                    if (!player.dead)
                    {
                        player.KillMe(
                            PlayerDeathReason.ByCustomReason(NetworkText.FromLiteral($"{player.name} 被机械骷髅王用你的修改器调白天秒杀了！")),
                            99999.0,
                            0,
                            pvp: false
                        );
                    }
                    break;

                case "PRIME_GLASS_SMASH_SFX":
                    SoundEngine.PlaySound(SoundID.Shatter with { Volume = 1.0f, Pitch = -0.25f });
                    SoundEngine.PlaySound(SoundID.Shatter with { Volume = 1.0f, Pitch = 0.15f });
                    SoundEngine.PlaySound(SoundID.Item14 with { Volume = 0.95f, Pitch = -0.5f });
                    break;

                case "PRIME_FINAL_CUT_SFX":
                    SoundEngine.PlaySound(SoundID.Shatter with { Volume = 1.0f, Pitch = -0.45f });
                    SoundEngine.PlaySound(SoundID.Item14 with { Volume = 1.0f, Pitch = -0.6f });
                    SoundEngine.PlaySound(SoundID.NPCHit4 with { Volume = 1.0f, Pitch = -0.5f });
                    break;

                case "PRIME_RESET":
                    PrimeTakeover = false;
                    PrimeHeadSpin = false;
                    LockMidnight = true;
                    Main.dayTime = false;
                    Main.time = 16200.0;
                    break;

                case "PRIME_DESPAWN":
                    PrimeBreakoutMode = false;
                    PrimeTakeover = false;
                    PrimeHeadSpin = false;
                    LockMidnight = false;
                    for (int i = 0; i < Main.maxNPCs; i++)
                    {
                        if (Main.npc[i].active && PrimeGlobalNPC.IsPrimeNpc(Main.npc[i].type))
                            Main.npc[i].active = false;
                    }
                    for (int i = 0; i < Main.maxProjectiles; i++)
                    {
                        if (Main.projectile[i].active && (Main.projectile[i].type == ProjectileID.BombSkeletronPrime || Main.projectile[i].type == ProjectileID.DeathLaser))
                            Main.projectile[i].active = false;
                    }
                    break;
            }
        }

        private void SpawnDesktopFileProjectile(Player player, OverlayToTmlPacket pkt)
        {
            Matrix invZoom = Matrix.Invert(Main.GameViewMatrix.ZoomMatrix);
            Vector2 activeScreenPos = _hasLastNpcScreenPos ? _lastNpcScreenPos : Main.screenPosition;
            Vector2 spawnWorld = Vector2.Transform(new Vector2(pkt.ThrowFileVx, pkt.ThrowFileVy), invZoom) + activeScreenPos;

            Vector2 dir = player.Center - spawnWorld;
            if (dir.LengthSquared() < 1f) dir = Vector2.UnitY;
            dir.Normalize();
            Vector2 vel = dir * 13.5f;

            var source = new EntitySource_Misc("DesktopFileThrow");
            int dmg = pkt.ThrowFileDamage > 0 ? pkt.ThrowFileDamage : 88;
            int idx = Projectile.NewProjectile(
                source,
                spawnWorld,
                vel,
                ModContent.ProjectileType<DesktopFileProjectile>(),
                dmg,
                6f,
                Main.myPlayer,
                pkt.FileIndex,
                dmg
            );
            if (idx >= 0 && idx < Main.maxProjectiles)
            {
                Main.projectile[idx].timeLeft = 240;
            }
            SoundEngine.PlaySound(SoundID.Item1 with { Volume = 1.0f, Pitch = -0.3f }, spawnWorld);
        }

        private static void ApplyRagdollSlamDamage()
        {
            int headIdx = FindSkeletronHead();
            if (headIdx == -1) return;

            NPC head = Main.npc[headIdx];
            int chunk = Math.Max(1, (int)Math.Ceiling(head.lifeMax / 3.0));
            head.life = Math.Max(1, head.life - chunk);
            head.HitEffect(0, chunk);
            CombatText.NewText(head.Hitbox, Color.OrangeRed, chunk, dramatic: true);

            for (int i = 0; i < Main.maxNPCs; i++)
            {
                NPC n = Main.npc[i];
                if (n.active && n.type == NPCID.SkeletronHand)
                {
                    int hChunk = Math.Max(1, (int)Math.Ceiling(n.lifeMax / 3.0));
                    n.life = Math.Max(1, n.life - hChunk);
                    n.HitEffect(0, hChunk);
                }
            }

            SoundEngine.PlaySound(SoundID.NPCHit2 with { Volume = 1.0f, Pitch = -0.25f }, head.Center);
            SoundEngine.PlaySound(SoundID.Item14 with { Volume = 0.95f, Pitch = -0.35f }, head.Center);
        }

        private static void KillSkeletronBySlam(Player player)
        {
            for (int i = 0; i < Main.maxNPCs; i++)
            {
                NPC n = Main.npc[i];
                if (!n.active) continue;
                if (n.type == NPCID.SkeletronHand)
                {
                    n.dontTakeDamage = false;
                    n.life = 0;
                    n.HitEffect(0, 999);
                    n.checkDead();
                    n.active = false;
                }
            }

            int headIdx = FindSkeletronHead();
            if (headIdx != -1)
            {
                NPC head = Main.npc[headIdx];
                head.dontTakeDamage = false;
                CombatText.NewText(head.Hitbox, Color.Yellow, head.life, dramatic: true);
                head.life = 0;
                head.HitEffect(0, 9999);
                head.checkDead();
                head.active = false;
            }

            SoundEngine.PlaySound(SoundID.NPCDeath2 with { Volume = 1.0f, Pitch = -0.35f }, player.Center);
            SoundEngine.PlaySound(SoundID.Item14 with { Volume = 1.0f, Pitch = -0.45f }, player.Center);
            SoundEngine.PlaySound(SoundID.Shatter with { Volume = 1.0f, Pitch = -0.15f }, player.Center);
            SpawnWindowBurstDust(player, 55, DustID.Bone);
            Main.NewText("骷髅王 被你狠狠摔散架了！", Color.Gold);
        }

        private static void SpawnWindowBurstDust(Player player, int count, int dustType)
        {
            for (int i = 0; i < count; i++)
            {
                Vector2 offset = new Vector2(Main.rand.NextFloat(-260f, 260f), Main.rand.NextFloat(-120f, 120f));
                int d = Dust.NewDust(player.Center + offset, 12, 12, dustType, Main.rand.NextFloat(-5f, 5f), Main.rand.NextFloat(-4f, 4f), 0, default, 1.8f);
                Main.dust[d].noGravity = dustType == DustID.Smoke;
            }
        }

        private static void EnsureVanillaSkeletronSpawned(Player player)
        {
            int headIdx = FindSkeletronHead();
            if (headIdx == -1)
            {
                var source = new EntitySource_Misc("DesktopBreakout");
                int spawnX = (int)player.Center.X;
                int spawnY = (int)(player.Center.Y - 140f);
                headIdx = NPC.NewNPC(source, spawnX, spawnY, NPCID.SkeletronHead);
                if (headIdx >= 0 && headIdx < Main.maxNPCs)
                {
                    Main.npc[headIdx].target = player.whoAmI;
                    Main.npc[headIdx].timeLeft = 7200;
                }
            }
        }

        public static int FindSkeletronHead()
        {
            for (int i = 0; i < Main.maxNPCs; i++)
            {
                if (Main.npc[i].active && Main.npc[i].type == NPCID.SkeletronHead)
                    return i;
            }
            return -1;
        }

        private static void EnsureVanillaPrimeSpawned(Player player)
        {
            int headIdx = FindPrimeHead();
            if (headIdx == -1)
            {
                var source = new EntitySource_Misc("DesktopBreakoutPrime");
                int spawnX = (int)player.Center.X;
                int spawnY = (int)(player.Center.Y - 195f);
                headIdx = NPC.NewNPC(source, spawnX, spawnY, NPCID.SkeletronPrime);
                if (headIdx >= 0 && headIdx < Main.maxNPCs)
                {
                    Main.npc[headIdx].target = player.whoAmI;
                    Main.npc[headIdx].timeLeft = 7200;
                }
            }
        }

        public static int FindPrimeHead()
        {
            for (int i = 0; i < Main.maxNPCs; i++)
            {
                if (Main.npc[i].active && Main.npc[i].type == NPCID.SkeletronPrime)
                    return i;
            }
            return -1;
        }

        public override void PostDrawInterface(SpriteBatch spriteBatch)
        {
            if (Main.dedServ || _sender == null) return;
            SendTelemetry();
        }

        private void SendTelemetry()
        {
            try
            {
                Matrix zoom = Main.GameViewMatrix.ZoomMatrix;
                Vector2 activeScreenPos = _hasLastNpcScreenPos ? _lastNpcScreenPos : Main.screenPosition;
                var vp = Main.graphics?.GraphicsDevice?.Viewport;
                int vpW = (vp.HasValue && vp.Value.Width > 0) ? vp.Value.Width : Main.screenWidth;
                int vpH = (vp.HasValue && vp.Value.Height > 0) ? vp.Value.Height : Main.screenHeight;
                Player player = Main.LocalPlayer;

                var pkt = new TmlToOverlayPacket
                {
                    Seq = ++_txSeq,
                    InWorld = !Main.gameMenu && player != null && player.active,
                    ScreenW = vpW,
                    ScreenH = vpH,
                    ZoomX = Main.GameViewMatrix.Zoom.X,
                    ZoomY = Main.GameViewMatrix.Zoom.Y,
                    OverlayOwnsDraw = OverlayOwnsDraw,
                    AssetsExported = AssetsExported,
                    EocAssetsExported = EocAssetsExported,
                    PrimeAssetsExported = PrimeAssetsExported,
                    WofAssetsExported = WofBreakoutSystem.WofAssetsExported,
                    State = WofBreakoutSystem.WofBreakoutMode ? (WofBreakoutSystem.WofRooftopActive ? "WofRooftop" : "WofBreakout")
                        : (PrimeTakeover ? "PrimeChoreo"
                        : (PrimeBreakoutMode ? "PrimeBreakout"
                        : (EocBreakoutSystem.State != EocActionState.Vanilla
                            ? $"Eoc-{EocBreakoutSystem.State}"
                            : (CrushLockActive ? $"Crush-{CrushStage}" : (BossTakeover ? "Choreo" : (BreakoutMode ? "VanillaBreakout" : "InGame"))))))
                };

                if (pkt.InWorld)
                {
                    var bp = player.GetModPlayer<BreakoutPlayer>();
                    pkt.PlayerAlive = !player.dead;
                    pkt.PlayerEmptyHand = player.HeldItem == null || player.HeldItem.IsAir;
                    pkt.PlayerLife = player.statLife;
                    pkt.PlayerMaxLife = player.statLifeMax2;
                    pkt.PlayerMana = player.statMana;
                    pkt.PlayerMaxMana = player.statManaMax2;
                    Vector2 pv = WorldToViewport(player.Center, activeScreenPos, zoom);
                    pkt.PlayerVx = pv.X;
                    pkt.PlayerVy = pv.Y;

                    // Wall of Flesh (Episode 5) telemetry
                    int wofIdx = WofBreakoutSystem.FindWallOfFlesh();
                    pkt.Wof.Active = wofIdx != -1;
                    pkt.Wof.WhoAmI = wofIdx;
                    if (wofIdx != -1)
                    {
                        pkt.Wof.Life = Main.npc[wofIdx].life;
                        pkt.Wof.LifeMax = Main.npc[wofIdx].lifeMax;
                    }
                    pkt.Wof.GuideSacrificed = WofBreakoutSystem.GuideSacrificedFlag;
                    pkt.Wof.RooftopActive = WofBreakoutSystem.WofRooftopActive;
                    pkt.Wof.PlayerSpriteExported = WofBreakoutSystem.PlayerSpriteExported;
                    pkt.Wof.GunSpriteExported = WofBreakoutSystem.GunSpriteExported;
                    pkt.Wof.GunName = WofBreakoutSystem.ExportedGunName;
                    pkt.Wof.RevengeState = GuideSacrificeSystem.RevengeState.ToString();
                    if (player != null && player.active)
                    {
                        pkt.Wof.MaxRunSpeed = MathF.Max(1.5f, player.maxRunSpeed);
                        pkt.Wof.AccRunSpeed = MathF.Max(pkt.Wof.MaxRunSpeed, player.accRunSpeed);
                        pkt.Wof.RunAccel = MathF.Max(0.05f, player.runAcceleration);
                        pkt.Wof.RunSlowdown = MathF.Max(0.05f, player.runSlowdown);
                        pkt.Wof.JumpSpeed = MathF.Max(3.5f, Player.jumpSpeed + player.jumpSpeedBoost);
                        pkt.Wof.Gravity = player.gravity > 0.05f ? player.gravity : Player.defaultGravity;
                        Item sg = WofBreakoutSystem.GetSpaceGunItem(player);
                        pkt.Wof.SpaceGunUseTime = Math.Max(6, sg.useTime > 0 ? sg.useTime : 17);
                        pkt.Wof.SpaceGunDamage = Math.Max(10, player.GetWeaponDamage(sg));
                        pkt.Wof.SpaceGunScale = sg.scale > 0.2f ? sg.scale : 1.0f;
                    }

                    // Top-right UI Heart & Mana Star viewport coords for DesktopOverlay
                    pkt.HeartSlots = ResourceUiOverlay.BuildHeartDtos();
                    pkt.ManaSlots = ResourceUiOverlay.BuildManaDtos();

                    // Eye of Cthulhu telemetry
                    int eocIdx = EocBreakoutSystem.FindEoc();
                    if (eocIdx != -1)
                    {
                        NPC eoc = Main.npc[eocIdx];
                        Vector2 ev = WorldToViewport(eoc.Center, activeScreenPos, zoom);
                        int eocFrameCount = Math.Max(1, Main.npcFrameCount[NPCID.EyeofCthulhu]);
                        int eocFrameH = eoc.frame.Height > 0 ? eoc.frame.Height : 166;
                        int eocFrameIdx = Math.Clamp(eoc.frame.Y / Math.Max(1, eocFrameH), 0, eocFrameCount - 1);

                        bool outsideWindow = EocBreakoutSystem.IsOutsideViewport(ev, out string outEdge, out _);
                        pkt.Eoc.Active = true;
                        pkt.Eoc.WhoAmI = eocIdx;
                        pkt.Eoc.Vx = ev.X;
                        pkt.Eoc.Vy = ev.Y;
                        pkt.Eoc.WorldX = eoc.Center.X;
                        pkt.Eoc.WorldY = eoc.Center.Y;
                        pkt.Eoc.Rot = eoc.rotation;
                        pkt.Eoc.Scale = eoc.scale;
                        pkt.Eoc.ScaleX = EocBreakoutSystem.BodyScaleX;
                        pkt.Eoc.ScaleY = EocBreakoutSystem.BodyScaleY;
                        pkt.Eoc.Frame = eocFrameIdx;
                        pkt.Eoc.Life = eoc.life;
                        pkt.Eoc.LifeMax = eoc.lifeMax;
                        pkt.Eoc.Phase2 = EocBreakoutSystem.IsEocPhase2(eoc);
                        pkt.Eoc.ActionState = EocBreakoutSystem.GetTelemetryActionState();
                        pkt.Eoc.IsGrabbed = EocBreakoutSystem.IsGrabbed;
                        pkt.Eoc.IsDashing = EocBreakoutSystem.IsDashing;
                        pkt.Eoc.IsOutsideWindow = outsideWindow;
                        pkt.Eoc.EntryEdge = outsideWindow ? outEdge : EocBreakoutSystem.EntryEdge;
                        pkt.Eoc.GrabInterruptCount = EocBreakoutSystem.GrabInterruptCount;
                        pkt.Eoc.ConfusionLevel = EocBreakoutSystem.ConfusionLevel;
                        pkt.Eoc.ConfusionTimer = EocBreakoutSystem.ConfusionTimer;
                        pkt.Eoc.GagProgress = EocBreakoutSystem.GagProgress;
                        pkt.Eoc.RetchProgress = EocBreakoutSystem.RetchProgress;
                        pkt.Eoc.BubbleKind = EocBreakoutSystem.BubbleKind;
                        pkt.Eoc.BubbleFrame = EocBreakoutSystem.BubbleFrame;
                        pkt.Eoc.DizzyFrame = EocBreakoutSystem.DizzyFrame;
                        pkt.Eoc.PuffFrame = EocBreakoutSystem.PuffFrame;
                        pkt.Eoc.PuffTint = EocBreakoutSystem.PuffTint;
                        pkt.Eoc.TargetUiVx = EocBreakoutSystem.TargetUiViewport.X;
                        pkt.Eoc.TargetUiVy = EocBreakoutSystem.TargetUiViewport.Y;
                        pkt.Eoc.EatenHearts = bp.EatenHearts;
                        pkt.Eoc.PendingRestoringHearts = EocBreakoutSystem.PendingRestoringHearts;
                        pkt.Eoc.EatenManaStars = bp.EatenManaStars;
                    }
                    else
                    {
                        pkt.Eoc.ActionState = EocBreakoutSystem.GetTelemetryActionState();
                        pkt.Eoc.EatenHearts = bp.EatenHearts;
                        pkt.Eoc.EatenManaStars = bp.EatenManaStars;
                    }

                    int headIdx = FindSkeletronHead();
                    if (headIdx != -1)
                    {
                        NPC head = Main.npc[headIdx];
                        Vector2 hv = WorldToViewport(head.Center, activeScreenPos, zoom);
                        pkt.HeadActive = true;
                        pkt.HeadWhoAmI = headIdx;
                        pkt.HeadVx = hv.X;
                        pkt.HeadVy = hv.Y;
                        pkt.HeadWorldX = head.Center.X;
                        pkt.HeadWorldY = head.Center.Y;
                        pkt.HeadRot = head.rotation;
                        pkt.HeadScale = head.scale;
                        pkt.HeadLife = head.life;
                        pkt.HeadLifeMax = head.lifeMax;

                        for (int i = 0; i < Main.maxNPCs; i++)
                        {
                            NPC n = Main.npc[i];
                            if (!n.active || n.type != NPCID.SkeletronHand) continue;

                            // Official vanilla sign (NPC.cs L15683 & L15740):
                            // ai[0] > 0 = LEFT side of screen; ai[0] < 0 = RIGHT side of screen
                            HandDto targetDto = n.ai[0] > 0f ? pkt.LeftHand : pkt.RightHand;
                            Vector2 handV = WorldToViewport(n.Center, activeScreenPos, zoom);
                            targetDto.Active = true;
                            targetDto.WhoAmI = i;
                            targetDto.Side = n.ai[0];
                            targetDto.Vx = handV.X;
                            targetDto.Vy = handV.Y;
                            targetDto.WorldX = n.Center.X;
                            targetDto.WorldY = n.Center.Y;
                            targetDto.Rot = n.rotation;
                            targetDto.FlipX = n.spriteDirection == 1;
                            targetDto.Scale = n.scale;

                            // Exact vanilla BoneArm formula (Main.cs L18433-18466)
                            Vector2 vector5 = new Vector2(
                                n.position.X + n.width * 0.5f - 5f * n.ai[0],
                                n.position.Y + 20f
                            );
                            for (int j = 0; j < 2; j++)
                            {
                                float num14 = head.position.X + head.width / 2f - vector5.X;
                                float num15 = head.position.Y + head.height / 2f - vector5.Y;
                                float num16;
                                if (j == 0)
                                {
                                    num14 -= 200f * n.ai[0];
                                    num15 += 130f;
                                    float dist = MathF.Sqrt(num14 * num14 + num15 * num15);
                                    num16 = dist > 0.001f ? (92f / dist) : 0f;
                                    vector5.X += num14 * num16;
                                    vector5.Y += num15 * num16;
                                }
                                else
                                {
                                    num14 -= 50f * n.ai[0];
                                    num15 += 80f;
                                    float dist = MathF.Sqrt(num14 * num14 + num15 * num15);
                                    num16 = dist > 0.001f ? (60f / dist) : 0f;
                                    vector5.X += num14 * num16;
                                    vector5.Y += num15 * num16;
                                }

                                float rotation5 = MathF.Atan2(num15, num14) - 1.57f;
                                Vector2 bv = WorldToViewport(vector5, activeScreenPos, zoom);
                                targetDto.Bones.Add(new BoneSegDto { Vx = bv.X, Vy = bv.Y, Rot = rotation5 });

                                if (j == 0)
                                {
                                    vector5.X += num14 * num16 / 2f;
                                    vector5.Y += num15 * num16 / 2f;
                                }
                            }
                        }
                    }

                    // Skeletron Prime (Episode 3) telemetry: head + 4 arms with exact vanilla BoneArm2 math (Main.cs L18527-18560)
                    int primeHeadIdx = FindPrimeHead();
                    if (primeHeadIdx != -1)
                    {
                        NPC pHead = Main.npc[primeHeadIdx];
                        Vector2 phv = WorldToViewport(pHead.Center, activeScreenPos, zoom);
                        int pHeadFrames = Math.Max(1, Main.npcFrameCount[NPCID.SkeletronPrime]);
                        int pHeadFh = pHead.frame.Height > 0 ? pHead.frame.Height : (TextureAssets.Npc[NPCID.SkeletronPrime].Value.Height / pHeadFrames);
                        int pHeadFrameIdx = Math.Clamp(pHead.frame.Y / Math.Max(1, pHeadFh), 0, pHeadFrames - 1);

                        pkt.Prime.Active = true;
                        pkt.Prime.WhoAmI = primeHeadIdx;
                        pkt.Prime.Vx = phv.X;
                        pkt.Prime.Vy = phv.Y;
                        pkt.Prime.WorldX = pHead.Center.X;
                        pkt.Prime.WorldY = pHead.Center.Y;
                        pkt.Prime.Rot = pHead.rotation;
                        pkt.Prime.Scale = pHead.scale;
                        pkt.Prime.Frame = pHeadFrameIdx;
                        pkt.Prime.Life = pHead.life;
                        pkt.Prime.LifeMax = pHead.lifeMax;
                        pkt.Prime.Spinning = pHead.ai[1] == 1f || pHead.ai[1] == 2f || PrimeHeadSpin;

                        for (int i = 0; i < Main.maxNPCs; i++)
                        {
                            NPC arm = Main.npc[i];
                            if (!arm.active) continue;
                            int armKind = PrimeGlobalNPC.ArmKindFromType(arm.type);
                            if (armKind < 0) continue;

                            Vector2 av = WorldToViewport(arm.Center, activeScreenPos, zoom);
                            int aFrames = Math.Max(1, Main.npcFrameCount[arm.type]);
                            int aFh = arm.frame.Height > 0 ? arm.frame.Height : (TextureAssets.Npc[arm.type].Value.Height / aFrames);
                            int aFrameIdx = Math.Clamp(arm.frame.Y / Math.Max(1, aFh), 0, aFrames - 1);

                            var armDto = new PrimeArmDto
                            {
                                Active = true,
                                WhoAmI = i,
                                Kind = armKind,
                                Side = arm.ai[0],
                                Vx = av.X,
                                Vy = av.Y,
                                WorldX = arm.Center.X,
                                WorldY = arm.Center.Y,
                                Rot = arm.rotation,
                                Frame = aFrameIdx,
                                FlipX = arm.spriteDirection == 1,
                                Scale = arm.scale
                            };

                            // Exact vanilla BoneArm2 formula (Terraria 1.4 Main.cs L18527-18560)
                            Vector2 v7 = new Vector2(
                                arm.position.X + arm.width * 0.5f - 5f * arm.ai[0],
                                arm.position.Y + 20f
                            );
                            for (int k = 0; k < 2; k++)
                            {
                                float num21 = pHead.position.X + pHead.width / 2f - v7.X;
                                float num22 = pHead.position.Y + pHead.height / 2f - v7.Y;
                                float num23;
                                if (k == 0)
                                {
                                    num21 -= 200f * arm.ai[0];
                                    num22 += 130f;
                                    float dist = MathF.Sqrt(num21 * num21 + num22 * num22);
                                    num23 = dist > 0.001f ? (92f / dist) : 0f;
                                    v7.X += num21 * num23;
                                    v7.Y += num22 * num23;
                                }
                                else
                                {
                                    num21 -= 50f * arm.ai[0];
                                    num22 += 80f;
                                    float dist = MathF.Sqrt(num21 * num21 + num22 * num22);
                                    num23 = dist > 0.001f ? (60f / dist) : 0f;
                                    v7.X += num21 * num23;
                                    v7.Y += num22 * num23;
                                }

                                float rot7 = MathF.Atan2(num22, num21) - 1.57f;
                                Vector2 bv = WorldToViewport(v7, activeScreenPos, zoom);
                                armDto.Bones.Add(new BoneSegDto { Vx = bv.X, Vy = bv.Y, Rot = rot7 });

                                if (k == 0)
                                {
                                    v7.X += num21 * num23 / 2f;
                                    v7.Y += num22 * num23 / 2f;
                                }
                            }

                            pkt.Prime.Arms.Add(armDto);
                        }
                    }

                    // Mirror Boss cursed skulls + thrown DesktopFileProjectiles + spat Mana Stars + real Servants seamlessly across borders!
                    if (OverlayOwnsDraw)
                    {
                        int svFrames = Math.Max(1, Main.npcFrameCount[NPCID.ServantofCthulhu]);
                        for (int i = 0; i < Main.maxNPCs; i++)
                        {
                            NPC sn = Main.npc[i];
                            if (!sn.active || sn.type != NPCID.ServantofCthulhu) continue;
                            Vector2 svp = WorldToViewport(sn.Center, activeScreenPos, zoom);
                            int sfh = sn.frame.Height > 0 ? sn.frame.Height : 32;
                            int sfIdx = Math.Clamp(sn.frame.Y / Math.Max(1, sfh), 0, svFrames - 1);
                            pkt.Servants.Add(new ProjDto
                            {
                                WhoAmI = i,
                                Kind = "servant",
                                Vx = svp.X,
                                Vy = svp.Y,
                                Rot = sn.rotation,
                                Scale = sn.scale,
                                Frame = sfIdx,
                                FlipX = sn.spriteDirection == -1
                            });
                        }

                        int fileProjType = ModContent.ProjectileType<DesktopFileProjectile>();
                        int manaProjType = ModContent.ProjectileType<SpatManaStarProjectile>();
                        int heartProjType = ModContent.ProjectileType<RegurgitatedHeartProjectile>();
                        for (int i = 0; i < Main.maxProjectiles; i++)
                        {
                            Projectile pr = Main.projectile[i];
                            if (!pr.active) continue;

                            if (pr.type == ProjectileID.Skull)
                            {
                                Vector2 pv2 = WorldToViewport(pr.Center, activeScreenPos, zoom);
                                pkt.Projectiles.Add(new ProjDto
                                {
                                    WhoAmI = i,
                                    Kind = "skull",
                                    Vx = pv2.X,
                                    Vy = pv2.Y,
                                    Rot = pr.rotation,
                                    Scale = pr.scale,
                                    Frame = pr.frame % 3,
                                    FlipX = pr.spriteDirection == -1
                                });
                            }
                            else if (pr.type == fileProjType)
                            {
                                Vector2 pv2 = WorldToViewport(pr.Center, activeScreenPos, zoom);
                                pkt.Projectiles.Add(new ProjDto
                                {
                                    WhoAmI = i,
                                    Kind = "file",
                                    FileIndex = (int)pr.ai[0],
                                    Vx = pv2.X,
                                    Vy = pv2.Y,
                                    Rot = pr.rotation,
                                    Scale = 1f,
                                    Frame = 0,
                                    FlipX = false
                                });
                            }
                            else if (pr.type == manaProjType)
                            {
                                Vector2 pv2 = WorldToViewport(pr.Center, activeScreenPos, zoom);
                                pkt.Projectiles.Add(new ProjDto
                                {
                                    WhoAmI = i,
                                    Kind = "mana_star",
                                    FileIndex = 0,
                                    Vx = pv2.X,
                                    Vy = pv2.Y,
                                    Rot = pr.rotation,
                                    Scale = pr.scale,
                                    Frame = 0,
                                    FlipX = false
                                });
                            }
                            else if (pr.type == heartProjType)
                            {
                                Vector2 pv2 = WorldToViewport(pr.Center, activeScreenPos, zoom);
                                pkt.Projectiles.Add(new ProjDto
                                {
                                    WhoAmI = i,
                                    Kind = "heart",
                                    FileIndex = 0,
                                    Vx = pv2.X,
                                    Vy = pv2.Y,
                                    Rot = pr.rotation,
                                    Scale = pr.scale,
                                    Frame = pr.ai[0] > 0.5f ? 1 : 0, // 0 = red heart (ui_heart.png), 1 = golden heart (ui_heart2.png)
                                    FlipX = false
                                });
                            }
                            else if (pr.type == ProjectileID.BombSkeletronPrime)
                            {
                                Vector2 pv2 = WorldToViewport(pr.Center, activeScreenPos, zoom);
                                pkt.Projectiles.Add(new ProjDto
                                {
                                    WhoAmI = i,
                                    Kind = "prime_bomb",
                                    FileIndex = 0,
                                    Vx = pv2.X,
                                    Vy = pv2.Y,
                                    Rot = pr.rotation,
                                    Scale = pr.scale,
                                    Frame = pr.frame,
                                    FlipX = false
                                });
                            }
                            else if (pr.type == ProjectileID.DeathLaser)
                            {
                                Vector2 pv2 = WorldToViewport(pr.Center, activeScreenPos, zoom);
                                pkt.Projectiles.Add(new ProjDto
                                {
                                    WhoAmI = i,
                                    Kind = "prime_laser",
                                    FileIndex = 0,
                                    Vx = pv2.X,
                                    Vy = pv2.Y,
                                    Rot = pr.rotation,
                                    Scale = pr.scale,
                                    Frame = 0,
                                    FlipX = false
                                });
                            }
                        }
                    }

                    if (EventRing.Count > 0)
                    {
                        pkt.Events.AddRange(EventRing);
                    }
                }

                byte[] payload = JsonSerializer.SerializeToUtf8Bytes(pkt);
                _sender.Send(payload, payload.Length, _overlayEndPoint);
            }
            catch
            {
            }
        }

        public static Vector2 WorldToViewport(Vector2 worldPos)
        {
            Vector2 activeScreenPos = _hasLastNpcScreenPos ? _lastNpcScreenPos : Main.screenPosition;
            return WorldToViewport(worldPos, activeScreenPos, Main.GameViewMatrix.ZoomMatrix);
        }

        public static Vector2 ViewportToWorld(Vector2 vpPos)
        {
            Vector2 activeScreenPos = _hasLastNpcScreenPos ? _lastNpcScreenPos : Main.screenPosition;
            Matrix invZoom = Matrix.Invert(Main.GameViewMatrix.ZoomMatrix);
            return Vector2.Transform(vpPos, invZoom) + activeScreenPos;
        }

        private static Vector2 WorldToViewport(Vector2 worldPos, Vector2 screenPos, Matrix zoomMatrix)
        {
            return Vector2.Transform(worldPos - screenPos, zoomMatrix);
        }
    }
}
