using System;
using System.Collections.Generic;
using Microsoft.Xna.Framework;
using Microsoft.Xna.Framework.Graphics;
using ReLogic.Content;
using Terraria;
using Terraria.Audio;
using Terraria.DataStructures;
using Terraria.GameContent;
using Terraria.ID;
using Terraria.ModLoader;
using Terraria.UI;
using TerrariaChaosLab.Projectiles;

namespace TerrariaChaosLab.Systems
{
    public enum EocActionState
    {
        Vanilla = 0,
        Phase2IntroPause = 1,
        EatHeartApproach = 2,
        EatHeartChomp = 3,
        EatManaApproach = 4,
        EatManaGag = 5,
        SpitMana = 6,
        DashWindup = 7,
        Dashing = 8,
        MouseGrabbed = 9,
        Flung = 10,
        Confused = 11,
        Recycled = 12,
        BorderRamWindup = 13,
        BorderRamming = 14,
        Retching = 15,
        EatWeaponApproach = 16,
        EatWeaponClang = 17,
        BiteTitleBar = 18,
        SpitServants = 19,
        ThinkHeartBubble = 20,
        EatManaBurstApproach = 21,
        EatManaBurstChomp = 22,
        SpitManaBurst = 23,
        HeartDashPause = 24,
        HeartDashPass = 25
    }

    /// <summary>
    /// Core director &amp; physics controller for Episode 2: Eye of Cthulhu Breakout.
    /// Supports both standalone in-window play and seamless cross-window control via Windows DesktopOverlay UDP.
    ///
    /// Flow:
    /// 1. Player fights Phase 1 normally until EoC enters Phase 2 (ai[0] == 3).
    /// 2. EoC flies up to Terraria's top-right Heart UI and chomps hearts (real statLifeMax2 drop + EoC heal).
    /// 3. EoC bites a top-right Mana Star UI, gags in disgust, and spits it straight at the player (NO homing!).
    /// 4. EoC plays its dash roar and charges the player -> player can grab &amp; drag EoC away with the mouse!
    /// 5. Repeated drag-interrupts escalate EoC's confusion (? -> ?? -> ??? staring at cursor in disbelief).
    /// 6. Dragging EoC out of the window into the Windows Recycle Bin (EOC_RECYCLE_BIN) makes it vanish instantly.
    /// </summary>
    public class EocBreakoutSystem : ModSystem
    {
        // Configurable behavior knobs (tuned so dashes are dramatic yet easy to grab on camera!)
        // Disabled by default because DesktopOverlay's Num * director waits for Phase 2 + Servants cleared -> bites bow!
        public static bool AutoDirectorEnabled { get; set; } = false;
        public static int DefaultHeartsToEat { get; set; } = 2;
        public static float GrabHitRadiusPx { get; set; } = 128f;
        public static float ManaSpitSpeed { get; set; } = 13.5f;
        public static float DashSpeed { get; set; } = 12.2f;

        // Runtime state
        public static EocActionState State { get; private set; } = EocActionState.Vanilla;
        public static bool Phase2SequenceStarted { get; private set; }
        public static int GrabInterruptCount { get; private set; }
        public static int ConfusionLevel { get; private set; }
        public static int ConfusionTimer { get; private set; }
        public static float GagProgress { get; private set; }
        public static float RetchProgress { get; private set; }
        public static float BodyScaleX { get; private set; } = 1f;
        public static float BodyScaleY { get; private set; } = 1f;
        public static string BubbleKind { get; private set; } = "none";
        public static int BubbleFrame { get; private set; } = -1;
        public static int DizzyFrame { get; private set; } = -1;
        public static int PuffFrame { get; private set; } = -1;
        public static string PuffTint { get; private set; } = "green";
        public static bool IsGrabbed => State == EocActionState.MouseGrabbed;
        public static bool IsDashing => State == EocActionState.Dashing || State == EocActionState.BorderRamming;
        public static int PendingRestoringHearts { get; private set; }
        public static string EntryEdge { get; private set; } = "none";

        // Custom 2x pixel-art sprite sheets (TerrariaChaosLab/Assets/Textures/*.png)
        public static Asset<Texture2D> TexBubbleRetch { get; private set; }
        public static Asset<Texture2D> TexBubbleDisgust { get; private set; }
        public static Asset<Texture2D> TexBubbleConfused { get; private set; }
        public static Asset<Texture2D> TexBubbleThinkHeart { get; private set; }
        public static Asset<Texture2D> TexBubbleThinkMana { get; private set; }
        public static Asset<Texture2D> TexDizzyRing { get; private set; }
        public static Asset<Texture2D> TexRetchPuff { get; private set; }

        // Overlay control state synced from UDP
        public static bool OverlayEocTakeover { get; private set; }
        public static bool OverlayEocMouseGrabbed { get; private set; }
        public static bool OverlaySuppressInnerBounce { get; private set; }
        public static Vector2 OverlayTargetViewport { get; private set; }
        public static Vector2 OverlayTargetWorld { get; private set; }
        public static float OverlayTargetRot { get; private set; }

        // Target UI slot being bitten right now (for telemetry + heart/mana panic shake)
        public static int TargetHeartIndex { get; private set; } = -1;
        public static int TargetManaIndex { get; private set; } = -1;
        public static Vector2 TargetUiViewport { get; private set; }

        // Draw EoC in Mod UI layer above top-right hearts/mana or top-left hotbar when DesktopOverlay is NOT active
        public static bool ModUiOwnsEocDraw =>
            !BreakoutBridgeSystem.OverlayOwnsDraw &&
            (State == EocActionState.EatHeartApproach ||
             State == EocActionState.EatHeartChomp ||
             State == EocActionState.EatManaApproach ||
             State == EocActionState.EatManaGag ||
             State == EocActionState.SpitMana ||
             State == EocActionState.EatWeaponApproach ||
             State == EocActionState.EatWeaponClang ||
             State == EocActionState.ThinkHeartBubble ||
             State == EocActionState.EatManaBurstApproach ||
             State == EocActionState.EatManaBurstChomp ||
             State == EocActionState.SpitManaBurst ||
             State == EocActionState.HeartDashPause ||
             State == EocActionState.HeartDashPass);

        // Optional local director keybinds (for standalone testing & rapid recording retries)
        public static ModKeybind KeyForcePhase2 { get; private set; }
        public static ModKeybind KeyEatHearts { get; private set; }
        public static ModKeybind KeyEatManaSpit { get; private set; }
        public static ModKeybind KeyDashPlayer { get; private set; }
        public static ModKeybind KeyRecycleBin { get; private set; }
        public static ModKeybind KeyReset { get; private set; }
        public static ModKeybind KeyRetch { get; private set; }

        // Internal state machine timers & trackers
        private static int _stateTimer;
        private static int _heartsLeftToEat;
        private static bool _chainToManaAfterHearts;
        private static bool _grabbedByOverlay;
        private static bool _wasDashingOrChargingWhenGrabbed;
        private static Vector2 _dashDirection = Vector2.UnitY;
        private static Vector2 _prevGrabWorldPos;
        private static Vector2 _smoothedDragVelWorld;
        private static Vector2 _grabOffsetWorld;
        private static int _localReleaseGraceTicks;
        private static float _prevVanillaAi1;
        private static bool _vanillaDashSoundDetected;
        private static bool _hoveringEocForGrab;
        private static int _recycledTelemetryTicks;
        private static int _lastTrackedEocWhoAmI = -1;
        private static readonly Stack<bool> _eatenHeartGoldenStack = new Stack<bool>();
        private static int _shakeCooldownTicks;
        private static int _shakeReversalCount;
        private static int _shakeWindowTicks;
        private static int _lastShakeSign;
        private static bool _flungStartedInsideWindow;
        private static bool _slammedThisFling;
        private static int _entryEdgeCode;
        private static bool _borderRamBreached;
        private static int _ticksSinceBreach;
        private static int _queuedRetchHearts;
        private static int _retchHeartsRemaining;
        private static float _flingPeakSpeed;
        private static int _puffTimer;
        private static float _bubblePopScale = 1f;
        private const int StolenHotbarSlot = 4; // 5th hotbar slot (0-based index 4) for clear visibility!
        private static int _bittenHotbarSlot = -1;
        private static int _bittenHotbarShakeTicks;
        private static readonly Vector2[] _hotbarSlotVp = new Vector2[10];
        private static int _titleBiteCount;
        private static int _servantsSpitCount;
        private static float _servantSpitSideSign = 1f;
        private static Item _stolenSlot0Item;
        private static int _droppedBowItemIdx = -1;
        private static bool _hasStolenSlot0;
        private static int _manaBurstLeft;
        private static int _manaShotsFired;
        private static bool _chainToHeartAfterMana = true;
        private static int _heartDashPassIdx;
        private static Vector2 _heartDashEntryVp;
        private static Vector2 _heartDashDirVp;
        private static bool _heartPassAteThisPass;
        private static Vector2 _heartPassTargetWorld;
        private static int _confusedShownCount;

        public override void Load()
        {
            if (Main.dedServ) return;

            On_ItemSlot.Draw_SpriteBatch_ItemArray_int_int_Vector2_Color += Hook_ItemSlotDrawCapture;

            TexBubbleRetch = ModContent.Request<Texture2D>("TerrariaChaosLab/Assets/Textures/BubbleRetch");
            TexBubbleDisgust = ModContent.Request<Texture2D>("TerrariaChaosLab/Assets/Textures/BubbleDisgust");
            TexBubbleConfused = ModContent.Request<Texture2D>("TerrariaChaosLab/Assets/Textures/BubbleConfused");
            TexBubbleThinkHeart = ModContent.Request<Texture2D>("TerrariaChaosLab/Assets/Textures/BubbleThinkHeart");
            TexBubbleThinkMana = ModContent.Request<Texture2D>("TerrariaChaosLab/Assets/Textures/BubbleThinkMana");
            TexDizzyRing = ModContent.Request<Texture2D>("TerrariaChaosLab/Assets/Textures/EocDizzyRing");
            TexRetchPuff = ModContent.Request<Texture2D>("TerrariaChaosLab/Assets/Textures/EocRetchPuff");

            KeyForcePhase2 = KeybindLoader.RegisterKeybind(Mod, "EocForcePhase2", "Insert");
            KeyEatHearts = KeybindLoader.RegisterKeybind(Mod, "EocEatHearts", "Home");
            KeyEatManaSpit = KeybindLoader.RegisterKeybind(Mod, "EocEatManaSpit", "Delete");
            KeyDashPlayer = KeybindLoader.RegisterKeybind(Mod, "EocDashPlayer", "End");
            KeyRecycleBin = KeybindLoader.RegisterKeybind(Mod, "EocRecycleBin", "OemOpenBrackets");
            KeyReset = KeybindLoader.RegisterKeybind(Mod, "EocReset", "OemCloseBrackets");
            KeyRetch = KeybindLoader.RegisterKeybind(Mod, "EocRetch", "OemSemicolon");
        }

        public override void Unload()
        {
            RestoreStolenSlot0(Main.LocalPlayer);
            On_ItemSlot.Draw_SpriteBatch_ItemArray_int_int_Vector2_Color -= Hook_ItemSlotDrawCapture;
            TexBubbleRetch = null;
            TexBubbleDisgust = null;
            TexBubbleConfused = null;
            TexBubbleThinkHeart = null;
            TexBubbleThinkMana = null;
            TexDizzyRing = null;
            TexRetchPuff = null;

            KeyForcePhase2 = null;
            KeyEatHearts = null;
            KeyEatManaSpit = null;
            KeyDashPlayer = null;
            KeyRecycleBin = null;
            KeyReset = null;
            KeyRetch = null;
            ResetRuntimeInternal();
            ResourceUiOverlay.ClearAllCaches();
        }

        public override void OnWorldUnload()
        {
            RestoreStolenSlot0(Main.LocalPlayer);
            ResetRuntimeInternal();
            ResourceUiOverlay.ClearAllCaches();
        }

        private static void ResetRuntimeInternal()
        {
            State = EocActionState.Vanilla;
            Phase2SequenceStarted = false;
            GrabInterruptCount = 0;
            ConfusionLevel = 0;
            ConfusionTimer = 0;
            GagProgress = 0f;
            RetchProgress = 0f;
            BodyScaleX = 1f;
            BodyScaleY = 1f;
            BubbleKind = "none";
            BubbleFrame = -1;
            DizzyFrame = -1;
            PuffFrame = -1;
            PuffTint = "green";
            OverlayEocTakeover = false;
            OverlayEocMouseGrabbed = false;
            OverlaySuppressInnerBounce = false;
            TargetHeartIndex = -1;
            TargetManaIndex = -1;
            TargetUiViewport = Vector2.Zero;
            _stateTimer = 0;
            _heartsLeftToEat = 0;
            _chainToManaAfterHearts = false;
            _grabbedByOverlay = false;
            _wasDashingOrChargingWhenGrabbed = false;
            _prevGrabWorldPos = Vector2.Zero;
            _smoothedDragVelWorld = Vector2.Zero;
            _grabOffsetWorld = Vector2.Zero;
            _localReleaseGraceTicks = 0;
            _prevVanillaAi1 = 0f;
            _vanillaDashSoundDetected = false;
            _hoveringEocForGrab = false;
            _recycledTelemetryTicks = 0;
            _lastTrackedEocWhoAmI = -1;
            PendingRestoringHearts = 0;
            EntryEdge = "none";
            _eatenHeartGoldenStack.Clear();
            _shakeCooldownTicks = 0;
            _shakeReversalCount = 0;
            _shakeWindowTicks = 0;
            _lastShakeSign = 0;
            _flungStartedInsideWindow = false;
            _slammedThisFling = false;
            _entryEdgeCode = 0;
            _borderRamBreached = false;
            _ticksSinceBreach = 0;
            _queuedRetchHearts = 0;
            _retchHeartsRemaining = 0;
            _flingPeakSpeed = 0f;
            _puffTimer = 0;
            _bubblePopScale = 1f;
            _bittenHotbarSlot = -1;
            _bittenHotbarShakeTicks = 0;
            _titleBiteCount = 0;
            _servantsSpitCount = 0;
            _manaBurstLeft = 0;
            _manaShotsFired = 0;
            _chainToHeartAfterMana = true;
            _heartDashPassIdx = 0;
            _heartPassAteThisPass = false;
            _confusedShownCount = 0;
        }

        private static void RestoreStolenSlot0(Player player)
        {
            if (!_hasStolenSlot0) return;

            try
            {
                if (_droppedBowItemIdx >= 0 && _droppedBowItemIdx < Main.maxItems)
                {
                    Item ground = Main.item[_droppedBowItemIdx];
                    if (ground != null && ground.active && _stolenSlot0Item != null && ground.type == _stolenSlot0Item.type)
                    {
                        ground.TurnToAir();
                        ground.active = false;
                    }
                }

                if (player != null && player.active && _stolenSlot0Item != null && !_stolenSlot0Item.IsAir && player.inventory[StolenHotbarSlot].IsAir)
                {
                    player.inventory[StolenHotbarSlot] = _stolenSlot0Item.Clone();
                }
            }
            catch { }
            finally
            {
                _hasStolenSlot0 = false;
                _stolenSlot0Item = null;
                _droppedBowItemIdx = -1;
            }
        }

        private void Hook_ItemSlotDrawCapture(On_ItemSlot.orig_Draw_SpriteBatch_ItemArray_int_int_Vector2_Color orig, SpriteBatch spriteBatch, Item[] inv, int context, int slot, Vector2 position, Color lightColor)
        {
            if (inv == Main.LocalPlayer?.inventory && slot >= 0 && slot < 10 &&
                (context == ItemSlot.Context.HotbarItem || context == ItemSlot.Context.InventoryItem))
            {
                Vector2 uiCenter = position + new Vector2(22f, 22f);
                _hotbarSlotVp[slot] = Vector2.Transform(uiCenter, Main.UIScaleMatrix);

                if (_bittenHotbarShakeTicks > 0 && slot == _bittenHotbarSlot)
                {
                    float t = Main.GameUpdateCount * 1.4f;
                    float amp = MathHelper.Clamp(_bittenHotbarShakeTicks / 28f, 0f, 1f) * 6.5f;
                    position += new Vector2(MathF.Sin(t * 2.1f) * amp, MathF.Cos(t * 1.7f) * amp - amp * 0.45f);
                }
            }
            orig(spriteBatch, inv, context, slot, position, lightColor);
        }

        public static bool HasCustomBodyTransform()
        {
            return MathF.Abs(BodyScaleX - 1f) > 0.01f ||
                   MathF.Abs(BodyScaleY - 1f) > 0.01f ||
                   RetchProgress > 0.01f ||
                   GagProgress > 0.01f;
        }

        private static void ClearVisualFx()
        {
            BubbleKind = "none";
            BubbleFrame = -1;
            DizzyFrame = -1;
            BodyScaleX = MathHelper.Lerp(BodyScaleX, 1f, 0.25f);
            BodyScaleY = MathHelper.Lerp(BodyScaleY, 1f, 0.25f);
            RetchProgress = MathHelper.Lerp(RetchProgress, 0f, 0.2f);
        }

        private static void TriggerMouthPuff(string tint)
        {
            PuffTint = tint;
            _puffTimer = 16; // 4 frames x 4 ticks each
            PuffFrame = 0;
        }

        public static string GetTelemetryActionState()
        {
            if (_recycledTelemetryTicks > 0 && FindEoc() == -1)
                return "Recycled";
            return State.ToString();
        }

        public static void ClearOverlayControlFlags()
        {
            OverlayEocTakeover = false;
            OverlaySuppressInnerBounce = false;
            if (OverlayEocMouseGrabbed)
            {
                OverlayEocMouseGrabbed = false;
                if (State == EocActionState.MouseGrabbed && _grabbedByOverlay)
                {
                    int idx = FindEoc();
                    if (idx != -1)
                        ReleaseMouseGrab(Main.npc[idx], Vector2.Zero);
                    else
                        State = EocActionState.Vanilla;
                }
            }
        }

        public static void SyncOverlayControl(OverlayToTmlPacket pkt)
        {
            OverlayEocTakeover = pkt.EocTakeover;
            OverlaySuppressInnerBounce = pkt.EocSuppressBounce;
            OverlayTargetViewport = new Vector2(pkt.TargetEocVx, pkt.TargetEocVy);
            OverlayTargetWorld = BreakoutBridgeSystem.ViewportToWorld(OverlayTargetViewport);
            OverlayTargetRot = pkt.TargetEocRot;

            bool wantGrab = pkt.EocMouseGrabbed;
            int eocIdx = FindEoc();

            if (wantGrab && !OverlayEocMouseGrabbed)
            {
                OverlayEocMouseGrabbed = true;
                if (eocIdx != -1)
                    BeginMouseGrab(Main.npc[eocIdx], fromOverlay: true);
            }
            else if (!wantGrab && OverlayEocMouseGrabbed)
            {
                OverlayEocMouseGrabbed = false;
                if (State == EocActionState.MouseGrabbed && _grabbedByOverlay && eocIdx != -1)
                {
                    Vector2 flingWorld = ViewportVelToWorldVel(new Vector2(pkt.TargetEocVelVx, pkt.TargetEocVelVy));
                    ReleaseMouseGrab(Main.npc[eocIdx], flingWorld);
                }
            }
            else if (wantGrab && State == EocActionState.MouseGrabbed && !_grabbedByOverlay)
            {
                // Seamless border handoff: local in-window grab promoted to Overlay global cursor grab!
                _grabbedByOverlay = true;
                _grabOffsetWorld = Vector2.Zero;
            }
        }

        public static int FindEoc()
        {
            for (int i = 0; i < Main.maxNPCs; i++)
            {
                NPC n = Main.npc[i];
                if (n.active && n.type == NPCID.EyeofCthulhu)
                    return i;
            }
            return -1;
        }

        public static bool IsEocPhase2(NPC npc)
        {
            return npc != null && npc.active && npc.type == NPCID.EyeofCthulhu && npc.ai[0] >= 3f;
        }

        public static bool ShouldBlockItemUseForGrab()
        {
            return State == EocActionState.MouseGrabbed;
        }

        public static bool ShouldSuppressContactDamage()
        {
            return State == EocActionState.MouseGrabbed ||
                   State == EocActionState.Flung ||
                   State == EocActionState.Retching ||
                   State == EocActionState.Confused ||
                   State == EocActionState.EatHeartApproach ||
                   State == EocActionState.EatHeartChomp ||
                   State == EocActionState.EatManaApproach ||
                   State == EocActionState.EatManaGag ||
                   State == EocActionState.SpitMana ||
                   State == EocActionState.EatWeaponApproach ||
                   State == EocActionState.EatWeaponClang ||
                   State == EocActionState.BiteTitleBar ||
                   State == EocActionState.SpitServants ||
                   State == EocActionState.ThinkHeartBubble ||
                   State == EocActionState.EatManaBurstApproach ||
                   State == EocActionState.EatManaBurstChomp ||
                   State == EocActionState.SpitManaBurst ||
                   State == EocActionState.HeartDashPause ||
                   State == EocActionState.HeartDashPass;
        }

        // =========================================================================
        // PUBLIC DIRECTOR FUNCTIONS (called by UDP commands, AutoDirector, or Keybinds)
        // =========================================================================

        public static NPC SpawnEoc(Player player)
        {
            int idx = FindEoc();
            if (idx != -1)
                return Main.npc[idx];

            Main.dayTime = false;
            Main.time = 16200.0;

            var source = new EntitySource_Misc("EocBreakout");
            int spawnX = (int)player.Center.X;
            int spawnY = (int)(player.Center.Y - 360f);
            idx = NPC.NewNPC(source, spawnX, spawnY, NPCID.EyeofCthulhu);
            if (idx >= 0 && idx < Main.maxNPCs)
            {
                NPC eoc = Main.npc[idx];
                eoc.target = player.whoAmI;
                eoc.timeLeft = 7200;
                SoundEngine.PlaySound(SoundID.Roar, player.Center);
                return eoc;
            }
            return null;
        }

        /// <summary>
        /// Spawns Eye of Cthulhu in Phase 1 right above the Phase 2 HP threshold (Expert: 65%, Classic: 50%),
        /// so the player can shoot it into Phase 2 naturally and clear the spawned Servants before Act 1 begins!
        /// </summary>
        public static void SpawnPrePhase2(Player player)
        {
            int idx = FindEoc();
            NPC eoc = idx != -1 ? Main.npc[idx] : SpawnEoc(player);
            if (eoc == null || !eoc.active) return;

            float p2Ratio = Main.expertMode ? 0.65f : 0.50f;
            eoc.life = Math.Clamp((int)(eoc.lifeMax * (p2Ratio + 0.06f)), 1, eoc.lifeMax);
            eoc.ai[0] = 0f;
            eoc.ai[1] = 0f;
            eoc.ai[2] = 0f;
            eoc.ai[3] = 0f;
            eoc.netUpdate = true;

            Phase2SequenceStarted = false;
            State = EocActionState.Vanilla;
            _stateTimer = 0;
            BreakoutBridgeSystem.PushBorderEvent("eoc_pre_phase2", eoc.Center, 1f);
        }

        /// <summary>
        /// Immediately pushes Eye of Cthulhu into Phase 2 (open toothed mouth) for rapid recording/testing.
        /// </summary>
        public static void ForceEnterPhase2(Player player)
        {
            int idx = FindEoc();
            NPC eoc = idx != -1 ? Main.npc[idx] : SpawnEoc(player);
            if (eoc == null || !eoc.active) return;

            eoc.life = Math.Min(eoc.life, Math.Max(1, (int)(eoc.lifeMax * 0.45f)));
            eoc.ai[0] = 3f;
            eoc.ai[1] = 0f;
            eoc.ai[2] = 0f;
            eoc.ai[3] = 0f;
            eoc.netUpdate = true;

            SoundEngine.PlaySound(SoundID.ForceRoar, eoc.Center);
            SpawnBurstDust(eoc.Center, 30, DustID.Blood, 6f);
            BreakoutBridgeSystem.PushBorderEvent("eoc_phase2", eoc.Center, 1f);
        }

        /// <summary>
        /// Commands Phase 2 Eye of Cthulhu to fly up to Terraria's top-right Heart UI and eat hearts.
        /// </summary>
        public static void StartEatHearts(int count = 3, bool chainToManaAfter = false)
        {
            int idx = FindEoc();
            if (idx == -1) return;

            NPC eoc = Main.npc[idx];
            EnsurePhase2VisualState(eoc);

            _heartsLeftToEat = Math.Max(1, count);
            _chainToManaAfterHearts = chainToManaAfter;
            TargetManaIndex = -1;
            GagProgress = 0f;
            ConfusionLevel = 0;
            ConfusionTimer = 0;

            if (!AcquireNextHeartTarget())
            {
                if (chainToManaAfter)
                    StartEatManaAndSpit();
                else
                    TriggerDashAtPlayer(eoc, Main.LocalPlayer);
                return;
            }

            State = EocActionState.EatHeartApproach;
            _stateTimer = 0;
        }

        /// <summary>
        /// Commands Phase 2 Eye of Cthulhu to fly to the top-right Mana Star UI, eat one star,
        /// gag in disgust, and spit it straight toward the player (strictly NO homing!).
        /// </summary>
        public static void StartEatManaAndSpit()
        {
            int idx = FindEoc();
            if (idx == -1) return;

            NPC eoc = Main.npc[idx];
            EnsurePhase2VisualState(eoc);

            TargetHeartIndex = -1;
            _heartsLeftToEat = 0;
            _chainToManaAfterHearts = false;
            GagProgress = 0f;

            if (!AcquireManaTarget())
            {
                // Even if no mana star slot is visible (e.g. player has 0 mana), spit from top-right UI corner
                TargetManaIndex = -1;
                TargetUiViewport = new Vector2(Main.screenWidth - 36f, 64f);
            }

            State = EocActionState.EatManaApproach;
            _stateTimer = 0;
        }

        /// <summary>
        /// Spits a Mana Star straight toward the player's current position at launch time.
        /// STRICTLY NO HOMING — pure straight-line velocity.
        /// </summary>
        public static void SpitManaStarTowardPlayer(NPC eoc, Player player)
        {
            if (eoc == null || !eoc.active || player == null || !player.active)
                return;

            Vector2 dir = player.Center - eoc.Center;
            if (dir.LengthSquared() < 1f)
                dir = new Vector2(-1f, 0.5f);
            dir.Normalize();

            Vector2 mouthWorld = eoc.Center + dir * 48f;
            Vector2 straightVelocity = dir * ManaSpitSpeed;

            var source = new EntitySource_Misc("EocSpitMana");
            int projIdx = Projectile.NewProjectile(
                source,
                mouthWorld,
                straightVelocity,
                ModContent.ProjectileType<SpatManaStarProjectile>(),
                38,
                5f,
                Main.myPlayer,
                38f
            );
            if (projIdx >= 0 && projIdx < Main.maxProjectiles)
            {
                Main.projectile[projIdx].timeLeft = 240;
            }

            // Recoil + spit SFX + blue droplets + mouth-front spray animation!
            eoc.velocity = -dir * 4.5f;
            eoc.rotation = dir.ToRotation() - MathHelper.PiOver2;
            TriggerMouthPuff("blue");

            SoundEngine.PlaySound(SoundID.Item17 with { Volume = 1.0f, Pitch = -0.25f }, mouthWorld);
            SoundEngine.PlaySound(SoundID.Item29 with { Volume = 0.85f, Pitch = -0.35f }, mouthWorld);
            SpawnBurstDust(mouthWorld, 18, DustID.ManaRegeneration, 5.5f);
            SpawnBurstDust(mouthWorld, 10, DustID.MagicMirror, 4.5f);

            BreakoutBridgeSystem.PushBorderEvent("eoc_spit_mana", mouthWorld, 1f);
        }

        /// <summary>
        /// Triggers a loud Phase 2 dash windup + roar SFX + charge toward the player (fully grabbable by mouse!).
        /// </summary>
        public static void TriggerDashAtPlayer(NPC eoc, Player player)
        {
            if (eoc == null || !eoc.active) return;

            EnsurePhase2VisualState(eoc);
            TargetHeartIndex = -1;
            TargetManaIndex = -1;
            GagProgress = 0f;

            State = EocActionState.DashWindup;
            _stateTimer = 0;

            if (player != null && player.active)
            {
                Vector2 dir = player.Center - eoc.Center;
                if (dir.LengthSquared() > 1f)
                    _dashDirection = Vector2.Normalize(dir);
            }
        }

        /// <summary>
        /// Grabs Eye of Cthulhu with the mouse cursor (either inside the game window or via Windows DesktopOverlay).
        /// </summary>
        public static void BeginMouseGrab(NPC eoc, bool fromOverlay)
        {
            if (eoc == null || !eoc.active) return;

            if (State == EocActionState.MouseGrabbed && _grabbedByOverlay == fromOverlay)
                return;

            EnsurePhase2VisualState(eoc);

            bool wasInterruptible =
                State == EocActionState.Dashing ||
                State == EocActionState.DashWindup ||
                State == EocActionState.BorderRamming ||
                State == EocActionState.BorderRamWindup ||
                State == EocActionState.HeartDashPass ||
                State == EocActionState.HeartDashPause ||
                State == EocActionState.Confused ||
                State == EocActionState.Flung ||
                State == EocActionState.Retching ||
                _vanillaDashSoundDetected ||
                (State == EocActionState.Vanilla && eoc.ai[0] >= 3f);

            _wasDashingOrChargingWhenGrabbed = wasInterruptible;
            _grabbedByOverlay = fromOverlay;
            if (fromOverlay)
                OverlayEocMouseGrabbed = true;
            _localReleaseGraceTicks = 0;
            _shakeReversalCount = 0;
            _shakeWindowTicks = 0;
            _lastShakeSign = 0;
            _queuedRetchHearts = 0;
            _flingPeakSpeed = 0f;
            EntryEdge = "none";
            BubbleKind = "none";
            BubbleFrame = -1;
            DizzyFrame = -1;
            TargetHeartIndex = -1;
            TargetManaIndex = -1;
            GagProgress = 0f;

            Vector2 cursorWorld = fromOverlay ? OverlayTargetWorld : Main.MouseWorld;
            _grabOffsetWorld = fromOverlay ? Vector2.Zero : Vector2.Clamp(eoc.Center - cursorWorld, new Vector2(-42f), new Vector2(42f));
            _prevGrabWorldPos = eoc.Center;
            _smoothedDragVelWorld = Vector2.Zero;

            State = EocActionState.MouseGrabbed;
            _stateTimer = 0;
            eoc.velocity = Vector2.Zero;

            // Comedic interrupted grab SFX
            SoundEngine.PlaySound(SoundID.Grab with { Volume = 1.0f, Pitch = -0.15f }, eoc.Center);
            SoundEngine.PlaySound(SoundID.NPCHit1 with { Volume = 0.7f, Pitch = 0.45f }, eoc.Center);
            BreakoutBridgeSystem.PushBorderEvent("eoc_grabbed", eoc.Center, GrabInterruptCount + 1);
        }

        /// <summary>
        /// Releases Eye of Cthulhu from the mouse cursor with fling momentum, escalating its "懵逼" (confused) state!
        /// </summary>
        public static void ReleaseMouseGrab(NPC eoc, Vector2 flingWorldVel)
        {
            if (eoc == null || !eoc.active)
            {
                State = EocActionState.Vanilla;
                return;
            }

            Vector2 launchVel = flingWorldVel.LengthSquared() > 0.25f ? flingWorldVel : _smoothedDragVelWorld;
            float maxSpeed = 24f;
            if (launchVel.Length() > maxSpeed)
                launchVel = Vector2.Normalize(launchVel) * maxSpeed;

            eoc.velocity = launchVel;
            _grabbedByOverlay = false;
            OverlayEocMouseGrabbed = false;

            if (_wasDashingOrChargingWhenGrabbed)
            {
                GrabInterruptCount++;
                _wasDashingOrChargingWhenGrabbed = false;
            }

            State = EocActionState.Flung;
            _stateTimer = 0;
            _slammedThisFling = false;
            _flingPeakSpeed = eoc.velocity.Length();
            _flungStartedInsideWindow = !IsOutsideViewport(BreakoutBridgeSystem.WorldToViewport(eoc.Center), out _, out _);

            SoundEngine.PlaySound(SoundID.Item1 with { Volume = 0.85f, Pitch = 0.25f }, eoc.Center);
            BreakoutBridgeSystem.PushBorderEvent("eoc_released", eoc.Center, GrabInterruptCount);
        }

        /// <summary>
        /// Stops EoC mid-air to perform the comedic "stop -> dizzy -> heave with pixel 呕 bubble -> spit eaten heart(s)" sequence!
        /// </summary>
        public static void StartRetching(NPC eoc, int heartCount = 1)
        {
            if (eoc == null || !eoc.active) return;

            EnsurePhase2VisualState(eoc);
            _retchHeartsRemaining = Math.Max(1, heartCount);
            _queuedRetchHearts = 0;
            State = EocActionState.Retching;
            _stateTimer = 0;
            _bubblePopScale = 0.35f;
            BubbleKind = "retch";
            BubbleFrame = 0;
            DizzyFrame = 0;
            eoc.velocity *= 0.2f;

            SoundEngine.PlaySound(SoundID.NPCHit1 with { Volume = 0.65f, Pitch = -0.25f }, eoc.Center);
            BreakoutBridgeSystem.PushBorderEvent("eoc_retch_start", eoc.Center, _retchHeartsRemaining);
        }

        /// <summary>
        /// Returns true if Eye of Cthulhu still has at least one eaten heart in its belly that isn't already flying back.
        /// </summary>
        public static bool CanSpitEatenHeart()
        {
            Player player = Main.LocalPlayer;
            if (player == null || !player.active)
                return false;

            int eaten = player.GetModPlayer<BreakoutPlayer>().EatenHearts;
            return (eaten - PendingRestoringHearts) > 0;
        }

        /// <summary>
        /// Shakes/slams eaten Heart UI icons back out of Eye of Cthulhu's mouth so they fly back to the top-right HP bar!
        /// </summary>
        public static int SpitOutEatenHearts(NPC eoc, int count = 1, Vector2? burstBiasDir = null, bool showCombatText = false)
        {
            if (eoc == null || !eoc.active || count <= 0)
                return 0;

            int spawned = 0;
            var source = new EntitySource_Misc("EocRegurgitateHeart");
            int projType = ModContent.ProjectileType<RegurgitatedHeartProjectile>();

            for (int i = 0; i < count; i++)
            {
                if (!CanSpitEatenHeart())
                    break;

                PendingRestoringHearts++;
                bool isGolden = _eatenHeartGoldenStack.Count > 0 && _eatenHeartGoldenStack.Pop();

                Vector2 dir = burstBiasDir ?? new Vector2(Main.rand.NextFloat(-0.85f, 0.85f), -0.8f);
                if (dir.LengthSquared() < 0.01f)
                    dir = new Vector2(0.4f, -0.9f);
                dir.Normalize();

                Vector2 vel = dir.RotatedBy(Main.rand.NextFloat(-0.35f, 0.35f)) * Main.rand.NextFloat(8.5f, 12.5f);
                Vector2 spawnPos = eoc.Center + dir * 32f;

                int idx = Projectile.NewProjectile(
                    source,
                    spawnPos,
                    vel,
                    projType,
                    0,
                    0f,
                    Main.myPlayer,
                    isGolden ? 1f : 0f,
                    0f
                );
                if (idx >= 0 && idx < Main.maxProjectiles)
                {
                    Main.projectile[idx].timeLeft = 180;
                    spawned++;
                }
                else
                {
                    PendingRestoringHearts = Math.Max(0, PendingRestoringHearts - 1);
                }
            }

            if (spawned > 0)
            {
                if (showCombatText)
                    CombatText.NewText(eoc.Hitbox, Color.HotPink, "呕！", dramatic: true);
                TriggerMouthPuff("green");
                SoundEngine.PlaySound(SoundID.Item17 with { Volume = 0.95f, Pitch = 0.25f }, eoc.Center);
                SoundEngine.PlaySound(SoundID.NPCHit1 with { Volume = 0.8f, Pitch = 0.35f }, eoc.Center);
                SpawnBurstDust(eoc.Center, 16, DustID.Blood, 4.5f);
                SpawnBurstDust(eoc.Center, 10, DustID.RedTorch, 4.0f);
                BreakoutBridgeSystem.PushBorderEvent("eoc_spit_heart", eoc.Center, spawned);
            }

            return spawned;
        }

        /// <summary>
        /// Completes restoration of 1 regurgitated heart once it snaps back into the top-right Heart bar.
        /// </summary>
        public static void CompleteHeartRestore(Vector2 worldPos, bool playEffects = true)
        {
            PendingRestoringHearts = Math.Max(0, PendingRestoringHearts - 1);

            if (!playEffects)
                return;

            Player player = Main.LocalPlayer;
            if (player != null && player.active)
            {
                var bp = player.GetModPlayer<BreakoutPlayer>();
                if (bp.EatenHearts > 0)
                {
                    bp.EatenHearts--;
                    ResourceUiOverlay.UnhideOneHeartSlot();
                    player.statLifeMax2 += 20;
                    player.statLife = Math.Min(player.statLifeMax2, player.statLife + 20);
                }
            }

            SoundEngine.PlaySound(SoundID.Item4 with { Volume = 0.85f, Pitch = 0.35f });
            SoundEngine.PlaySound(SoundID.Grab with { Volume = 0.8f, Pitch = 0.4f });
            SpawnBurstDust(worldPos, 14, DustID.RedTorch, 3.8f);
            BreakoutBridgeSystem.PushBorderEvent("eoc_heart_restored", worldPos, 1f);
        }

        /// <summary>
        /// Desktop-to-Window re-entry micro-reaction: when EoC is sitting outside the Terraria window on the Windows desktop,
        /// it revs up and smashes straight through the window border back inside, violently shaking the window!
        /// </summary>
        public static void StartBiteTitleBar()
        {
            int idx = FindEoc();
            if (idx == -1) return;

            EnsurePhase2VisualState(Main.npc[idx]);
            TargetHeartIndex = -1;
            TargetManaIndex = -1;
            GagProgress = 0f;
            _titleBiteCount = 0;
            State = EocActionState.BiteTitleBar;
            _stateTimer = 0;
        }

        public static void StartEatWeapon()
        {
            int idx = FindEoc();
            NPC eoc = idx != -1 ? Main.npc[idx] : SpawnEoc(Main.LocalPlayer);
            if (eoc == null || !eoc.active) return;

            Player player = Main.LocalPlayer;
            if (player == null || !player.active) return;

            EnsurePhase2VisualState(eoc);
            TargetHeartIndex = -1;
            TargetManaIndex = -1;
            GagProgress = 0f;
            _bittenHotbarSlot = StolenHotbarSlot; // 5th hotbar slot (bow!)
            Vector2 slotVp = _hotbarSlotVp[StolenHotbarSlot];
            if (slotVp.LengthSquared() < 1f)
                slotVp = Vector2.Transform(new Vector2(42f + StolenHotbarSlot * 48f, 42f), Main.UIScaleMatrix);
            TargetUiViewport = slotVp;
            State = EocActionState.EatWeaponApproach;
            _stateTimer = 0;
        }

        public static void StartManaOnlySequence(Player player)
        {
            int idx = FindEoc();
            NPC eoc = idx != -1 ? Main.npc[idx] : SpawnEoc(player);
            if (eoc == null || !eoc.active) return;

            EnsurePhase2VisualState(eoc);
            Phase2SequenceStarted = true;
            TargetHeartIndex = -1;
            TargetManaIndex = -1;
            GagProgress = 0f;
            _manaBurstLeft = 3;
            _manaShotsFired = 0;
            _chainToHeartAfterMana = false;
            _bubblePopScale = 0.35f;
            BubbleKind = "think_mana";
            BubbleFrame = 0;
            State = EocActionState.ThinkHeartBubble;
            _stateTimer = 0;
            eoc.velocity *= 0.2f;
        }

        public static void StartFullEatSequence(Player player)
        {
            int idx = FindEoc();
            NPC eoc = idx != -1 ? Main.npc[idx] : SpawnEoc(player);
            if (eoc == null || !eoc.active) return;

            EnsurePhase2VisualState(eoc);
            Phase2SequenceStarted = true;
            TargetHeartIndex = -1;
            TargetManaIndex = -1;
            GagProgress = 0f;
            _manaBurstLeft = 3;
            _manaShotsFired = 0;
            _chainToHeartAfterMana = true;
            _heartDashPassIdx = 0;
            _bubblePopScale = 0.35f;
            BubbleKind = "think_mana";
            BubbleFrame = 0;
            State = EocActionState.ThinkHeartBubble;
            _stateTimer = 0;
            eoc.velocity *= 0.2f;
        }

        public static void StartHeartDashLoop(Player player)
        {
            int idx = FindEoc();
            NPC eoc = idx != -1 ? Main.npc[idx] : SpawnEoc(player);
            if (eoc == null || !eoc.active) return;

            EnsurePhase2VisualState(eoc);
            Phase2SequenceStarted = true;
            _heartDashPassIdx = 0;
            _bubblePopScale = 0.35f;
            BubbleKind = "think_heart";
            BubbleFrame = 0;
            State = EocActionState.HeartDashPause;
            _stateTimer = 0;
            eoc.velocity *= 0.2f;
        }

        public static void StartSpitServants()
        {
            int idx = FindEoc();
            if (idx == -1) return;

            EnsurePhase2VisualState(Main.npc[idx]);
            TargetHeartIndex = -1;
            TargetManaIndex = -1;
            GagProgress = 0f;
            _servantsSpitCount = 0;
            _servantSpitSideSign = 1f; // Right edge outside window (avoids left-side Recycle Bin)
            State = EocActionState.SpitServants;
            _stateTimer = 0;
        }

        public static void TriggerBorderRamDash(NPC eoc, Player player)
        {
            if (eoc == null || !eoc.active) return;

            EnsurePhase2VisualState(eoc);
            TargetHeartIndex = -1;
            TargetManaIndex = -1;
            GagProgress = 0f;

            Vector2 eocVp = BreakoutBridgeSystem.WorldToViewport(eoc.Center);
            IsOutsideViewport(eocVp, out string edge, out int edgeCode);
            EntryEdge = edge != "none" ? edge : "left";
            _entryEdgeCode = edge != "none" ? edgeCode : 0;
            _borderRamBreached = false;
            _ticksSinceBreach = 0;

            if (player != null && player.active)
            {
                Vector2 dir = player.Center - eoc.Center;
                if (dir.LengthSquared() > 1f)
                    _dashDirection = Vector2.Normalize(dir);
            }

            State = EocActionState.BorderRamWindup;
            _stateTimer = 0;
        }

        public static bool IsOutsideViewport(Vector2 vp, out string edge, out int edgeCode)
        {
            var viewport = Main.graphics?.GraphicsDevice?.Viewport;
            int vpW = (viewport.HasValue && viewport.Value.Width > 0) ? viewport.Value.Width : Main.screenWidth;
            int vpH = (viewport.HasValue && viewport.Value.Height > 0) ? viewport.Value.Height : Main.screenHeight;

            const float pad = 20f;
            float leftOver = -pad - vp.X;
            float rightOver = vp.X - (vpW + pad);
            float topOver = -pad - vp.Y;
            float bottomOver = vp.Y - (vpH + pad);

            float maxOver = MathF.Max(MathF.Max(leftOver, rightOver), MathF.Max(topOver, bottomOver));
            if (maxOver <= 0f)
            {
                edge = "none";
                edgeCode = -1;
                return false;
            }

            if (leftOver >= rightOver && leftOver >= topOver && leftOver >= bottomOver)
            {
                edge = "left";
                edgeCode = 0;
            }
            else if (rightOver >= topOver && rightOver >= bottomOver)
            {
                edge = "right";
                edgeCode = 1;
            }
            else if (topOver >= bottomOver)
            {
                edge = "top";
                edgeCode = 2;
            }
            else
            {
                edge = "bottom";
                edgeCode = 3;
            }
            return true;
        }

        /// <summary>
        /// Enters the escalating bewildered / 懵逼 state (Level 1: ?, Level 2: ??, Level 3: ??? staring at cursor).
        /// </summary>
        public static void TriggerConfusedState(NPC eoc, int level)
        {
            if (eoc == null || !eoc.active) return;

            ConfusionLevel = Math.Clamp(level, 1, 3);
            ConfusionTimer = ConfusionLevel == 1 ? 65 : (ConfusionLevel == 2 ? 85 : 120);
            State = EocActionState.Confused;
            _stateTimer = 0;
            _bubblePopScale = 0.4f;
            BubbleKind = "confused";
            BubbleFrame = (ConfusionLevel - 1) * 2;
            DizzyFrame = ConfusionLevel >= 2 ? 0 : -1;
            BodyScaleX = 1f;
            BodyScaleY = 1f;
            RetchProgress = 0f;
            eoc.velocity *= 0.25f;

            SoundEngine.PlaySound(
                SoundID.MenuTick with { Volume = 0.9f, Pitch = ConfusionLevel == 1 ? 0.1f : (ConfusionLevel == 2 ? -0.15f : -0.35f) },
                eoc.Center
            );
            BreakoutBridgeSystem.PushBorderEvent("eoc_confused", eoc.Center, ConfusionLevel);
        }

        /// <summary>
        /// Called when the player drags Eye of Cthulhu into the Windows Desktop Recycle Bin.
        /// Instant deadpan vanish: clears the NPC and Boss HP bar immediately without gore/loot fanfare!
        /// </summary>
        public static void RecycleBinVanish(bool showChatMessage = true)
        {
            Player player = Main.LocalPlayer;
            int idx = FindEoc();
            Vector2 lastWorld = player != null ? player.Center : Vector2.Zero;

            if (idx != -1)
            {
                NPC eoc = Main.npc[idx];
                lastWorld = eoc.Center;
                eoc.active = false;
                eoc.life = 0;
                eoc.netUpdate = true;
            }

            // Quiet crisp "dropped into recycle bin" SFX — no boss explosion!
            SoundEngine.PlaySound(SoundID.Grab with { Volume = 0.95f, Pitch = -0.35f });
            SoundEngine.PlaySound(SoundID.MenuClose with { Volume = 0.9f, Pitch = -0.15f });
            BreakoutBridgeSystem.PushBorderEvent("eoc_recycled", lastWorld, 1f);

            if (showChatMessage)
                Main.NewText("克苏鲁之眼 已被移入回收站。", Color.LightGray);

            // Reset cleanly so spawning a fresh Eye of Cthulhu for the next take works immediately,
            // while keeping "Recycled" visible in telemetry for 90 ticks (~1.5s) for DesktopOverlay feedback.
            ResetRuntimeInternal();
            _recycledTelemetryTicks = 90;
        }

        /// <summary>
        /// Resets Eye of Cthulhu choreography state and optionally restores all eaten Hearts &amp; Mana Stars.
        /// </summary>
        public static void ResetEocState(Player player, bool restoreResources = true)
        {
            if (restoreResources)
                RestoreStolenSlot0(player);
            ResetRuntimeInternal();

            if (restoreResources && player != null && player.active)
            {
                var bp = player.GetModPlayer<BreakoutPlayer>();
                bp.EatenHearts = 0;
                bp.EatenManaStars = 0;
                ResourceUiOverlay.ClearHiddenSlots();

                for (int i = 0; i < Main.maxNPCs; i++)
                {
                    if (Main.npc[i].active && Main.npc[i].type == NPCID.ServantofCthulhu)
                        Main.npc[i].active = false;
                }
            }
        }

        public static void DespawnEocAndProjectiles(Player player)
        {
            ResetEocState(player, restoreResources: true);

            for (int i = 0; i < Main.maxNPCs; i++)
            {
                if (Main.npc[i].active && Main.npc[i].type == NPCID.EyeofCthulhu)
                    Main.npc[i].active = false;
            }

            int manaProjType = ModContent.ProjectileType<SpatManaStarProjectile>();
            int heartProjType = ModContent.ProjectileType<RegurgitatedHeartProjectile>();
            for (int i = 0; i < Main.maxProjectiles; i++)
            {
                if (Main.projectile[i].active && (Main.projectile[i].type == manaProjType || Main.projectile[i].type == heartProjType))
                    Main.projectile[i].active = false;
            }
        }

        // =========================================================================
        // HEART / MANA PANIC VISUAL QUERY (called by ResourceUiOverlay)
        // =========================================================================

        public static bool TryGetHeartPanicOffset(int heartIndex, out Vector2 offset, out float rotOffset, out float scaleMul)
        {
            offset = Vector2.Zero;
            rotOffset = 0f;
            scaleMul = 1f;

            if (State != EocActionState.EatHeartApproach && State != EocActionState.EatHeartChomp)
                return false;

            if (heartIndex == TargetHeartIndex)
            {
                float t = Main.GameUpdateCount * 0.9f;
                float amp = State == EocActionState.EatHeartChomp ? 4.2f : 2.2f;
                offset = new Vector2(MathF.Sin(t * 2.1f) * amp, MathF.Cos(t * 1.7f) * amp);
                rotOffset = MathF.Sin(t * 1.5f) * 0.28f;

                if (State == EocActionState.EatHeartChomp)
                {
                    float chompFrac = Math.Clamp(_stateTimer / 14f, 0f, 1f);
                    scaleMul = MathHelper.Lerp(1.15f, 0.25f, chompFrac);
                }
                return true;
            }

            // Neighboring hearts tremble nervously while watching their friend get eaten!
            if (TargetHeartIndex >= 0 && Math.Abs(heartIndex - TargetHeartIndex) <= 3)
            {
                float phase = Main.GameUpdateCount * 0.65f + heartIndex * 1.7f;
                offset = new Vector2(MathF.Sin(phase) * 1.5f - 1.5f, MathF.Cos(phase * 1.3f) * 1.1f);
                rotOffset = MathF.Sin(phase) * 0.08f;
                return true;
            }

            return false;
        }

        public static bool TryGetManaPanicOffset(int manaIndex, out Vector2 offset, out float rotOffset, out float scaleMul)
        {
            offset = Vector2.Zero;
            rotOffset = 0f;
            scaleMul = 1f;

            if (State != EocActionState.EatManaApproach && State != EocActionState.EatManaGag)
                return false;

            if (manaIndex == TargetManaIndex)
            {
                float t = Main.GameUpdateCount * 0.95f;
                offset = new Vector2(MathF.Sin(t * 2.2f) * 3.0f, MathF.Cos(t * 1.8f) * 3.0f);
                rotOffset = MathF.Sin(t * 1.6f) * 0.3f;
                return true;
            }

            return false;
        }

        // =========================================================================
        // PER-TICK UPDATE & EOC AI DRIVER (called by ModSystem + EocGlobalNPC)
        // =========================================================================

        public override void PostUpdateEverything()
        {
            if (Main.dedServ) return;

            ResourceUiOverlay.PruneStaleSlots(Main.GameUpdateCount);

            Player player = Main.LocalPlayer;
            if (player == null || !player.active || Main.gameMenu)
            {
                _hoveringEocForGrab = false;
                return;
            }

            HandleLocalKeybinds(player);

            if (_recycledTelemetryTicks > 0)
                _recycledTelemetryTicks--;
            if (_bittenHotbarShakeTicks > 0)
                _bittenHotbarShakeTicks--;

            int eocIdx = FindEoc();
            if (eocIdx == -1)
            {
                _hoveringEocForGrab = false;
                if (_lastTrackedEocWhoAmI != -1)
                {
                    // Boss vanished/died; reset sequence state so the next spawned EoC runs cleanly
                    bool keepRecycledFlag = _recycledTelemetryTicks > 0;
                    int savedRecycledTicks = _recycledTelemetryTicks;
                    ResetRuntimeInternal();
                    if (keepRecycledFlag)
                        _recycledTelemetryTicks = savedRecycledTicks;
                }
                return;
            }

            if (_lastTrackedEocWhoAmI != eocIdx)
            {
                _lastTrackedEocWhoAmI = eocIdx;
                _recycledTelemetryTicks = 0;
            }

            NPC eoc = Main.npc[eocIdx];
            UpdateLocalMouseGrabDetection(eoc, player);
        }

        private static void HandleLocalKeybinds(Player player)
        {
            if (KeyForcePhase2 != null && KeyForcePhase2.JustPressed)
            {
                ForceEnterPhase2(player);
            }
            else if (KeyEatHearts != null && KeyEatHearts.JustPressed)
            {
                StartEatHearts(DefaultHeartsToEat, chainToManaAfter: false);
            }
            else if (KeyEatManaSpit != null && KeyEatManaSpit.JustPressed)
            {
                StartEatManaAndSpit();
            }
            else if (KeyDashPlayer != null && KeyDashPlayer.JustPressed)
            {
                int idx = FindEoc();
                if (idx != -1)
                    TriggerDashAtPlayer(Main.npc[idx], player);
            }
            else if (KeyRecycleBin != null && KeyRecycleBin.JustPressed)
            {
                RecycleBinVanish();
            }
            else if (KeyReset != null && KeyReset.JustPressed)
            {
                ResetEocState(player, restoreResources: true);
            }
            else if (KeyRetch != null && KeyRetch.JustPressed)
            {
                int idx = FindEoc();
                if (idx != -1)
                    StartRetching(Main.npc[idx], 1);
            }
        }

        private static void UpdateLocalMouseGrabDetection(NPC eoc, Player player)
        {
            // Only allow mouse grabbing once EoC is in Phase 2 (or already grabbed)
            bool grabbable = IsEocPhase2(eoc) || State != EocActionState.Vanilla;
            if (!grabbable)
            {
                _hoveringEocForGrab = false;
                return;
            }

            // Compute cursor distance in viewport pixels so grab feel is consistent at any zoom
            Vector2 eocVp = BreakoutBridgeSystem.WorldToViewport(eoc.Center);
            Vector2 mouseVp = Vector2.Transform(Main.MouseScreen, Main.UIScaleMatrix);
            float distPx = Vector2.Distance(eocVp, mouseVp);
            _hoveringEocForGrab = distPx <= GrabHitRadiusPx && !Main.playerInventory;

            if (State == EocActionState.MouseGrabbed || (_hoveringEocForGrab && State != EocActionState.Vanilla))
            {
                player.mouseInterface = true;
            }

            // If DesktopOverlay is actively owning the grab, let Overlay control release/position
            if (OverlayEocMouseGrabbed)
                return;

            // Start local in-window grab ONLY when player is empty-handed (so shooting bows never accidentally grabs EoC!)
            bool emptyHand = player.HeldItem == null || player.HeldItem.IsAir;
            if (State != EocActionState.MouseGrabbed && emptyHand && _hoveringEocForGrab && Main.mouseLeft && Main.mouseLeftRelease)
            {
                BeginMouseGrab(eoc, fromOverlay: false);
                return;
            }

            // Release local in-window grab when left mouse button is released
            if (State == EocActionState.MouseGrabbed && !_grabbedByOverlay)
            {
                if (!Main.mouseLeft)
                {
                    // Tiny 3-tick grace buffer if Overlay is attached and cursor just crossed the window border
                    if (BreakoutBridgeSystem.OverlayOwnsDraw && IsCursorNearWindowEdge(Main.MouseScreen) && _localReleaseGraceTicks < 3)
                    {
                        _localReleaseGraceTicks++;
                        return;
                    }
                    ReleaseMouseGrab(eoc, _smoothedDragVelWorld);
                }
                else
                {
                    _localReleaseGraceTicks = 0;
                }
            }
        }

        private static bool IsCursorNearWindowEdge(Vector2 mouseScreen)
        {
            const float margin = 18f;
            return mouseScreen.X <= margin ||
                   mouseScreen.Y <= margin ||
                   mouseScreen.X >= Main.screenWidth - margin ||
                   mouseScreen.Y >= Main.screenHeight - margin;
        }

        /// <summary>
        /// Drives Eye of Cthulhu AI from EocGlobalNPC.PreAI.
        /// Returns true to let vanilla AI run (Phase 1 / normal combat), false when our state machine owns EoC.
        /// </summary>
        public static bool UpdateEocAI(NPC eoc)
        {
            Player player = Main.LocalPlayer;
            if (player == null || !player.active)
                return true;

            // Keep alive & free to leave window bounds once in Phase 2 or under custom/Overlay control
            if (IsEocPhase2(eoc) || State != EocActionState.Vanilla || OverlayEocTakeover || OverlayEocMouseGrabbed)
            {
                eoc.timeLeft = 7200;
                eoc.noTileCollide = true;
                eoc.netAlways = true;
            }

            // Detect vanilla Phase 2 dash roar transition so grabbing during vanilla dashes also counts as interrupting!
            if (State == EocActionState.Vanilla && IsEocPhase2(eoc))
            {
                if ((eoc.ai[1] == 2f || eoc.ai[1] == 4f) && _prevVanillaAi1 != eoc.ai[1])
                {
                    _vanillaDashSoundDetected = true;
                    BreakoutBridgeSystem.PushBorderEvent("eoc_dash_roar", eoc.Center, 1f);
                }
                else if (eoc.ai[1] == 0f)
                {
                    _vanillaDashSoundDetected = false;
                }
                _prevVanillaAi1 = eoc.ai[1];

                // Auto-start Episode 2 sequence the first time player beats EoC down to Phase 2!
                if (AutoDirectorEnabled && !Phase2SequenceStarted && !OverlayEocTakeover)
                {
                    Phase2SequenceStarted = true;
                    State = EocActionState.Phase2IntroPause;
                    _stateTimer = 0;
                    BreakoutBridgeSystem.PushBorderEvent("eoc_phase2", eoc.Center, 1f);
                }
            }

            // Direct Overlay positional takeover (when not in MouseGrabbed, e.g. custom desktop choreography)
            if (OverlayEocTakeover && State != EocActionState.MouseGrabbed)
            {
                Vector2 diff = OverlayTargetWorld - eoc.Center;
                eoc.Center += diff * 0.35f;
                eoc.velocity = Vector2.Zero;
                eoc.rotation = MathHelper.Lerp(eoc.rotation, OverlayTargetRot, 0.25f);
                return false;
            }

            if (State == EocActionState.Vanilla)
            {
                ClearVisualFx();
                UpdateMouthPuffTimer();
                return true;
            }

            _stateTimer++;
            _bubblePopScale = MathHelper.Lerp(_bubblePopScale, 1f, 0.28f);
            UpdateMouthPuffTimer();

            switch (State)
            {
                case EocActionState.Phase2IntroPause:
                    ClearVisualFx();
                    TickPhase2IntroPause(eoc, player);
                    return false;

                case EocActionState.EatHeartApproach:
                    ClearVisualFx();
                    TickEatHeartApproach(eoc, player);
                    return false;

                case EocActionState.EatHeartChomp:
                    ClearVisualFx();
                    TickEatHeartChomp(eoc, player);
                    return false;

                case EocActionState.EatManaApproach:
                    ClearVisualFx();
                    TickEatManaApproach(eoc, player);
                    return false;

                case EocActionState.EatManaGag:
                    TickEatManaGag(eoc, player);
                    return false;

                case EocActionState.SpitMana:
                    TickSpitMana(eoc, player);
                    return false;

                case EocActionState.DashWindup:
                    ClearVisualFx();
                    TickDashWindup(eoc, player);
                    return false;

                case EocActionState.Dashing:
                    ClearVisualFx();
                    TickDashing(eoc, player);
                    ClampToVisibleDesktopMargin(eoc);
                    return false;

                case EocActionState.MouseGrabbed:
                    TickMouseGrabbed(eoc);
                    return false;

                case EocActionState.Flung:
                    TickFlung(eoc);
                    ClampToVisibleDesktopMargin(eoc);
                    return false;

                case EocActionState.Retching:
                    TickRetching(eoc, player);
                    return false;

                case EocActionState.Confused:
                    TickConfused(eoc, player);
                    return false;

                case EocActionState.Recycled:
                    ClearVisualFx();
                    eoc.active = false;
                    return false;

                case EocActionState.BorderRamWindup:
                    ClearVisualFx();
                    TickBorderRamWindup(eoc, player);
                    ClampToVisibleDesktopMargin(eoc);
                    return false;

                case EocActionState.BorderRamming:
                    ClearVisualFx();
                    TickBorderRamming(eoc, player);
                    ClampToVisibleDesktopMargin(eoc);
                    return false;

                case EocActionState.EatWeaponApproach:
                    ClearVisualFx();
                    TickEatWeaponApproach(eoc, player);
                    return false;

                case EocActionState.EatWeaponClang:
                    TickEatWeaponClang(eoc, player);
                    return false;

                case EocActionState.BiteTitleBar:
                    TickBiteTitleBar(eoc, player);
                    return false;

                case EocActionState.SpitServants:
                    TickSpitServants(eoc, player);
                    return false;

                case EocActionState.ThinkHeartBubble:
                    TickThinkHeartBubble(eoc, player);
                    return false;

                case EocActionState.EatManaBurstApproach:
                    ClearVisualFx();
                    TickEatManaBurstApproach(eoc, player);
                    return false;

                case EocActionState.EatManaBurstChomp:
                    ClearVisualFx();
                    TickEatManaBurstChomp(eoc, player);
                    return false;

                case EocActionState.SpitManaBurst:
                    TickSpitManaBurst(eoc, player);
                    return false;

                case EocActionState.HeartDashPause:
                    TickHeartDashPause(eoc, player);
                    return false;

                case EocActionState.HeartDashPass:
                    ClearVisualFx();
                    TickHeartDashPass(eoc, player);
                    ClampToVisibleDesktopMargin(eoc);
                    return false;

                default:
                    return true;
            }
        }

        private static void ClampToVisibleDesktopMargin(NPC eoc)
        {
            var viewport = Main.graphics?.GraphicsDevice?.Viewport;
            int vpW = (viewport.HasValue && viewport.Value.Width > 0) ? viewport.Value.Width : Main.screenWidth;
            int vpH = (viewport.HasValue && viewport.Value.Height > 0) ? viewport.Value.Height : Main.screenHeight;

            Vector2 vp = BreakoutBridgeSystem.WorldToViewport(eoc.Center);
            float clampedX = Math.Clamp(vp.X, -135f, vpW + 108f);
            float clampedY = Math.Clamp(vp.Y, -62f, vpH + 52f);
            if (MathF.Abs(clampedX - vp.X) > 0.5f || MathF.Abs(clampedY - vp.Y) > 0.5f)
            {
                eoc.Center = BreakoutBridgeSystem.ViewportToWorld(new Vector2(clampedX, clampedY));
                if (clampedX != vp.X && MathF.Sign(eoc.velocity.X) == (clampedX < vp.X ? 1 : -1))
                    eoc.velocity.X *= 0.25f;
                if (clampedY != vp.Y && MathF.Sign(eoc.velocity.Y) == (clampedY < vp.Y ? 1 : -1))
                    eoc.velocity.Y *= 0.25f;
            }
        }

        private static void UpdateMouthPuffTimer()
        {
            if (_puffTimer > 0)
            {
                int elapsed = 16 - _puffTimer;
                PuffFrame = Math.Clamp(elapsed / 4, 0, 3);
                _puffTimer--;
                if (_puffTimer == 0)
                    PuffFrame = -1;
            }
            else
            {
                PuffFrame = -1;
            }
        }

        // =========================================================================
        // STATE TICK IMPLEMENTATIONS
        // =========================================================================

        private static void TickPhase2IntroPause(NPC eoc, Player player)
        {
            eoc.velocity *= 0.88f;
            // Dramatic stare up toward the top-right heart bar!
            if (ResourceUiOverlay.TryGetRightmostVisibleHeart(out UiSlotInfo heart))
            {
                Vector2 heartWorld = BreakoutBridgeSystem.ViewportToWorld(heart.ViewportCenter);
                FaceWorldPoint(eoc, heartWorld, 0.16f);
            }

            if (_stateTimer >= 36)
            {
                StartEatHearts(DefaultHeartsToEat, chainToManaAfter: true);
            }
        }

        private static void TickEatHeartApproach(NPC eoc, Player player)
        {
            if (TargetHeartIndex < 0 || !ResourceUiOverlay.HeartSlots.TryGetValue(TargetHeartIndex, out UiSlotInfo slot))
            {
                if (!AcquireNextHeartTarget())
                {
                    if (_chainToManaAfterHearts)
                        StartEatManaAndSpit();
                    else
                        TriggerDashAtPlayer(eoc, player);
                    return;
                }
                slot = ResourceUiOverlay.HeartSlots[TargetHeartIndex];
            }

            TargetUiViewport = slot.ViewportCenter;
            // Position EoC's mouth right over the target heart
            Vector2 targetWorld = BreakoutBridgeSystem.ViewportToWorld(slot.ViewportCenter);
            Vector2 hoverWorld = targetWorld + new Vector2(-34f, 46f);

            Vector2 toHover = hoverWorld - eoc.Center;
            float dist = toHover.Length();

            eoc.Center += toHover * (dist > 140f ? 0.16f : 0.24f);
            eoc.velocity = Vector2.Zero;
            FaceWorldPoint(eoc, targetWorld, 0.28f);

            if (dist < 24f || _stateTimer >= 36)
            {
                State = EocActionState.EatHeartChomp;
                _stateTimer = 0;
            }
        }

        private static void TickEatHeartChomp(NPC eoc, Player player)
        {
            Vector2 targetVp = TargetUiViewport;
            if (TargetHeartIndex >= 0 && ResourceUiOverlay.HeartSlots.TryGetValue(TargetHeartIndex, out UiSlotInfo slot))
                targetVp = slot.ViewportCenter;

            TargetUiViewport = targetVp;
            Vector2 targetWorld = BreakoutBridgeSystem.ViewportToWorld(targetVp);

            // Lunge directly onto the heart center on chomp
            Vector2 lungeTarget = _stateTimer < 10
                ? Vector2.Lerp(targetWorld + new Vector2(-28f, 38f), targetWorld + new Vector2(-6f, 10f), _stateTimer / 10f)
                : targetWorld + new Vector2(-18f, 26f);

            eoc.Center = Vector2.Lerp(eoc.Center, lungeTarget, 0.44f);
            eoc.velocity = Vector2.Zero;
            FaceWorldPoint(eoc, targetWorld, 0.35f);

            if (_stateTimer == 10)
            {
                ConsumeTargetHeart(eoc, player, targetWorld);
            }

            if (_stateTimer >= 20)
            {
                _heartsLeftToEat--;
                if (_heartsLeftToEat > 0 && player.statLifeMax2 > 40 && AcquireNextHeartTarget())
                {
                    State = EocActionState.EatHeartApproach;
                    _stateTimer = 0;
                }
                else if (_chainToManaAfterHearts)
                {
                    StartEatManaAndSpit();
                }
                else
                {
                    TriggerDashAtPlayer(eoc, player);
                }
            }
        }

        private static void ConsumeTargetHeart(NPC eoc, Player player, Vector2 heartWorld)
        {
            bool wasGolden = false;
            if (TargetHeartIndex >= 0)
            {
                if (ResourceUiOverlay.HeartSlots.TryGetValue(TargetHeartIndex, out UiSlotInfo info))
                    wasGolden = info.IsGolden;
                ResourceUiOverlay.HiddenHeartIndices.Add(TargetHeartIndex);
            }

            var bp = player.GetModPlayer<BreakoutPlayer>();
            if (player.statLifeMax2 > 20)
            {
                bp.EatenHearts++;
                _eatenHeartGoldenStack.Push(wasGolden);
                int newMax = Math.Max(20, player.statLifeMax2 - 20);
                int hurtDir = eoc.Center.X >= player.Center.X ? -1 : 1;

                // Trigger authentic Terraria player hurt reaction + hit SFX + red "-20" synced with eating a heart!
                if (!player.dead)
                {
                    if (player.statLife > 40)
                    {
                        BreakoutBridgeSystem.DealRealDramaDamage(
                            player,
                            20,
                            hurtDir,
                            $"{player.name} 的血条被克苏鲁之眼啃没了！",
                            allowKill: false
                        );
                    }
                    else
                    {
                        SoundEngine.PlaySound(player.Male ? SoundID.PlayerHit : SoundID.FemaleHit, player.Center);
                        CombatText.NewText(player.Hitbox, CombatText.DamagedFriendly, 20, dramatic: false);
                        player.velocity.X += hurtDir * 3.5f;
                        player.velocity.Y -= 2.0f;
                    }
                    SpawnBurstDust(player.Center, 10, DustID.Blood, 3.8f);
                }

                if (player.statLife > newMax)
                    player.statLife = newMax;
            }

            // EoC heals itself by eating your heart UI!
            int heal = Math.Min(250, eoc.lifeMax - eoc.life);
            if (heal > 0)
            {
                eoc.life += heal;
                CombatText.NewText(eoc.Hitbox, CombatText.HealLife, heal, dramatic: true);
            }
            else
            {
                CombatText.NewText(eoc.Hitbox, Color.HotPink, "真香!", dramatic: false);
            }

            SoundEngine.PlaySound(SoundID.Item2 with { Volume = 1.0f, Pitch = -0.15f }, heartWorld);
            SoundEngine.PlaySound(SoundID.NPCHit1 with { Volume = 0.85f, Pitch = 0.1f }, heartWorld);
            SpawnBurstDust(heartWorld, 20, DustID.Blood, 5.0f);
            SpawnBurstDust(heartWorld, 8, DustID.RedTorch, 4.0f);

            BreakoutBridgeSystem.PushBorderEvent("eoc_eat_heart", heartWorld, bp.EatenHearts, TargetHeartIndex);
            TargetHeartIndex = -1;
        }

        private static void TickEatManaApproach(NPC eoc, Player player)
        {
            if (TargetManaIndex >= 0 && ResourceUiOverlay.ManaSlots.TryGetValue(TargetManaIndex, out UiSlotInfo slot))
                TargetUiViewport = slot.ViewportCenter;

            Vector2 targetWorld = BreakoutBridgeSystem.ViewportToWorld(TargetUiViewport);
            Vector2 hoverWorld = targetWorld + new Vector2(-42f, 20f);
            Vector2 toHover = hoverWorld - eoc.Center;
            float dist = toHover.Length();

            eoc.Center += toHover * (dist > 140f ? 0.16f : 0.25f);
            eoc.velocity = Vector2.Zero;
            FaceWorldPoint(eoc, targetWorld, 0.28f);

            if (dist < 22f || _stateTimer >= 46)
            {
                // Bite the Mana Star!
                if (TargetManaIndex >= 0)
                    ResourceUiOverlay.HiddenManaIndices.Add(TargetManaIndex);

                var bp = player.GetModPlayer<BreakoutPlayer>();
                if (player.statManaMax2 >= 20)
                {
                    bp.EatenManaStars++;
                    int newMaxMana = Math.Max(0, player.statManaMax2 - 20);
                    if (player.statMana > newMaxMana)
                        player.statMana = newMaxMana;
                }

                SoundEngine.PlaySound(SoundID.Item2 with { Volume = 1.0f, Pitch = 0.15f }, targetWorld);
                SoundEngine.PlaySound(SoundID.Item29 with { Volume = 0.8f, Pitch = 0.2f }, targetWorld);
                SpawnBurstDust(targetWorld, 16, DustID.ManaRegeneration, 4.5f);
                BreakoutBridgeSystem.PushBorderEvent("eoc_eat_mana", targetWorld, 1f, TargetManaIndex);

                TargetManaIndex = -1;
                State = EocActionState.EatManaGag;
                _stateTimer = 0;
            }
        }

        private static void TickEatManaGag(NPC eoc, Player player)
        {
            // Disgust shudder: "ew, mana tastes awful!" + crisp BubbleDisgust pixel emote above head!
            GagProgress = MathF.Sin(Math.Clamp(_stateTimer / 38f, 0f, 1f) * MathHelper.Pi);
            BubbleKind = "disgust";
            BubbleFrame = _stateTimer < 10 ? 0 : (_stateTimer < 24 ? 1 : 2);
            DizzyFrame = -1;

            // Subtle sour squish on EoC body
            float squish = MathF.Sin(_stateTimer * 0.7f) * 0.12f * GagProgress;
            BodyScaleX = 1f + squish;
            BodyScaleY = 1f - squish;

            Vector2 baseWorld = BreakoutBridgeSystem.ViewportToWorld(TargetUiViewport) + new Vector2(-56f, 28f);
            float shakeX = MathF.Sin(_stateTimer * 1.9f) * 9.5f * GagProgress;
            float shakeY = MathF.Cos(_stateTimer * 2.4f) * 6.0f * GagProgress;
            eoc.Center = Vector2.Lerp(eoc.Center, baseWorld + new Vector2(shakeX, shakeY), 0.45f);
            eoc.velocity = Vector2.Zero;

            if (_stateTimer == 1)
                _bubblePopScale = 0.4f;

            if (_stateTimer == 8)
            {
                SoundEngine.PlaySound(SoundID.NPCDeath1 with { Volume = 0.85f, Pitch = 0.45f }, eoc.Center);
                BreakoutBridgeSystem.PushBorderEvent("eoc_gag_mana", eoc.Center, 1f);
            }

            if (_stateTimer % 4 == 0)
            {
                SpawnBurstDust(eoc.Center, 3, DustID.ManaRegeneration, 3.5f);
            }

            // Second half of gag: turn to aim straight at the player before spitting!
            if (_stateTimer > 18)
                FaceWorldPoint(eoc, player.Center, 0.25f);
            else
                eoc.rotation += MathF.Sin(_stateTimer * 1.4f) * 0.18f;

            if (_stateTimer >= 38)
            {
                GagProgress = 0f;
                BodyScaleX = 1f;
                BodyScaleY = 1f;
                State = EocActionState.SpitMana;
                _stateTimer = 0;
            }
        }

        private static void TickSpitMana(NPC eoc, Player player)
        {
            BubbleKind = _stateTimer < 24 ? "disgust" : "none";
            BubbleFrame = _stateTimer < 10 ? 2 : (_stateTimer < 24 ? 3 : -1);
            BodyScaleX = _stateTimer < 8 ? 0.88f : MathHelper.Lerp(BodyScaleX, 1f, 0.25f);
            BodyScaleY = _stateTimer < 8 ? 1.18f : MathHelper.Lerp(BodyScaleY, 1f, 0.25f);

            if (_stateTimer == 1)
            {
                SpitManaStarTowardPlayer(eoc, player);
            }

            eoc.velocity *= 0.88f;
            eoc.Center += eoc.velocity;
            FaceWorldPoint(eoc, player.Center, 0.18f);

            if (_stateTimer >= 30)
            {
                ClearVisualFx();
                // Immediately roll into the roar-dash so the player can start dragging EoC with the mouse!
                TriggerDashAtPlayer(eoc, player);
            }
        }

        private static void TickDashWindup(NPC eoc, Player player)
        {
            Vector2 toPlayer = player.Center - eoc.Center;
            if (toPlayer.LengthSquared() > 1f)
                _dashDirection = Vector2.Normalize(toPlayer);

            // Slight dramatic pullback before roaring & charging
            Vector2 pullbackTarget = eoc.Center - _dashDirection * 2.2f;
            eoc.Center = Vector2.Lerp(eoc.Center, pullbackTarget, 0.35f);
            eoc.velocity = Vector2.Zero;
            FaceWorldPoint(eoc, player.Center, 0.32f);

            if (_stateTimer >= 30)
            {
                // Iconic Phase 2 dash roar SFX! Higher/angrier pitch after being dragged away!
                SoundStyle roar = GrabInterruptCount >= 1
                    ? SoundID.ForceRoarPitched with { Volume = 1.0f, Pitch = Math.Min(0.85f, 0.35f + GrabInterruptCount * 0.15f) }
                    : SoundID.ForceRoar with { Volume = 1.0f };
                SoundEngine.PlaySound(roar, eoc.Center);

                eoc.velocity = _dashDirection * DashSpeed;
                eoc.rotation = _dashDirection.ToRotation() - MathHelper.PiOver2;
                BreakoutBridgeSystem.PushBorderEvent("eoc_dash_roar", eoc.Center, GrabInterruptCount + 1);

                State = EocActionState.Dashing;
                _stateTimer = 0;
            }
        }

        private static void TickDashing(NPC eoc, Player player)
        {
            eoc.Center += eoc.velocity;
            eoc.rotation = eoc.velocity.ToRotation() - MathHelper.PiOver2;

            if (_stateTimer % 2 == 0)
            {
                int d = Dust.NewDust(eoc.position, eoc.width, eoc.height, DustID.Blood, -eoc.velocity.X * 0.25f, -eoc.velocity.Y * 0.25f, 0, default, 1.35f);
                Main.dust[d].noGravity = true;
            }

            // Decelerate smoothly after crossing near the player so grabbing feels generous and responsive!
            if (_stateTimer > 38)
            {
                eoc.velocity *= 0.90f;
            }

            if (_stateTimer >= 66)
            {
                TriggerDashAtPlayer(eoc, player);
            }
        }

        private static void TickMouseGrabbed(NPC eoc)
        {
            Vector2 targetWorld = _grabbedByOverlay
                ? OverlayTargetWorld
                : (Main.MouseWorld + _grabOffsetWorld);

            Vector2 prevPos = eoc.Center;
            eoc.Center = Vector2.Lerp(eoc.Center, targetWorld, 0.44f);
            Vector2 frameDelta = eoc.Center - prevPos;
            _smoothedDragVelWorld = Vector2.Lerp(_smoothedDragVelWorld, frameDelta * 1.15f, 0.40f);
            _prevGrabWorldPos = eoc.Center;
            eoc.velocity = Vector2.Zero;

            // Comedic struggling wobble while held by the mouse cursor!
            float dragTilt = MathHelper.Clamp(_smoothedDragVelWorld.X * 0.045f, -0.65f, 0.65f);
            float struggleWobble = MathF.Sin(_stateTimer * 0.72f) * 0.16f;
            eoc.rotation = MathHelper.Lerp(eoc.rotation, dragTilt + struggleWobble, 0.35f);

            // Occasional muffled panic squeak while being dragged around
            if (_stateTimer == 16 || (_stateTimer > 20 && _stateTimer % 42 == 0))
            {
                SoundEngine.PlaySound(SoundID.NPCHit1 with { Volume = 0.45f, Pitch = Main.rand.NextFloat(0.45f, 0.75f) }, eoc.Center);
            }

            // Vigorous mouse shaking while grabbed builds up nausea (EoC turns greenish & dizzy;
            // once you fling/release it and it stops, it starts retching with the "呕" bubble and spits hearts out!)
            if (_shakeCooldownTicks > 0)
                _shakeCooldownTicks--;
            if (_shakeWindowTicks > 0)
            {
                _shakeWindowTicks--;
                if (_shakeWindowTicks == 0)
                    _shakeReversalCount = 0;
            }

            float dominantAxis = MathF.Abs(_smoothedDragVelWorld.X) >= MathF.Abs(_smoothedDragVelWorld.Y)
                ? _smoothedDragVelWorld.X
                : _smoothedDragVelWorld.Y;

            if (MathF.Abs(dominantAxis) >= 9.5f)
            {
                int sign = dominantAxis > 0f ? 1 : -1;
                if (_lastShakeSign != 0 && sign != _lastShakeSign)
                {
                    _shakeReversalCount++;
                    _shakeWindowTicks = 26;
                    if (_shakeReversalCount >= 2 && _shakeCooldownTicks <= 0 && CanSpitEatenHeart())
                    {
                        _shakeReversalCount = 0;
                        _shakeCooldownTicks = 16;
                        int rem = Math.Max(0, Main.LocalPlayer.GetModPlayer<BreakoutPlayer>().EatenHearts - PendingRestoringHearts);
                        _queuedRetchHearts = rem; // Shaking queues ALL remaining eaten hearts to vomit out!
                        SoundEngine.PlaySound(SoundID.NPCHit1 with { Volume = 0.5f, Pitch = -0.25f }, eoc.Center);
                    }
                }
                _lastShakeSign = sign;
            }

            // Subtle live motion-sickness feedback while being shaken
            float targetNausea = _queuedRetchHearts > 0 ? Math.Min(0.65f, 0.35f * _queuedRetchHearts) : 0f;
            RetchProgress = MathHelper.Lerp(RetchProgress, targetNausea, 0.15f);
            DizzyFrame = _queuedRetchHearts > 0 ? (int)((Main.GameUpdateCount / 5) % 6) : -1;
            BodyScaleX = 1f + MathF.Sin(_stateTimer * 0.55f) * (0.04f + targetNausea * 0.08f);
            BodyScaleY = 1f - MathF.Sin(_stateTimer * 0.55f) * (0.04f + targetNausea * 0.08f);
        }

        private static void TickFlung(NPC eoc)
        {
            eoc.Center += eoc.velocity;

            // If flung hard from INSIDE the window while carrying eaten hearts, slamming the window border
            // bounces EoC and jolts the window (skip bounce when flinging straight toward the desktop Recycle Bin!).
            if (!OverlaySuppressInnerBounce && _flungStartedInsideWindow && !_slammedThisFling && CanSpitEatenHeart() && eoc.velocity.Length() >= 8.5f)
            {
                if (TryDetectInnerBorderSlam(eoc, out int edgeCode, out Vector2 bounceNormal, out Vector2 slamWorld))
                {
                    _slammedThisFling = true;
                    _queuedRetchHearts = Math.Max(_queuedRetchHearts, 1);
                    eoc.velocity = Vector2.Reflect(eoc.velocity, bounceNormal) * 0.52f;

                    SoundEngine.PlaySound(SoundID.Shatter with { Volume = 0.9f, Pitch = 0.1f }, slamWorld);
                    SoundEngine.PlaySound(SoundID.Item14 with { Volume = 0.65f, Pitch = -0.25f }, slamWorld);
                    SpawnBurstDust(slamWorld, 18, DustID.Glass, 5.2f);
                    SpawnBurstDust(slamWorld, 12, DustID.Blood, 4.5f);
                    BreakoutBridgeSystem.PushBorderEvent("eoc_border_slam", slamWorld, 1.45f, edgeCode);
                }
            }

            eoc.velocity *= 0.89f;
            eoc.rotation += MathHelper.Clamp(eoc.velocity.X * 0.018f, -0.22f, 0.22f);
            DizzyFrame = (_confusedShownCount < 3 && (_queuedRetchHearts > 0 || _flingPeakSpeed >= 6.5f))
                ? (int)((Main.GameUpdateCount / 5) % 6)
                : -1;

            // Once EoC skids to a stop after being flung/dropped:
            // 1) If still holding eaten hearts -> turn green & vomit ALL hearts downward in 2 halves!
            // 2) First 3 times -> ? -> ?? -> ??? (escalating confusion!)
            // 3) After those 3 times -> NO more ? / dizzy ring! Wait ~0.5s total and charge straight back!
            if (eoc.velocity.Length() < 2.2f || _stateTimer >= 22)
            {
                if (CanSpitEatenHeart() && (_queuedRetchHearts > 0 || _flingPeakSpeed >= 5.5f))
                {
                    int remAll = Math.Max(0, Main.LocalPlayer.GetModPlayer<BreakoutPlayer>().EatenHearts - PendingRestoringHearts);
                    StartRetching(eoc, Math.Max(1, remAll));
                }
                else if (_confusedShownCount < 3)
                {
                    _confusedShownCount++;
                    TriggerConfusedState(eoc, _confusedShownCount);
                }
                else
                {
                    if (_stateTimer < 8)
                        return; // Brief skid + DashWindup pullback (~0.5s total) -> immediate straight dash!
                    DizzyFrame = -1;
                    ClearVisualFx();
                    TriggerDashAtPlayer(eoc, Main.LocalPlayer);
                }
            }
        }

        private static void TickRetching(NPC eoc, Player player)
        {
            // Freeze mid-air, GRADUALLY turn sickly green, bow mouth DOWNWARD, heave with pixel "呕" bubble,
            // and spit ALL eaten hearts downward one by one before they curve back up to the HP bar!
            eoc.velocity *= 0.78f;
            eoc.Center += eoc.velocity;

            DizzyFrame = (int)((Main.GameUpdateCount / 5) % 6);
            BubbleKind = "retch";

            float leanSign = player.Center.X >= eoc.Center.X ? 1f : -1f;
            Vector2 downMouthTarget = eoc.Center + new Vector2(leanSign * 42f, 130f);
            FaceWorldPoint(eoc, downMouthTarget, 0.22f);

            int spitStart = 49;
            int secondSpit = 76; // 0.45s later: second heave vomits the other half!

            if (_stateTimer <= 24)
            {
                BubbleFrame = 0;
                float ramp = _stateTimer / 24f;
                RetchProgress = MathHelper.Lerp(0.18f, 0.88f, ramp);
                BodyScaleX = MathHelper.Lerp(BodyScaleX, 1.09f, 0.16f);
                BodyScaleY = MathHelper.Lerp(BodyScaleY, 0.91f, 0.16f);
            }
            else if (_stateTimer <= 38)
            {
                BubbleFrame = 1;
                RetchProgress = MathHelper.Lerp(RetchProgress, 0.95f, 0.2f);
                float p = (_stateTimer - 24) / 14f;
                float s = MathF.Sin(p * MathHelper.Pi);
                BodyScaleX = 1f + 0.22f * s;
                BodyScaleY = 1f - 0.18f * s;
                eoc.Center += new Vector2(MathF.Sin(_stateTimer * 2.3f) * 2.4f, 0f);
                if (_stateTimer == 25)
                    SoundEngine.PlaySound(SoundID.NPCHit1 with { Volume = 0.7f, Pitch = -0.35f }, eoc.Center);
            }
            else if (_stateTimer < spitStart)
            {
                BubbleFrame = 2;
                RetchProgress = 1f;
                float p = (_stateTimer - 38) / (float)(spitStart - 38);
                BodyScaleX = MathHelper.Lerp(1.24f, 0.86f, p);
                BodyScaleY = MathHelper.Lerp(0.80f, 1.18f, p);
                eoc.Center += new Vector2(MathF.Sin(_stateTimer * 2.8f) * 3.6f, MathF.Cos(_stateTimer * 2.1f) * 1.8f);
                if (_stateTimer == 39)
                    SoundEngine.PlaySound(SoundID.NPCDeath1 with { Volume = 0.6f, Pitch = 0.35f }, eoc.Center);
            }
            else if (_stateTimer == spitStart || (_stateTimer == secondSpit && CanSpitEatenHeart()))
            {
                // Big comedic heave: FIRST vomit spits HALF (ceil), SECOND vomit spits the REST in a fan burst!
                BubbleFrame = 3;
                RetchProgress = 1f;
                _bubblePopScale = 1.26f;
                BodyScaleX = 0.78f;
                BodyScaleY = 1.30f;

                int rem = Math.Max(0, player.GetModPlayer<BreakoutPlayer>().EatenHearts - PendingRestoringHearts);
                int burstCount = _stateTimer == spitStart ? (rem + 1) / 2 : rem;
                Vector2 baseDir = Vector2.Normalize(new Vector2(leanSign * 0.34f, 0.94f));
                for (int bi = 0; bi < burstCount; bi++)
                {
                    float offset = burstCount <= 1 ? 0f : (bi - (burstCount - 1) * 0.5f) * 0.24f;
                    Vector2 dir = baseDir.RotatedBy(offset);
                    SpitOutEatenHearts(eoc, 1, dir, showCombatText: false);
                }
                eoc.velocity = -baseDir * 4.2f;
                return;
            }
            else if (_stateTimer < secondSpit && CanSpitEatenHeart())
            {
                // Brief squash recoil & build-up between the two half-vomits!
                BubbleFrame = _stateTimer < secondSpit - 10 ? 3 : 2;
                RetchProgress = 1f;
                BodyScaleX = MathHelper.Lerp(BodyScaleX, 1.16f, 0.18f);
                BodyScaleY = MathHelper.Lerp(BodyScaleY, 0.86f, 0.18f);
                eoc.Center += new Vector2(MathF.Sin(_stateTimer * 2.5f) * 2.5f, 0f);
                return;
            }
            else
            {
                // All eaten hearts are out! Smooth 28-tick recovery wobble -> Confused
                if (_retchHeartsRemaining >= 0)
                {
                    _retchHeartsRemaining = -1000; // Start recovery marker
                    _stateTimer = 200;
                }
                int rec = _stateTimer - 200;
                if (rec <= 14)
                {
                    BubbleFrame = 4;
                    RetchProgress = MathHelper.Lerp(RetchProgress, 0.45f, 0.14f);
                    BodyScaleX = MathHelper.Lerp(BodyScaleX, 1f + MathF.Sin(rec * 0.9f) * 0.06f, 0.25f);
                    BodyScaleY = MathHelper.Lerp(BodyScaleY, 1f - MathF.Sin(rec * 0.9f) * 0.06f, 0.25f);
                }
                else
                {
                    BubbleFrame = 5;
                    RetchProgress = MathHelper.Lerp(RetchProgress, 0f, 0.22f);
                    BodyScaleX = MathHelper.Lerp(BodyScaleX, 1f, 0.25f);
                    BodyScaleY = MathHelper.Lerp(BodyScaleY, 1f, 0.25f);
                }

                if (rec >= 28)
                {
                    RetchProgress = 0f;
                    BodyScaleX = 1f;
                    BodyScaleY = 1f;
                    if (_confusedShownCount < 3)
                    {
                        _confusedShownCount++;
                        TriggerConfusedState(eoc, _confusedShownCount);
                    }
                    else
                    {
                        DizzyFrame = -1;
                        TriggerDashAtPlayer(eoc, player);
                    }
                }
            }
        }

        private static bool TryDetectInnerBorderSlam(NPC eoc, out int edgeCode, out Vector2 bounceNormal, out Vector2 slamWorld)
        {
            edgeCode = -1;
            bounceNormal = Vector2.Zero;
            slamWorld = eoc.Center;

            var viewport = Main.graphics?.GraphicsDevice?.Viewport;
            int vpW = (viewport.HasValue && viewport.Value.Width > 0) ? viewport.Value.Width : Main.screenWidth;
            int vpH = (viewport.HasValue && viewport.Value.Height > 0) ? viewport.Value.Height : Main.screenHeight;

            Vector2 vp = BreakoutBridgeSystem.WorldToViewport(eoc.Center);
            const float margin = 32f;

            if (vp.X <= margin && eoc.velocity.X < -2f)
            {
                edgeCode = 0; // Left border
                bounceNormal = Vector2.UnitX;
                slamWorld = BreakoutBridgeSystem.ViewportToWorld(new Vector2(4f, vp.Y));
                return true;
            }
            if (vp.X >= vpW - margin && eoc.velocity.X > 2f)
            {
                edgeCode = 1; // Right border
                bounceNormal = -Vector2.UnitX;
                slamWorld = BreakoutBridgeSystem.ViewportToWorld(new Vector2(vpW - 4f, vp.Y));
                return true;
            }
            if (vp.Y <= margin && eoc.velocity.Y < -2f)
            {
                edgeCode = 2; // Top border (title bar)
                bounceNormal = Vector2.UnitY;
                slamWorld = BreakoutBridgeSystem.ViewportToWorld(new Vector2(vp.X, 4f));
                return true;
            }
            if (vp.Y >= vpH - margin && eoc.velocity.Y > 2f)
            {
                edgeCode = 3; // Bottom border
                bounceNormal = -Vector2.UnitY;
                slamWorld = BreakoutBridgeSystem.ViewportToWorld(new Vector2(vp.X, vpH - 4f));
                return true;
            }

            return false;
        }

        private static void TickConfused(NPC eoc, Player player)
        {
            eoc.velocity *= 0.85f;
            eoc.Center += eoc.velocity;

            // Gentle confused floating bob + pixel BubbleConfused animation
            eoc.Center += new Vector2(0f, MathF.Sin(_stateTimer * 0.12f) * 0.45f);
            BubbleKind = "confused";
            int alt = ((_stateTimer / 12) % 2);
            BubbleFrame = Math.Clamp((ConfusionLevel - 1) * 2 + alt, 0, 5);
            DizzyFrame = ConfusionLevel >= 2 ? (int)((Main.GameUpdateCount / 5) % 6) : -1;
            BodyScaleX = MathHelper.Lerp(BodyScaleX, 1f, 0.2f);
            BodyScaleY = MathHelper.Lerp(BodyScaleY, 1f, 0.2f);
            RetchProgress = MathHelper.Lerp(RetchProgress, 0f, 0.2f);

            // If Overlay is connected and sending live cursor viewport coords, stare at the desktop cursor even outside the window!
            bool useOverlayCursor = (OverlayEocTakeover || BreakoutBridgeSystem.OverlayOwnsDraw) && OverlayTargetViewport.LengthSquared() > 1f;
            Vector2 cursorWorld = useOverlayCursor ? OverlayTargetWorld : Main.MouseWorld;

            if (ConfusionLevel == 1)
            {
                // Level 1 (?): awkward left-right head tilt
                float desired = MathF.Sin(_stateTimer * 0.16f) * 0.42f;
                eoc.rotation = MathHelper.Lerp(eoc.rotation, desired, 0.16f);
            }
            else if (ConfusionLevel == 2)
            {
                // Level 2 (??): comedic double-take alternating between Player and Mouse Cursor!
                bool lookAtMouse = (_stateTimer / 20) % 2 == 0;
                FaceWorldPoint(eoc, lookAtMouse ? cursorWorld : player.Center, 0.22f);
            }
            else
            {
                // Level 3 (???): total existential crisis — stares straight at the mouse cursor + sweat & dizzy sparks!
                FaceWorldPoint(eoc, cursorWorld, 0.18f);
                eoc.rotation += MathF.Sin(_stateTimer * 0.5f) * 0.04f;

                if (_stateTimer % 12 == 0)
                {
                    int sweat = Dust.NewDust(eoc.TopRight + new Vector2(-10f, 6f), 8, 8, DustID.Water, 0.6f, 2.2f, 0, default, 1.35f);
                    Main.dust[sweat].noGravity = false;
                }
                if (_stateTimer % 8 == 0)
                {
                    float angle = _stateTimer * 0.22f;
                    Vector2 orbit = eoc.Top + new Vector2(MathF.Cos(angle) * 34f, MathF.Sin(angle) * 10f - 10f);
                    int star = Dust.NewDust(orbit, 4, 4, DustID.YellowTorch, 0f, 0f, 0, default, 1.1f);
                    Main.dust[star].noGravity = true;
                }
            }

            if (ConfusionTimer > 0)
                ConfusionTimer--;

            if (ConfusionTimer <= 0)
            {
                // Recover from confusion: if EoC is currently outside the game window on the Windows desktop,
                // smash dramatically back through the window border and shake the whole window!
                ConfusionLevel = 0;
                Vector2 eocVp = BreakoutBridgeSystem.WorldToViewport(eoc.Center);
                if (IsOutsideViewport(eocVp, out _, out _))
                    TriggerBorderRamDash(eoc, player);
                else
                    TriggerDashAtPlayer(eoc, player);
            }
        }

        private static void TickBorderRamWindup(NPC eoc, Player player)
        {
            Vector2 toPlayer = player.Center - eoc.Center;
            if (toPlayer.LengthSquared() > 1f)
                _dashDirection = Vector2.Normalize(toPlayer);

            // Rev up outside the window edge with menacing vibration before smashing through the glass
            float jitter = MathF.Sin(_stateTimer * 1.8f) * 3.0f;
            Vector2 perp = new Vector2(-_dashDirection.Y, _dashDirection.X);
            eoc.Center += (-_dashDirection * 1.6f) + perp * (jitter * 0.35f);
            eoc.velocity = Vector2.Zero;
            FaceWorldPoint(eoc, player.Center, 0.35f);

            if (_stateTimer >= 26)
            {
                SoundStyle roar = SoundID.ForceRoarPitched with
                {
                    Volume = 1.0f,
                    Pitch = Math.Min(0.85f, 0.35f + GrabInterruptCount * 0.15f)
                };
                SoundEngine.PlaySound(roar, eoc.Center);

                eoc.velocity = _dashDirection * (DashSpeed * 1.18f);
                eoc.rotation = _dashDirection.ToRotation() - MathHelper.PiOver2;
                BreakoutBridgeSystem.PushBorderEvent("eoc_dash_roar", eoc.Center, GrabInterruptCount + 1, _entryEdgeCode);

                State = EocActionState.BorderRamming;
                _stateTimer = 0;
            }
        }

        private static void TickBorderRamming(NPC eoc, Player player)
        {
            eoc.Center += eoc.velocity;
            eoc.rotation = eoc.velocity.ToRotation() - MathHelper.PiOver2;

            if (_stateTimer % 2 == 0)
            {
                int d = Dust.NewDust(eoc.position, eoc.width, eoc.height, DustID.Blood, -eoc.velocity.X * 0.25f, -eoc.velocity.Y * 0.25f, 0, default, 1.45f);
                Main.dust[d].noGravity = true;
            }

            // Detect the exact frame EoC smashes from the Windows desktop back through the Terraria window frame!
            if (!_borderRamBreached)
            {
                Vector2 eocVp = BreakoutBridgeSystem.WorldToViewport(eoc.Center);
                if (!IsOutsideViewport(eocVp, out _, out _))
                {
                    _borderRamBreached = true;
                    SoundEngine.PlaySound(SoundID.Shatter with { Volume = 1.0f, Pitch = -0.1f }, eoc.Center);
                    SoundEngine.PlaySound(SoundID.Item14 with { Volume = 0.85f, Pitch = -0.3f }, eoc.Center);
                    SpawnBurstDust(eoc.Center, 26, DustID.Glass, 7.0f);
                    SpawnBurstDust(eoc.Center, 16, DustID.Smoke, 4.5f);
                    SpawnBurstDust(eoc.Center, 14, DustID.Blood, 5.5f);

                    // Overlay listens for "eoc_border_breach" (FileIndex = 0:Left, 1:Right, 2:Top, 3:Bottom) to shake the Win11 window!
                    BreakoutBridgeSystem.PushBorderEvent("eoc_border_breach", eoc.Center, 1.9f, _entryEdgeCode);
                }
            }
            else
            {
                _ticksSinceBreach++;
            }

            // Never decelerate before breaching the window frame (even if flung far away on a wide monitor!)
            if ((_borderRamBreached && _ticksSinceBreach > 22) || _stateTimer > 75)
                eoc.velocity *= 0.90f;

            if ((_borderRamBreached && _ticksSinceBreach >= 40) || _stateTimer >= 95)
            {
                EntryEdge = "none";
                TriggerDashAtPlayer(eoc, player);
            }
        }

        private static void TickEatWeaponApproach(NPC eoc, Player player)
        {
            if (_bittenHotbarSlot >= 0 && _bittenHotbarSlot < 10 && _hotbarSlotVp[_bittenHotbarSlot].LengthSquared() > 1f)
                TargetUiViewport = _hotbarSlotVp[_bittenHotbarSlot];

            Vector2 slotWorld = BreakoutBridgeSystem.ViewportToWorld(TargetUiViewport);
            Vector2 hoverWorld = slotWorld + new Vector2(36f, 44f);
            Vector2 toHover = hoverWorld - eoc.Center;
            float dist = toHover.Length();

            eoc.Center += toHover * (dist > 140f ? 0.16f : 0.25f);
            eoc.velocity = Vector2.Zero;
            FaceWorldPoint(eoc, slotWorld, 0.28f);

            if (dist < 24f || _stateTimer >= 42)
            {
                State = EocActionState.EatWeaponClang;
                _stateTimer = 0;
            }
        }

        private static void TickEatWeaponClang(NPC eoc, Player player)
        {
            Vector2 slotWorld = BreakoutBridgeSystem.ViewportToWorld(TargetUiViewport);
            if (_stateTimer < 10)
            {
                Vector2 lunge = Vector2.Lerp(slotWorld + new Vector2(30f, 38f), slotWorld + new Vector2(6f, 8f), _stateTimer / 10f);
                eoc.Center = Vector2.Lerp(eoc.Center, lunge, 0.45f);
                FaceWorldPoint(eoc, slotWorld, 0.35f);
                return;
            }

            if (_stateTimer == 10)
            {
                _bittenHotbarShakeTicks = 24;
                BodyScaleX = 1.20f;
                BodyScaleY = 0.82f;
                eoc.velocity = new Vector2(4.2f, 3.2f);
                SoundEngine.PlaySound(SoundID.Item2 with { Volume = 1.0f, Pitch = -0.1f }, slotWorld);
                SoundEngine.PlaySound(SoundID.Grab with { Volume = 0.95f, Pitch = 0.1f }, slotWorld);
                SpawnBurstDust(slotWorld, 16, DustID.WoodFurniture, 4.2f);

                // Actually yank the weapon (bow) out of hotbar slot 5 (index 4) so player's held item vanishes and drops straight down!
                if (!_hasStolenSlot0 && !player.inventory[StolenHotbarSlot].IsAir)
                {
                    _stolenSlot0Item = player.inventory[StolenHotbarSlot].Clone();
                    _hasStolenSlot0 = true;
                    int dropIdx = Item.NewItem(
                        new EntitySource_Misc("EocStealWeapon"),
                        slotWorld,
                        _stolenSlot0Item.type,
                        _stolenSlot0Item.stack,
                        noBroadcast: false,
                        prefixGiven: _stolenSlot0Item.prefix,
                        noGrabDelay: true
                    );
                    if (dropIdx >= 0 && dropIdx < Main.maxItems)
                    {
                        Main.item[dropIdx].velocity = new Vector2(Main.rand.NextFloat(0.8f, 2.2f), -2.8f);
                        Main.item[dropIdx].noGrabDelay = 90;
                        _droppedBowItemIdx = dropIdx;
                    }
                    player.inventory[StolenHotbarSlot].TurnToAir();
                }

                BreakoutBridgeSystem.PushBorderEvent("eoc_weapon_clang", slotWorld, 1f, StolenHotbarSlot);
            }

            eoc.velocity *= 0.88f;
            eoc.Center += eoc.velocity;

            FaceWorldPoint(eoc, player.Center, 0.2f);
            BodyScaleX = MathHelper.Lerp(BodyScaleX, 1f, 0.18f);
            BodyScaleY = MathHelper.Lerp(BodyScaleY, 1f, 0.18f);

            if (_stateTimer >= 46)
            {
                ClearVisualFx();
                TriggerDashAtPlayer(eoc, player);
            }
        }

        private static void TickBiteTitleBar(NPC eoc, Player player)
        {
            // Move left across the real Win11 title bar taking 3 crunchy bites!
            float[] biteXs = { 210f, 155f, 98f };
            int idx = Math.Clamp(_titleBiteCount, 0, 2);
            float targetX = biteXs[idx];
            bool lunging = (_stateTimer >= 22 && _stateTimer <= 30) ||
                           (_stateTimer >= 58 && _stateTimer <= 66) ||
                           (_stateTimer >= 94 && _stateTimer <= 102);
            float targetY = lunging ? -2f : -46f;

            Vector2 targetWorld = BreakoutBridgeSystem.ViewportToWorld(new Vector2(targetX, targetY));
            eoc.Center = Vector2.Lerp(eoc.Center, targetWorld, lunging ? 0.45f : 0.22f);
            eoc.velocity = Vector2.Zero;
            // Point mouth straight down onto the title bar!
            eoc.rotation = AngleLerp(eoc.rotation, 0f, 0.28f);
            BodyScaleX = MathHelper.Lerp(BodyScaleX, 1f, 0.2f);
            BodyScaleY = MathHelper.Lerp(BodyScaleY, 1f, 0.2f);

            if (_stateTimer == 28 || _stateTimer == 64 || _stateTimer == 100)
            {
                _titleBiteCount++;
                BodyScaleX = 1.2f;
                BodyScaleY = 0.82f;
                SoundEngine.PlaySound(SoundID.Item2 with { Volume = 1.0f, Pitch = -0.25f + _titleBiteCount * 0.1f }, eoc.Center);
                SoundEngine.PlaySound(SoundID.Dig with { Volume = 0.9f, Pitch = -0.35f }, eoc.Center);
                SpawnBurstDust(targetWorld, 12, DustID.Cloud, 4.0f);
                BreakoutBridgeSystem.PushBorderEvent("eoc_bite_title", targetWorld, 1f, _titleBiteCount);
            }

            if (_stateTimer == 116)
            {
                TriggerMouthPuff("green");
                SoundEngine.PlaySound(SoundID.NPCHit1 with { Volume = 0.7f, Pitch = -0.3f }, eoc.Center);
            }

            if (_stateTimer >= 132)
            {
                ClearVisualFx();
                TriggerDashAtPlayer(eoc, player);
            }
        }

        private static void TickSpitServants(NPC eoc, Player player)
        {
            var viewport = Main.graphics?.GraphicsDevice?.Viewport;
            int vpW = (viewport.HasValue && viewport.Value.Width > 0) ? viewport.Value.Width : Main.screenWidth;
            int vpH = (viewport.HasValue && viewport.Value.Height > 0) ? viewport.Value.Height : Main.screenHeight;

            // Hover clearly outside the right window border yet strictly INSIDE the physical screen!
            Vector2 perchVp = new Vector2(_servantSpitSideSign > 0f ? vpW + 68f : -68f, vpH * 0.42f);
            Vector2 perchWorld = BreakoutBridgeSystem.ViewportToWorld(perchVp);
            eoc.Center = Vector2.Lerp(eoc.Center, perchWorld, 0.22f);
            eoc.velocity = Vector2.Zero;
            FaceWorldPoint(eoc, player.Center, 0.25f);
            BodyScaleX = MathHelper.Lerp(BodyScaleX, 1f, 0.2f);
            BodyScaleY = MathHelper.Lerp(BodyScaleY, 1f, 0.2f);

            // Spawn 4 REAL vanilla Servants of Cthulhu outside the right window border!
            // They fly across the edge into the window with 100% authentic vanilla AI, attack player & are killable!
            if (_stateTimer == 26 || _stateTimer == 44 || _stateTimer == 62 || _stateTimer == 80)
            {
                _servantsSpitCount++;
                BodyScaleX = 0.84f;
                BodyScaleY = 1.2f;
                TriggerMouthPuff("green");
                SoundEngine.PlaySound(SoundID.Item17 with { Volume = 0.9f, Pitch = 0.25f }, eoc.Center);
                SoundEngine.PlaySound(SoundID.NPCDeath1 with { Volume = 0.75f, Pitch = 0.45f }, eoc.Center);
                SpawnBurstDust(eoc.Center, 12, DustID.Blood, 4.5f);

                int svIdx = NPC.NewNPC(
                    new EntitySource_Misc("EocBreakoutServant"),
                    (int)eoc.Center.X,
                    (int)eoc.Center.Y,
                    NPCID.ServantofCthulhu
                );
                if (svIdx >= 0 && svIdx < Main.maxNPCs)
                {
                    NPC sv = Main.npc[svIdx];
                    sv.target = player.whoAmI;
                    sv.noTileCollide = true;
                    sv.netAlways = true;
                    sv.timeLeft = 7200;
                    Vector2 dir = player.Center - eoc.Center;
                    if (dir.LengthSquared() < 1f) dir = -Vector2.UnitX;
                    dir.Normalize();
                    sv.velocity = dir.RotatedBy(Main.rand.NextFloat(-0.35f, 0.35f)) * 7.5f;
                }
            }

            // Hold outside briefly watching the Servants attack, then smash back inside!
            if (_stateTimer >= 165)
            {
                ClearVisualFx();
                TriggerBorderRamDash(eoc, player);
            }
        }

        private static void TickThinkHeartBubble(NPC eoc, Player player)
        {
            eoc.velocity *= 0.88f;
            eoc.Center += eoc.velocity;

            BubbleKind = "think_mana";
            BubbleFrame = (_stateTimer / 12) % 4;
            if (ResourceUiOverlay.TryGetTargetManaStar(out UiSlotInfo mana))
                FaceWorldPoint(eoc, BreakoutBridgeSystem.ViewportToWorld(mana.ViewportCenter), 0.16f);

            if (_stateTimer == 1)
            {
                _bubblePopScale = 0.45f;
                SoundEngine.PlaySound(SoundID.MenuTick with { Volume = 0.85f, Pitch = 0.35f }, eoc.Center);
            }

            if (_stateTimer >= 52)
            {
                ClearVisualFx();
                _manaBurstLeft = 3;
                if (AcquireManaTarget())
                    State = EocActionState.EatManaBurstApproach;
                else if (_chainToHeartAfterMana)
                    StartHeartDashLoop(player);
                else
                    TriggerDashAtPlayer(eoc, player);
                _stateTimer = 0;
            }
        }

        private static void TickEatManaBurstApproach(NPC eoc, Player player)
        {
            if (TargetManaIndex < 0 || !ResourceUiOverlay.ManaSlots.TryGetValue(TargetManaIndex, out UiSlotInfo slot))
            {
                if (!AcquireManaTarget())
                {
                    _manaShotsFired = 0;
                    State = EocActionState.SpitManaBurst;
                    _stateTimer = 0;
                    return;
                }
                slot = ResourceUiOverlay.ManaSlots[TargetManaIndex];
            }

            TargetUiViewport = slot.ViewportCenter;
            Vector2 targetWorld = BreakoutBridgeSystem.ViewportToWorld(slot.ViewportCenter);
            Vector2 hoverWorld = targetWorld + new Vector2(-38f, 18f);
            Vector2 toHover = hoverWorld - eoc.Center;
            float dist = toHover.Length();
            eoc.Center += toHover * (dist > 140f ? 0.20f : 0.28f);
            eoc.velocity = Vector2.Zero;
            FaceWorldPoint(eoc, targetWorld, 0.30f);

            if (dist < 24f || _stateTimer >= 32)
            {
                State = EocActionState.EatManaBurstChomp;
                _stateTimer = 0;
            }
        }

        private static void TickEatManaBurstChomp(NPC eoc, Player player)
        {
            Vector2 targetVp = TargetUiViewport;
            if (TargetManaIndex >= 0 && ResourceUiOverlay.ManaSlots.TryGetValue(TargetManaIndex, out UiSlotInfo slot))
                targetVp = slot.ViewportCenter;
            TargetUiViewport = targetVp;
            Vector2 targetWorld = BreakoutBridgeSystem.ViewportToWorld(targetVp);
            eoc.Center = Vector2.Lerp(eoc.Center, targetWorld + new Vector2(-8f, 8f), 0.45f);
            eoc.velocity = Vector2.Zero;
            FaceWorldPoint(eoc, targetWorld, 0.35f);

            if (_stateTimer == 9)
            {
                if (TargetManaIndex >= 0)
                    ResourceUiOverlay.HiddenManaIndices.Add(TargetManaIndex);

                var bp = player.GetModPlayer<BreakoutPlayer>();
                if (player.statManaMax2 >= 20)
                {
                    bp.EatenManaStars++;
                    int newMaxMana = Math.Max(0, player.statManaMax2 - 20);
                    if (player.statMana > newMaxMana)
                        player.statMana = newMaxMana;
                }

                SoundEngine.PlaySound(SoundID.Item2 with { Volume = 1.0f, Pitch = 0.15f + (3 - _manaBurstLeft) * 0.1f }, targetWorld);
                SoundEngine.PlaySound(SoundID.Item29 with { Volume = 0.75f, Pitch = 0.2f }, targetWorld);
                SpawnBurstDust(targetWorld, 14, DustID.ManaRegeneration, 4.5f);
                BreakoutBridgeSystem.PushBorderEvent("eoc_eat_mana", targetWorld, 1f, TargetManaIndex);
                TargetManaIndex = -1;
            }

            if (_stateTimer >= 18)
            {
                _manaBurstLeft--;
                if (_manaBurstLeft > 0 && AcquireManaTarget())
                {
                    State = EocActionState.EatManaBurstApproach;
                }
                else
                {
                    _manaShotsFired = 0;
                    _bubblePopScale = 0.4f;
                    State = EocActionState.SpitManaBurst;
                }
                _stateTimer = 0;
            }
        }

        private static void TickSpitManaBurst(NPC eoc, Player player)
        {
            // Disgust shudder + spit 3 spaced straight-line Mana Stars toward player (~0.6s apart, NO homing!)
            BubbleKind = _stateTimer < 98 ? "disgust" : "none";
            BubbleFrame = _stateTimer < 16 ? 1 : (_stateTimer < 98 ? 2 : -1);
            GagProgress = _stateTimer < 90 ? 0.65f : MathHelper.Lerp(GagProgress, 0f, 0.2f);
            eoc.velocity *= 0.86f;
            eoc.Center += eoc.velocity;
            FaceWorldPoint(eoc, player.Center, 0.28f);

            if ((_stateTimer == 12 || _stateTimer == 48 || _stateTimer == 84) && _manaShotsFired < 3)
            {
                _manaShotsFired++;
                BodyScaleX = 0.85f;
                BodyScaleY = 1.18f;
                SpitManaStarTowardPlayer(eoc, player);
            }
            else
            {
                BodyScaleX = MathHelper.Lerp(BodyScaleX, 1f, 0.22f);
                BodyScaleY = MathHelper.Lerp(BodyScaleY, 1f, 0.22f);
            }

            if (_stateTimer >= 114)
            {
                GagProgress = 0f;
                ClearVisualFx();
                if (_chainToHeartAfterMana)
                {
                    _bubblePopScale = 0.45f;
                    BubbleKind = "think_heart";
                    BubbleFrame = 0;
                    State = EocActionState.HeartDashPause;
                }
                else
                {
                    // Stop cleanly in gentle slow hover/dash waiting for Num 0 -> Action 3!
                    TriggerDashAtPlayer(eoc, player);
                }
                _stateTimer = 0;
            }
        }

        private static void TickHeartDashPause(NPC eoc, Player player)
        {
            eoc.velocity *= 0.85f;
            eoc.Center += eoc.velocity;
            BubbleKind = "think_heart";
            BubbleFrame = (_stateTimer / 12) % 4;
            if (ResourceUiOverlay.TryGetRightmostVisibleHeart(out UiSlotInfo heart))
                FaceWorldPoint(eoc, BreakoutBridgeSystem.ViewportToWorld(heart.ViewportCenter), 0.20f);

            if (_stateTimer >= 52)
            {
                ClearVisualFx();
                _heartDashPassIdx = 0;
                if (SetupNextHeartDashPass(eoc))
                    State = EocActionState.HeartDashPass;
                else
                    TriggerDashAtPlayer(eoc, player);
                _stateTimer = 0;
            }
        }

        private static bool SetupNextHeartDashPass(NPC eoc)
        {
            if (!AcquireNextHeartTarget())
                return false;

            Vector2 hVp = TargetUiViewport;
            _heartPassTargetWorld = BreakoutBridgeSystem.ViewportToWorld(hVp);
            _heartPassAteThisPass = false;

            // 4 varied attack angles crossing the window edge WITHOUT ever leaving the physical screen!
            var viewport = Main.graphics?.GraphicsDevice?.Viewport;
            int vpW = (viewport.HasValue && viewport.Value.Width > 0) ? viewport.Value.Width : Main.screenWidth;
            int vpH = (viewport.HasValue && viewport.Value.Height > 0) ? viewport.Value.Height : Main.screenHeight;

            Vector2 entryOffset = (_heartDashPassIdx % 4) switch
            {
                0 => new Vector2(-340f, 220f), // Bottom-left -> UP-RIGHT across heart & barely past border!
                1 => new Vector2(120f, -85f),  // Just outside top-right -> DOWN-LEFT across heart!
                2 => new Vector2(-400f, 16f),  // Left side -> HORIZONTAL RIGHT barely past right edge!
                _ => new Vector2(115f, 195f)   // Just outside lower-right -> UP-LEFT across heart!
            };
            Vector2 rawEntry = hVp + entryOffset;
            _heartDashEntryVp = new Vector2(
                Math.Clamp(rawEntry.X, -110f, vpW + 92f),
                Math.Clamp(rawEntry.Y, -50f, vpH - 40f));
            _heartDashDirVp = Vector2.Normalize(hVp - _heartDashEntryVp);
            return true;
        }

        private static void TickHeartDashPass(NPC eoc, Player player)
        {
            if (_stateTimer <= 22)
            {
                // Swoop to varied launch position (can be outside the window!)
                Vector2 entryWorld = BreakoutBridgeSystem.ViewportToWorld(_heartDashEntryVp);
                eoc.Center = Vector2.Lerp(eoc.Center, entryWorld, 0.24f);
                eoc.velocity = Vector2.Zero;
                FaceWorldPoint(eoc, _heartPassTargetWorld, 0.30f);
                return;
            }

            if (_stateTimer <= 32)
            {
                // Brief pullback roar windup
                Vector2 dirWorld = Vector2.Normalize(_heartPassTargetWorld - eoc.Center);
                if (dirWorld.LengthSquared() < 0.01f) dirWorld = _heartDashDirVp;
                eoc.Center -= dirWorld * 2.1f;
                FaceWorldPoint(eoc, _heartPassTargetWorld, 0.35f);
                if (_stateTimer == 32)
                {
                    SoundEngine.PlaySound(SoundID.ForceRoar with { Volume = 0.95f, Pitch = 0.1f + (_heartDashPassIdx % 3) * 0.12f }, eoc.Center);
                    eoc.velocity = _heartDashDirVp * 13.2f;
                    eoc.rotation = eoc.velocity.ToRotation() - MathHelper.PiOver2;
                }
                return;
            }

            // High-speed straight pass slicing through the Heart UI and clean OUT of the window!
            eoc.Center += eoc.velocity;
            eoc.rotation = eoc.velocity.ToRotation() - MathHelper.PiOver2;
            if (_stateTimer % 2 == 0)
            {
                int d = Dust.NewDust(eoc.position, eoc.width, eoc.height, DustID.Blood, -eoc.velocity.X * 0.25f, -eoc.velocity.Y * 0.25f, 0, default, 1.3f);
                Main.dust[d].noGravity = true;
            }

            if (!_heartPassAteThisPass && Vector2.Distance(eoc.Center, _heartPassTargetWorld) <= 68f)
            {
                _heartPassAteThisPass = true;
                ConsumeTargetHeart(eoc, player, _heartPassTargetWorld);
            }

            if (_stateTimer >= 68)
            {
                _heartDashPassIdx++;
                if (player.statLifeMax2 > 40 && SetupNextHeartDashPass(eoc))
                {
                    _stateTimer = 0;
                }
                else
                {
                    TriggerDashAtPlayer(eoc, player);
                }
            }
        }

        // =========================================================================
        // STANDALONE UI OVERLAY DRAWING (when DesktopOverlay is NOT active)
        // =========================================================================

        public override void ModifyInterfaceLayers(List<GameInterfaceLayer> layers)
        {
            int resourceIndex = layers.FindIndex(layer => layer.Name.Equals("Vanilla: Resource Bars"));
            if (resourceIndex == -1)
                resourceIndex = layers.FindIndex(layer => layer.Name.Equals("Vanilla: Mouse Text"));
            if (resourceIndex == -1)
                return;

            layers.Insert(resourceIndex + 1, new LegacyGameInterfaceLayer(
                "TerrariaChaosLab: EocOverUI",
                delegate
                {
                    DrawEocOverUiStandalone(Main.spriteBatch);
                    return true;
                },
                InterfaceScaleType.UI
            ));
        }

        private static void DrawEocOverUiStandalone(SpriteBatch spriteBatch)
        {
            if (BreakoutBridgeSystem.OverlayOwnsDraw)
                return;

            int eocIdx = FindEoc();
            if (eocIdx == -1)
                return;

            NPC eoc = Main.npc[eocIdx];
            Matrix invUi = Matrix.Invert(Main.UIScaleMatrix);
            Vector2 eocVp = BreakoutBridgeSystem.WorldToViewport(eoc.Center);
            Vector2 eocUi = Vector2.Transform(eocVp, invUi);

            // Draw EoC above top-right hearts/mana during UI-eating states
            if (ModUiOwnsEocDraw)
            {
                Texture2D tex = TextureAssets.Npc[NPCID.EyeofCthulhu].Value;
                if (tex != null)
                {
                    int frameCount = Math.Max(1, Main.npcFrameCount[NPCID.EyeofCthulhu]);
                    int frameH = tex.Height / frameCount;
                    int frameIdx = Math.Clamp(eoc.frame.Y / Math.Max(1, frameH), 0, frameCount - 1);
                    Rectangle src = new Rectangle(0, frameIdx * frameH, tex.Width, frameH);
                    Vector2 origin = new Vector2(tex.Width * 0.5f, frameH * 0.5f);

                    Color worldLight = Lighting.GetColor((int)(eoc.Center.X / 16f), (int)(eoc.Center.Y / 16f));
                    Color tint = Color.Lerp(worldLight, Color.White, 0.25f);
                    if (State == EocActionState.EatManaGag && GagProgress > 0.01f)
                    {
                        tint = Color.Lerp(tint, new Color(165, 255, 195), GagProgress * 0.8f);
                    }

                    // Match world zoom scale relative to UI scale so size never pops!
                    float relScale = eoc.scale * (Main.GameViewMatrix.Zoom.X / Math.Max(0.1f, Main.UIScale));
                    Vector2 bodyScale = new Vector2(relScale * BodyScaleX, relScale * BodyScaleY);
                    spriteBatch.Draw(tex, eocUi, src, tint, eoc.rotation, origin, bodyScale, SpriteEffects.None, 0f);
                }
            }

            float uiMul = Main.GameViewMatrix.Zoom.X / Math.Max(0.1f, Main.UIScale);

            // 1. Mouth-front retch / mana spit pixel puff (EocRetchPuff.png - 4 frames)
            if (PuffFrame >= 0 && TexRetchPuff != null && TexRetchPuff.IsLoaded && TexRetchPuff.Value != null)
            {
                Texture2D puffTex = TexRetchPuff.Value;
                int pfH = puffTex.Height / 4;
                Rectangle pfSrc = new Rectangle(0, Math.Clamp(PuffFrame, 0, 3) * pfH, puffTex.Width, pfH);
                Vector2 pfOrigin = new Vector2(puffTex.Width * 0.5f, pfH * 0.2f);
                // EoC's mouth faces (rotation + Pi/2)
                float mouthAng = eoc.rotation + MathHelper.PiOver2;
                Vector2 mouthOffsetUi = new Vector2(MathF.Cos(mouthAng), MathF.Sin(mouthAng)) * (56f * uiMul);
                Color pfColor = PuffTint == "blue" ? new Color(125, 225, 255) : Color.White;
                spriteBatch.Draw(puffTex, eocUi + mouthOffsetUi, pfSrc, pfColor, eoc.rotation, pfOrigin, uiMul * 1.15f, SpriteEffects.None, 0f);
            }

            // 2. Spinning dizzy stars halo above EoC (EocDizzyRing.png - 6 frames, clears official top optic tendrils)
            if (DizzyFrame >= 0 && TexDizzyRing != null && TexDizzyRing.IsLoaded && TexDizzyRing.Value != null)
            {
                Texture2D dzTex = TexDizzyRing.Value;
                int dzH = dzTex.Height / 6;
                Rectangle dzSrc = new Rectangle(0, Math.Clamp(DizzyFrame, 0, 5) * dzH, dzTex.Width, dzH);
                Vector2 dzOrigin = new Vector2(dzTex.Width * 0.5f, dzH * 0.5f);
                Vector2 dzPos = eocUi + new Vector2(0f, -82f * uiMul);
                spriteBatch.Draw(dzTex, dzPos, dzSrc, Color.White, 0f, dzOrigin, uiMul * 1.05f, SpriteEffects.None, 0f);
            }

            // 3. Pixel-art speech bubble above EoC ("呕" / "呸" / "? ?? ???")
            if (BubbleKind != "none" && BubbleFrame >= 0)
            {
                Asset<Texture2D> bAsset = BubbleKind switch
                {
                    "retch" => TexBubbleRetch,
                    "disgust" => TexBubbleDisgust,
                    "think_heart" => TexBubbleThinkHeart,
                    "think_mana" => TexBubbleThinkMana,
                    _ => TexBubbleConfused
                };
                int totalFrames = (BubbleKind == "disgust" || BubbleKind == "think_heart" || BubbleKind == "think_mana") ? 4 : 6;

                if (bAsset != null && bAsset.IsLoaded && bAsset.Value != null)
                {
                    Texture2D bTex = bAsset.Value;
                    int bH = bTex.Height / totalFrames;
                    Rectangle bSrc = new Rectangle(0, Math.Clamp(BubbleFrame, 0, totalFrames - 1) * bH, bTex.Width, bH);
                    Vector2 bOrigin = new Vector2(bTex.Width * 0.5f, bH);
                    float bob = MathF.Sin(Main.GameUpdateCount * 0.2f) * 3f;
                    float yOff = DizzyFrame >= 0 ? -116f : -88f;
                    Vector2 bPos = eocUi + new Vector2(0f, yOff * uiMul + bob);
                    spriteBatch.Draw(bTex, bPos, bSrc, Color.White, 0f, bOrigin, uiMul * 1.08f * _bubblePopScale, SpriteEffects.None, 0f);
                }
            }
        }

        // =========================================================================
        // HELPERS
        // =========================================================================

        private static bool AcquireNextHeartTarget()
        {
            if (ResourceUiOverlay.TryGetRightmostVisibleHeart(out UiSlotInfo heart))
            {
                TargetHeartIndex = heart.Index;
                TargetUiViewport = heart.ViewportCenter;
                return true;
            }
            TargetHeartIndex = -1;
            return false;
        }

        private static bool AcquireManaTarget()
        {
            if (ResourceUiOverlay.TryGetTargetManaStar(out UiSlotInfo mana))
            {
                TargetManaIndex = mana.Index;
                TargetUiViewport = mana.ViewportCenter;
                return true;
            }
            TargetManaIndex = -1;
            return false;
        }

        private static void EnsurePhase2VisualState(NPC eoc)
        {
            if (eoc.ai[0] < 3f)
                eoc.ai[0] = 3f;
        }

        private static void FaceWorldPoint(NPC eoc, Vector2 targetWorld, float lerpAmount)
        {
            Vector2 diff = targetWorld - eoc.Center;
            if (diff.LengthSquared() < 1f) return;
            float desired = diff.ToRotation() - MathHelper.PiOver2;
            eoc.rotation = AngleLerp(eoc.rotation, desired, lerpAmount);
        }

        private static float AngleLerp(float cur, float target, float amount)
        {
            float diff = MathHelper.WrapAngle(target - cur);
            return cur + diff * amount;
        }

        private static Vector2 ViewportVelToWorldVel(Vector2 vpVel)
        {
            float zx = Math.Max(0.1f, Main.GameViewMatrix.Zoom.X);
            float zy = Math.Max(0.1f, Main.GameViewMatrix.Zoom.Y);
            return new Vector2(vpVel.X / zx, vpVel.Y / zy);
        }

        private static void SpawnBurstDust(Vector2 center, int count, int dustType, float speed)
        {
            for (int i = 0; i < count; i++)
            {
                int d = Dust.NewDust(
                    center - new Vector2(8f),
                    16,
                    16,
                    dustType,
                    Main.rand.NextFloat(-speed, speed),
                    Main.rand.NextFloat(-speed, speed),
                    0,
                    default,
                    1.35f
                );
                Main.dust[d].noGravity = dustType == DustID.ManaRegeneration || dustType == DustID.MagicMirror || dustType == DustID.YellowTorch;
            }
        }
    }
}
