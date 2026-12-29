using System;
using Microsoft.Xna.Framework;
using Microsoft.Xna.Framework.Graphics;
using Microsoft.Xna.Framework.Input;
using ReLogic.Content;
using Terraria;
using Terraria.Audio;
using Terraria.DataStructures;
using Terraria.ID;
using Terraria.ModLoader;

namespace TerrariaChaosLab.Systems
{
    public enum GuideSacrificeState
    {
        Idle = 0,
        Holding = 1,
        Thrown = 2,
        Dazed = 3
    }

    public enum GuideRevengeState
    {
        None = 0,
        ArmedForRespawn = 1,
        SpawnedStare = 2,
        WalkToPlayer = 3,
        HoistingCarry = 4,
        PlayerThrown = 5
    }

    /// <summary>
    /// Wall of Flesh Opening Act:
    ///   1. Press [G] anywhere (zero clicking/finding needed!) -> instantly pulls/spawns the REAL Guide NPC
    ///      (`NPCID.Guide`) straight into the player's raised hand (`握着向导胸前的衣服`)!
    ///   2. While held, the Guide dangles from his pinched chest shirt with full pendulum inertia, kicks wildly
    ///      in mid-air, screams with panic speech bubbles & sweat droplets, and tugs on the player's raised arm!
    ///   3. Left-Click (toward cursor) or press [G] again -> Player whips arm down and yeets the real Guide
    ///      tumbling into the lava!
    ///   4. Touching real lava triggers an authentic lava splash, kills the real Guide NPC, and summons the
    ///      REAL vanilla Wall of Flesh (`NPC.SpawnWOF`) right in the Underworld!
    ///   5. Press [H] (or Shift+G) -> Instant 1-second director retake (despawns WoF & respawns Guide right by player).
    /// </summary>
    public class GuideSacrificeSystem : ModSystem
    {
        public static GuideSacrificeState State { get; private set; } = GuideSacrificeState.Idle;
        public static int HeldGuideWhoAmI { get; private set; } = -1;
        public static int HeldGuideDir { get; private set; } = -1; // -1 = facing left (when player faces right)
        public static float PendulumAngle { get; private set; }
        public static float ArmRotation { get; private set; }
        public static int StruggleFrame { get; private set; }
        public static int PanicBubbleFrame { get; private set; }
        public static int ThrowAnimTicks { get; private set; }
        public static bool IsHoldingGuide => State == GuideSacrificeState.Holding && IsValidGuide(HeldGuideWhoAmI);
        public static bool IsGuideThrown => State == GuideSacrificeState.Thrown && IsValidGuide(HeldGuideWhoAmI);

        public static Asset<Texture2D> TexGuideStruggle { get; private set; }
        public static Asset<Texture2D> TexGuidePanicBubble { get; private set; }

        public static ModKeybind KeyGuideGrabThrow { get; private set; }
        public static ModKeybind KeyGuideReset { get; private set; }
        public static ModKeybind KeyGuideRevenge { get; private set; }

        // Symmetric Guide Revenge state (Ending Beat: Guide hoists REAL Player & throws into REAL lava!)
        public static GuideRevengeState RevengeState { get; private set; } = GuideRevengeState.None;
        public static int RevengeGuideWhoAmI { get; private set; } = -1;
        public static float RevengePendulumAngle { get; private set; }
        public static int RevengeThrowDir { get; private set; } = 1;
        public static bool IsRevengeControllingPlayer =>
            RevengeState == GuideRevengeState.SpawnedStare
            || RevengeState == GuideRevengeState.WalkToPlayer
            || RevengeState == GuideRevengeState.HoistingCarry
            || RevengeState == GuideRevengeState.PlayerThrown;
        public static bool IsRevengeHoisting => RevengeState == GuideRevengeState.HoistingCarry;

        private static bool _revengeSawPlayerDead;
        private static int _revengeTicks;
        private static float _revengeTargetLavaX;
        private static bool _revengeHasLavaTarget;
        private static float _revengePlayerSpin;
        private static int _revengeHoldLavaTicks;
        private static int _revengeGuideThrowArmTicks;
        private static readonly int[] PlayerKickLegFrames = { 5, 8, 12, 16, 19, 10 };

        public static bool IsRevengePlayerThrown => RevengeState == GuideRevengeState.PlayerThrown;
        public static bool IsRevengeStruggling =>
            RevengeState == GuideRevengeState.HoistingCarry || RevengeState == GuideRevengeState.PlayerThrown;
        public static int RevengeGuideThrowArmTicks => _revengeGuideThrowArmTicks;

        // Internal physics & choreography trackers
        private static float _pendulumVel;
        private static float _prevPlayerVelX;
        private static int _prevPlayerDir = 1;
        private static int _holdTicks;
        private static int _thrownTicks;
        private static int _dazedTicks;
        private static float _throwSpinSpeed;
        private static float _throwStartArmRot;
        private static int _throwDir = 1;
        private static int _pendingWofTicks;
        private static Vector2 _pendingWofPos;
        private static int _grabCooldownTicks;
        private static bool _prevMouseLeft;
        private static bool _prevRawGDown;
        private static bool _prevRawHDown;
        private static bool _prevRawJDown;
        private static int _yellIndex;

        private static readonly string[] HoldPanicLines =
        {
            "别扔我!!",
            "放我下来!!",
            "下面那是岩浆啊!!",
            "等等有话好说!!"
        };

        public override void Load()
        {
            if (Main.dedServ) return;

            TexGuideStruggle = ModContent.Request<Texture2D>("TerrariaChaosLab/Assets/Textures/GuideCollarStruggle");
            TexGuidePanicBubble = ModContent.Request<Texture2D>("TerrariaChaosLab/Assets/Textures/GuidePanicBubble");

            KeyGuideGrabThrow = KeybindLoader.RegisterKeybind(Mod, "GuideGrabThrow", "G");
            KeyGuideReset = KeybindLoader.RegisterKeybind(Mod, "GuideReset", "H");
            KeyGuideRevenge = KeybindLoader.RegisterKeybind(Mod, "GuideRevengeTrigger", "J");

            On_Player.PlayerFrame += Hook_PlayerFrameStruggle;
        }

        public override void Unload()
        {
            if (!Main.dedServ)
                On_Player.PlayerFrame -= Hook_PlayerFrameStruggle;
            TexGuideStruggle = null;
            TexGuidePanicBubble = null;
            KeyGuideGrabThrow = null;
            KeyGuideReset = null;
            KeyGuideRevenge = null;
            ResetRuntime();
        }

        /// <summary>
        /// Drives authentic vanilla Terraria frantic bicycle-kicking legs &amp; wildly flailing composite arms
        /// on the REAL local player while hoisted aloft and thrown into lava by the vengeful Guide!
        /// Runs immediately after vanilla Player.PlayerFrame() so PlayerDrawSet.BoringSetup renders our exact struggle pose.
        /// </summary>
        private static void Hook_PlayerFrameStruggle(On_Player.orig_PlayerFrame orig, Player self)
        {
            orig(self);

            if (self == null || !self.active || self.dead || self.whoAmI != Main.myPlayer)
                return;

            if (!IsRevengeStruggling)
                return;

            int tick = _revengeTicks;
            int dir = self.direction != 0 ? self.direction : 1;

            // 1. Frantic mid-air kicking legs (cycles wide Terraria stride & jump frames at ~20 fps!)
            int kickPeriod = RevengeState == GuideRevengeState.PlayerThrown ? 2 : 3;
            int legIdx = PlayerKickLegFrames[(tick / kickPeriod) % PlayerKickLegFrames.Length];
            self.legFrame = new Rectangle(0, legIdx * 56, 40, 56);

            // 2. Wild panic flailing of BOTH arms using native Terraria 1.4.4 CompositeArm!
            float speed = RevengeState == GuideRevengeState.PlayerThrown ? 0.72f : 0.56f;
            float waveA = MathF.Sin(tick * speed);
            float waveB = MathF.Sin(tick * speed + 1.9f);

            // Base angle raised overhead/outward (-dir * ~2.25 rad) + frantic ±0.85 rad flailing!
            float frontRot = -dir * (2.15f + waveA * 0.85f);
            float backRot = -dir * (2.05f - waveB * 0.88f);
            var frontStretch = waveA > 0.15f ? Player.CompositeArmStretchAmount.Full : Player.CompositeArmStretchAmount.ThreeQuarters;
            var backStretch = waveB > 0.15f ? Player.CompositeArmStretchAmount.Full : Player.CompositeArmStretchAmount.ThreeQuarters;

            self.SetCompositeArmFront(true, frontStretch, frontRot);
            self.SetCompositeArmBack(true, backStretch, backRot);
        }

        public override void OnWorldUnload()
        {
            ResetRuntime();
        }

        private static void ResetRuntime()
        {
            State = GuideSacrificeState.Idle;
            HeldGuideWhoAmI = -1;
            PendulumAngle = 0f;
            _pendulumVel = 0f;
            ArmRotation = 0f;
            StruggleFrame = 0;
            PanicBubbleFrame = 0;
            ThrowAnimTicks = 0;
            _holdTicks = 0;
            _thrownTicks = 0;
            _dazedTicks = 0;
            _pendingWofTicks = 0;
            _grabCooldownTicks = 0;
            _prevMouseLeft = false;
            _prevRawGDown = false;
            _prevRawHDown = false;
            _prevRawJDown = false;
            _yellIndex = 0;

            RevengeState = GuideRevengeState.None;
            RevengeGuideWhoAmI = -1;
            RevengePendulumAngle = 0f;
            _revengeSawPlayerDead = false;
            _revengeTicks = 0;
            _revengeHasLavaTarget = false;
            _revengeHoldLavaTicks = 0;
            _revengeGuideThrowArmTicks = 0;
        }

        public static void ArmGuideRevengeOnRespawn()
        {
            RevengeState = GuideRevengeState.ArmedForRespawn;
            RevengeGuideWhoAmI = -1;
            _revengeSawPlayerDead = false;
            _revengeTicks = 0;
        }

        public static void CancelGuideRevenge(Player player)
        {
            RevengeState = GuideRevengeState.None;
            RevengeGuideWhoAmI = -1;
            _revengeSawPlayerDead = false;
            _revengeTicks = 0;
            if (player != null && player.active)
                player.fullRotation = 0f;
        }

        public static void TriggerGuideRevengeNow(Player player)
        {
            if (player == null || !player.active || player.dead) return;

            // Cancel any active opening hold
            if (IsHoldingGuide)
                ReleaseGuideGentle();

            // Find or spawn real Guide 4.5 tiles in front of player at exact floor height!
            int spawnDir = player.direction != 0 ? player.direction : 1;
            int gIdx = FindAnyGuide();
            Vector2 desiredPos = new Vector2(player.Center.X + spawnDir * 72f, player.Bottom.Y - 22f);
            if (gIdx == -1)
            {
                var src = new EntitySource_Misc("GuideRevengeSpawn");
                gIdx = NPC.NewNPC(src, (int)desiredPos.X, (int)desiredPos.Y, NPCID.Guide);
            }
            if (!IsValidGuide(gIdx)) return;

            NPC guide = Main.npc[gIdx];
            guide.Center = desiredPos;
            guide.velocity = Vector2.Zero;
            guide.direction = -spawnDir;
            guide.spriteDirection = -spawnDir;
            guide.noGravity = false;
            guide.noTileCollide = false;
            guide.dontTakeDamage = true;
            guide.lavaImmune = true;
            guide.life = guide.lifeMax;
            guide.timeLeft = 7200;

            // White respawn puff around Guide so viewers instantly read "Guide just respawned right here!"
            for (int i = 0; i < 22; i++)
            {
                int d = Dust.NewDust(guide.position, guide.width, guide.height, DustID.Cloud, Main.rand.NextFloat(-2.5f, 2.5f), Main.rand.NextFloat(-3.5f, 1.5f), 60, Color.White, 1.35f);
                Main.dust[d].noGravity = true;
            }

            SoundEngine.PlaySound(SoundID.Item6 with { Volume = 0.85f, Pitch = 0.15f }, guide.Center);
            CombatText.NewText(new Rectangle((int)guide.Center.X - 48, (int)guide.Top.Y - 36, 96, 24), new Color(255, 240, 120), "刚刚谁扔的我？", dramatic: true);

            // Pre-scan nearest real lava pool edge within +-48 tiles so Guide carries Player straight to real lava!
            _revengeHasLavaTarget = TryFindNearestLavaEdge(player.Center, out _revengeTargetLavaX, out int lavaThrowDir);
            RevengeThrowDir = _revengeHasLavaTarget ? lavaThrowDir : (player.direction != 0 ? player.direction : 1);

            RevengeGuideWhoAmI = gIdx;
            RevengeState = GuideRevengeState.SpawnedStare;
            RevengePendulumAngle = 0f;
            _revengeTicks = 0;
            _revengeHoldLavaTicks = 0;
        }

        private static bool TryFindNearestLavaEdge(Vector2 originWorld, out float standWorldX, out int throwDir)
        {
            standWorldX = originWorld.X + 80f;
            throwDir = 1;

            int baseTx = (int)(originWorld.X / 16f);
            int baseTy = (int)(originWorld.Y / 16f);
            int bestDist = int.MaxValue;
            bool found = false;

            for (int dx = -48; dx <= 48; dx++)
            {
                if (Math.Abs(dx) < 2) continue;
                int tx = Math.Clamp(baseTx + dx, 10, Main.maxTilesX - 10);
                for (int dy = -6; dy <= 14; dy++)
                {
                    int ty = Math.Clamp(baseTy + dy, 10, Main.maxTilesY - 10);
                    Tile t = Framing.GetTileSafely(tx, ty);
                    if (t.LiquidType == LiquidID.Lava && t.LiquidAmount >= 64)
                    {
                        int dist = Math.Abs(dx);
                        if (dist < bestDist)
                        {
                            bestDist = dist;
                            throwDir = dx >= 0 ? 1 : -1;
                            // Stand 2 tiles before the lava edge so throwing forward drops player cleanly into the pool!
                            standWorldX = (tx - throwDir * 2.5f) * 16f;
                            found = true;
                        }
                        break;
                    }
                }
            }

            return found;
        }

        public static bool IsValidGuide(int whoAmI)
        {
            return whoAmI >= 0 && whoAmI < Main.maxNPCs && Main.npc[whoAmI].active && Main.npc[whoAmI].type == NPCID.Guide;
        }

        public static bool IsTrackedGuide(NPC npc)
        {
            if (npc == null || !npc.active || npc.type != NPCID.Guide)
                return false;
            if (npc.whoAmI == HeldGuideWhoAmI && State != GuideSacrificeState.Idle)
                return true;
            if (npc.whoAmI == RevengeGuideWhoAmI && RevengeState != GuideRevengeState.None && RevengeState != GuideRevengeState.ArmedForRespawn)
                return true;
            return false;
        }

        public static bool ShouldBlockItemUse()
        {
            return IsHoldingGuide || ThrowAnimTicks > 0 || IsRevengeControllingPlayer;
        }

        public override void PostUpdateEverything()
        {
            if (Main.dedServ || Main.gameMenu) return;

            Player player = Main.LocalPlayer;
            if (player == null || !player.active) return;

            if (_grabCooldownTicks > 0) _grabCooldownTicks--;
            if (_revengeGuideThrowArmTicks > 0) _revengeGuideThrowArmTicks--;

            // Delayed dramatic WoF summon beat right after Guide burns in real lava!
            if (_pendingWofTicks > 0)
            {
                _pendingWofTicks--;
                if (_pendingWofTicks % 4 == 0)
                {
                    // Bubbling lava heat column foreshadowing Wall of Flesh!
                    for (int i = 0; i < 6; i++)
                    {
                        int d = Dust.NewDust(_pendingWofPos + new Vector2(Main.rand.NextFloat(-48f, 48f), -12f), 12, 12, DustID.Lava, 0f, Main.rand.NextFloat(-5f, -2f), 0, default, 1.5f);
                        Main.dust[d].noGravity = false;
                    }
                }
                if (_pendingWofTicks == 0)
                {
                    TrySummonWallOfFlesh(_pendingWofPos);
                }
            }

            if (ThrowAnimTicks > 0)
                ThrowAnimTicks--;

            bool mouseLeftJustPressed = Main.mouseLeft && !_prevMouseLeft;
            _prevMouseLeft = Main.mouseLeft;

            bool canReadRawKeys = !Main.drawingPlayerChat && !Main.editSign && !Main.editChest && !Main.blockInput;
            bool rawGDown = canReadRawKeys && Main.keyState.IsKeyDown(Keys.G);
            bool rawGJustPressed = rawGDown && !_prevRawGDown;
            _prevRawGDown = rawGDown;

            bool rawHDown = canReadRawKeys && Main.keyState.IsKeyDown(Keys.H);
            bool rawHJustPressed = rawHDown && !_prevRawHDown;
            _prevRawHDown = rawHDown;

            bool rawJDown = canReadRawKeys && Main.keyState.IsKeyDown(Keys.J);
            bool rawJJustPressed = rawJDown && !_prevRawJDown;
            _prevRawJDown = rawJDown;

            bool shiftDown = Main.keyState.PressingShift();

            // Always accept direct physical [G] / [H] / [J] key presses OR configured ModKeybinds!
            bool keybindGJustPressed = KeyGuideGrabThrow != null && KeyGuideGrabThrow.JustPressed;
            bool anyGJustPressed = rawGJustPressed || keybindGJustPressed;

            if (rawHJustPressed || (KeyGuideReset != null && KeyGuideReset.JustPressed)
                || (shiftDown && anyGJustPressed))
            {
                QuickResetForRetake(player);
                return;
            }

            // Manual Guide Revenge hotkey: [J] -> immediately test/re-shoot Ending Beat!
            if ((rawJJustPressed || (KeyGuideRevenge != null && KeyGuideRevenge.JustPressed)) && !player.dead)
            {
                TriggerGuideRevengeNow(player);
                return;
            }

            // Drive Symmetric Guide Revenge sequence (ArmedForRespawn -> SpawnedStare -> WalkToPlayer -> HoistingCarry -> PlayerThrown)
            if (RevengeState != GuideRevengeState.None)
            {
                UpdateGuideRevenge(player);
                if (RevengeState != GuideRevengeState.None && RevengeState != GuideRevengeState.ArmedForRespawn)
                    return;
            }

            if (player.dead)
            {
                if (IsHoldingGuide)
                    ReleaseGuideGentle();
                return;
            }

            bool keyPressed = !shiftDown && anyGJustPressed;

            // Press [G] ANYWHERE (no clicking/finding Guide required!) -> instantly pull/spawn the real Guide straight into your hand!
            if (State != GuideSacrificeState.Holding && keyPressed && _grabCooldownTicks == 0)
            {
                BeginGrabGuide(player);
                return;
            }

            if (State == GuideSacrificeState.Holding)
            {
                if (!IsValidGuide(HeldGuideWhoAmI))
                {
                    State = GuideSacrificeState.Idle;
                    HeldGuideWhoAmI = -1;
                    return;
                }

                // Never allow clicking/talking to the Guide while holding him
                if (player.talkNPC == HeldGuideWhoAmI)
                    player.SetTalkNPC(-1);

                // Throw trigger: Left-Click (aimed toward mouse!) OR press [G] again (crisp cinematic downward-forward toss!)
                bool clickThrow = mouseLeftJustPressed && !player.mouseInterface && _holdTicks >= 10;
                if (clickThrow || (keyPressed && _holdTicks >= 10))
                {
                    ThrowHeldGuide(player, aimedAtMouse: clickThrow);
                    return;
                }

                UpdateHoldingPhysics(player);
            }
        }

        private static void BeginGrabGuide(Player player)
        {
            CancelGuideRevenge(player);

            int dir = player.direction != 0 ? player.direction : 1;
            ArmRotation = -dir * (MathHelper.PiOver2 + 0.28f);
            HeldGuideDir = -dir;
            Vector2 handPos = GetPlayerFrontHandWorldPos(player, ArmRotation);
            Vector2 holdCenter = handPos + new Vector2(dir * 16f, -4f);

            // Find ANY live Guide anywhere in the world; if dead/missing, spawn a fresh real Guide straight into your hand!
            int gIdx = FindAnyGuide();
            if (gIdx == -1)
            {
                var src = new EntitySource_Misc("GuideSacrificeGrab");
                gIdx = NPC.NewNPC(src, (int)holdCenter.X, (int)holdCenter.Y, NPCID.Guide);
            }

            if (!IsValidGuide(gIdx)) return;

            NPC guide = Main.npc[gIdx];
            // ALWAYS snap the Guide straight into the player's raised hand on frame 0 — zero need to find or click him!
            guide.Center = holdCenter;
            guide.velocity = Vector2.Zero;
            guide.direction = HeldGuideDir;
            guide.spriteDirection = HeldGuideDir;
            guide.noGravity = true;
            guide.noTileCollide = true;
            guide.dontTakeDamage = true;
            guide.life = guide.lifeMax;
            guide.timeLeft = 7200;

            HeldGuideWhoAmI = gIdx;
            State = GuideSacrificeState.Holding;
            _holdTicks = 0;
            _pendulumVel = dir * -0.14f;
            PendulumAngle = dir * -0.18f;
            guide.rotation = PendulumAngle;
            _prevPlayerVelX = player.velocity.X;
            _prevPlayerDir = dir;
            _yellIndex = 0;
            _grabCooldownTicks = 12;

            // Cancel any active weapon swing or open Guide chat dialog cleanly
            player.itemAnimation = 0;
            player.itemTime = 0;
            if (player.talkNPC == gIdx)
                player.SetTalkNPC(-1);

            SoundEngine.PlaySound(SoundID.Item1 with { Volume = 0.85f, Pitch = 0.25f }, holdCenter);
            SoundEngine.PlaySound(SoundID.NPCHit1 with { Volume = 0.65f, Pitch = 0.45f }, holdCenter);
            CombatText.NewText(guide.Hitbox, new Color(255, 240, 120), "？！", dramatic: true);
        }

        private static void UpdateHoldingPhysics(Player player)
        {
            _holdTicks++;

            // 1. Player flips direction -> kick the dangled Guide's pendulum realistically!
            if (player.direction != _prevPlayerDir)
            {
                _pendulumVel += player.direction * -0.22f;
                _prevPlayerDir = player.direction;
            }

            // Horizontal acceleration drives natural ragdoll swing from the pinched shirt collar!
            float accelX = player.velocity.X - _prevPlayerVelX;
            _prevPlayerVelX = player.velocity.X;

            // Frantic high-frequency squirming torque as Guide kicks his legs!
            float squirmTorque = MathF.Sin(_holdTicks * 0.48f) * 0.018f + MathF.Sin(_holdTicks * 0.93f) * 0.010f;
            float springRest = -PendulumAngle * 0.095f;
            float damping = -_pendulumVel * 0.14f;
            float accelKick = MathHelper.Clamp(-accelX * 0.032f - player.velocity.X * 0.008f, -0.09f, 0.09f);

            _pendulumVel += springRest + damping + accelKick + squirmTorque;
            _pendulumVel = MathHelper.Clamp(_pendulumVel, -0.35f, 0.35f);
            PendulumAngle = MathHelper.Clamp(PendulumAngle + _pendulumVel, -0.58f, 0.58f);

            // 2. Player outstretched raised front arm rotation (tugging slightly as Guide thrashes!)
            float tugBob = MathF.Sin(_holdTicks * 0.46f) * 0.045f;
            // In Terraria: 0 = straight down; -Pi/2 = right; -Pi/2 - 0.28 = raised ~16 deg above horizontal
            // Keeps Player's eye & helmet 100% uncovered while clearly hoisting the Guide out by his pulled chest shirt!
            ArmRotation = -player.direction * (MathHelper.PiOver2 + 0.28f) + tugBob;

            // 3. Guide always stares straight back at the Player in sheer terror!
            HeldGuideDir = -player.direction;

            // Fast 18-20fps kicking-leg + flailing-arm cycle (6 frames)
            StruggleFrame = (_holdTicks / 3) % 6;
            // Panic bubble cycles !? -> !!! urgently
            PanicBubbleFrame = (_holdTicks / 10) % 4;

            // Sync real Guide NPC world position to the exact center of the 48x56 drawn Guide body!
            Vector2 handPos = GetPlayerFrontHandWorldPos(player, ArmRotation);
            NPC guide = Main.npc[HeldGuideWhoAmI];
            Vector2 holdCenter = handPos + new Vector2(player.direction * 16f, -4f);
            guide.Center = holdCenter;
            guide.velocity = Vector2.Zero;
            guide.direction = HeldGuideDir;
            guide.spriteDirection = HeldGuideDir;
            guide.rotation = PendulumAngle;
            guide.noGravity = true;
            guide.noTileCollide = true;
            guide.dontTakeDamage = true;

            // Flying panicked sweat droplets from Guide's forehead!
            if (_holdTicks % 8 == 0)
            {
                Vector2 browPos = handPos + new Vector2(player.direction * 12f, -24f);
                int d = Dust.NewDust(browPos, 10, 6, DustID.Water, player.direction * Main.rand.NextFloat(1.0f, 2.8f), Main.rand.NextFloat(-2.6f, -1.0f), 80, new Color(120, 220, 255), 0.85f);
                Main.dust[d].noGravity = false;
            }

            // Periodic funny panic text yells (never spammy)
            if (_holdTicks == 24 || (_holdTicks > 24 && (_holdTicks - 24) % 72 == 0))
            {
                string line = HoldPanicLines[_yellIndex % HoldPanicLines.Length];
                _yellIndex++;
                CombatText.NewText(new Rectangle((int)holdCenter.X - 20, (int)holdCenter.Y - 38, 40, 20), new Color(255, 225, 110), line, dramatic: false);
                SoundEngine.PlaySound(SoundID.NPCHit1 with { Volume = 0.45f, Pitch = Main.rand.NextFloat(0.35f, 0.60f) }, holdCenter);
            }
        }

        private static void ThrowHeldGuide(Player player, bool aimedAtMouse)
        {
            if (!IsValidGuide(HeldGuideWhoAmI)) return;

            NPC guide = Main.npc[HeldGuideWhoAmI];
            Vector2 handPos = GetPlayerFrontHandWorldPos(player, ArmRotation);

            Vector2 throwVel;
            if (aimedAtMouse)
            {
                Vector2 toMouse = Main.MouseWorld - handPos;
                if (toMouse.LengthSquared() < 16f)
                    toMouse = new Vector2(player.direction * 8f, 6f);
                toMouse.Normalize();

                // Face toward mouse throw direction cleanly!
                if (MathF.Abs(toMouse.X) > 0.15f)
                    player.direction = toMouse.X >= 0f ? 1 : -1;

                // Punchy, weighty throw feel (if aiming downward, hurl decisively straight down into lava!)
                float speed = toMouse.Y > 0.2f ? 11.5f : 10.2f;
                throwVel = toMouse * speed;
                // Slight natural downward throw snap so he plunges decisively when tossed forward
                if (throwVel.Y > -2.0f)
                    throwVel.Y += 1.6f;
            }
            else
            {
                // [G] one-button cinematic downward-forward yeet straight into the lava pit in front of player!
                throwVel = new Vector2(player.direction * 6.5f, 5.0f);
            }

            guide.Center = handPos + new Vector2(player.direction * 16f, -4f);
            guide.velocity = throwVel;
            guide.noGravity = true; // Custom single-source gravity in UpdateGuideAI avoids double-gravity with vanilla NPC update
            guide.noTileCollide = false;
            guide.dontTakeDamage = false;
            guide.lavaImmune = false;

            _throwDir = player.direction;
            _throwSpinSpeed = player.direction * 0.26f;
            _throwStartArmRot = ArmRotation;
            ThrowAnimTicks = 18;
            _thrownTicks = 0;
            _grabCooldownTicks = 20;
            State = GuideSacrificeState.Thrown;

            SoundEngine.PlaySound(SoundID.Item1 with { Volume = 1.0f, Pitch = -0.25f }, handPos);
            SoundEngine.PlaySound(SoundID.NPCHit1 with { Volume = 0.85f, Pitch = 0.55f }, handPos);
            CombatText.NewText(guide.Hitbox, new Color(255, 110, 80), "啊啊啊啊——!!", dramatic: true);

            // Crisp air-whoosh dust puff from the Player's throwing hand
            for (int i = 0; i < 10; i++)
            {
                int d = Dust.NewDust(handPos - new Vector2(6, 6), 12, 12, DustID.Cloud, throwVel.X * 0.35f + Main.rand.NextFloat(-1.5f, 1.5f), throwVel.Y * 0.35f + Main.rand.NextFloat(-1.5f, 1.5f), 80, default, 1.05f);
                Main.dust[d].noGravity = true;
            }
        }

        private static void ReleaseGuideGentle()
        {
            if (IsValidGuide(HeldGuideWhoAmI))
            {
                NPC guide = Main.npc[HeldGuideWhoAmI];
                guide.noGravity = false;
                guide.noTileCollide = false;
                guide.dontTakeDamage = false;
                guide.rotation = 0f;
            }
            State = GuideSacrificeState.Idle;
            HeldGuideWhoAmI = -1;
        }

        public static void UpdatePlayerArm(Player player)
        {
            if (player == null || !player.active || player.dead) return;

            if (IsHoldingGuide)
            {
                player.SetCompositeArmFront(true, Player.CompositeArmStretchAmount.Full, ArmRotation);
            }
            else if (ThrowAnimTicks > 0)
            {
                // Snappy downward-forward follow-through whip after throwing the Guide!
                float t = 1f - (ThrowAnimTicks / 18f);
                float eased = 1f - MathF.Pow(1f - t, 3f);
                float endRot = -_throwDir * 0.22f; // Arm whipped down-forward
                float curRot = MathHelper.Lerp(_throwStartArmRot, endRot, eased);
                player.SetCompositeArmFront(true, Player.CompositeArmStretchAmount.Full, curRot);
            }
        }

        public static Vector2 GetPlayerFrontHandWorldPos(Player player, float armRot)
        {
            // Exact native Terraria 1.4.4 hand position (tracks run bobbing, gravity, facing, mount automatically!)
            return player.GetFrontHandPosition(Player.CompositeArmStretchAmount.Full, armRot);
        }

        /// <summary>
        /// Drives the real Guide NPC while Holding / Thrown / Dazed.
        /// Returns false to suppress vanilla walking AI while tracked.
        /// </summary>
        public static bool UpdateGuideAI(NPC npc)
        {
            if (!IsTrackedGuide(npc))
                return true;

            if (IsTrackedGuide(npc) && npc.whoAmI == RevengeGuideWhoAmI && RevengeState != GuideRevengeState.None && RevengeState != GuideRevengeState.ArmedForRespawn)
            {
                npc.timeLeft = 7200;
                npc.dontTakeDamage = true;
                npc.lavaImmune = true;
                return false;
            }

            if (State == GuideSacrificeState.Holding)
            {
                npc.timeLeft = 7200;
                npc.velocity = Vector2.Zero;
                return false;
            }

            if (State == GuideSacrificeState.Thrown)
            {
                _thrownTicks++;
                npc.timeLeft = 7200;
                npc.noGravity = true; // We apply exact gravity below so vanilla UpdateNPC doesn't double-apply it
                npc.noTileCollide = false;
                npc.dontTakeDamage = false;

                // Gravity & energetic spin tumble while flying into lava!
                npc.velocity.Y = MathF.Min(npc.velocity.Y + 0.36f, 14.5f);
                if (npc.collideX)
                    npc.velocity.X = -npc.velocity.X * 0.35f;
                npc.rotation += _throwSpinSpeed;
                StruggleFrame = (_thrownTicks / 2) % 6;

                // Panic sweat/wind trail while falling
                if (_thrownTicks % 3 == 0)
                {
                    int d = Dust.NewDust(npc.position, npc.width, npc.height, DustID.Water, -npc.velocity.X * 0.2f, -npc.velocity.Y * 0.2f, 90, new Color(130, 220, 255), 0.75f);
                    Main.dust[d].noGravity = true;
                }

                // REAL LAVA HIT DETECTION -> Burn real Guide + Summon real Wall of Flesh!
                bool hitLava = npc.lavaWet || Collision.LavaCollision(npc.position, npc.width, npc.height);
                if (hitLava)
                {
                    TriggerGuideLavaSacrifice(npc);
                    return false;
                }

                // Landed on solid ground safely (not lava) -> comical bounce & brief daze!
                if (_thrownTicks >= 10 && MathF.Abs(npc.velocity.Y) < 0.05f && npc.collideY)
                {
                    SoundEngine.PlaySound(SoundID.NPCHit1 with { Volume = 0.85f, Pitch = -0.15f }, npc.Center);
                    CombatText.NewText(npc.Hitbox, Color.Orange, "哎哟!", dramatic: false);
                    for (int i = 0; i < 10; i++)
                    {
                        int d = Dust.NewDust(npc.BottomLeft, npc.width, 6, DustID.Smoke, Main.rand.NextFloat(-2f, 2f), Main.rand.NextFloat(-1.5f, -0.3f), 100, default, 1.0f);
                        Main.dust[d].noGravity = true;
                    }
                    npc.noGravity = false;
                    npc.velocity.X *= 0.25f;
                    npc.rotation = 0f;
                    _dazedTicks = 40;
                    State = GuideSacrificeState.Dazed;
                    return false;
                }

                // Safety timeout (e.g., fell off-screen for > 5 seconds)
                if (_thrownTicks > 300)
                {
                    npc.noGravity = false;
                    npc.rotation = 0f;
                    State = GuideSacrificeState.Idle;
                    HeldGuideWhoAmI = -1;
                }

                return false;
            }

            if (State == GuideSacrificeState.Dazed)
            {
                _dazedTicks--;
                npc.noGravity = false;
                npc.velocity.X *= 0.82f;
                npc.rotation = MathF.Sin(_dazedTicks * 0.45f) * 0.14f;
                if (_dazedTicks <= 0)
                {
                    npc.rotation = 0f;
                    State = GuideSacrificeState.Idle;
                    HeldGuideWhoAmI = -1;
                }
                return false;
            }

            return true;
        }

        private static void TriggerGuideLavaSacrifice(NPC guide)
        {
            Vector2 lavaPos = guide.Center;

            // Huge unmistakable fiery lava splash!
            SoundEngine.PlaySound(SoundID.Splash with { Volume = 1.0f, Pitch = -0.25f }, lavaPos);
            SoundEngine.PlaySound(SoundID.Item14 with { Volume = 0.9f, Pitch = -0.30f }, lavaPos);
            SoundEngine.PlaySound(SoundID.NPCDeath1 with { Volume = 1.0f, Pitch = 0.05f }, lavaPos);

            for (int i = 0; i < 42; i++)
            {
                int d = Dust.NewDust(lavaPos - new Vector2(18, 12), 36, 20, DustID.Lava, Main.rand.NextFloat(-5.5f, 5.5f), Main.rand.NextFloat(-9.5f, -2.5f), 0, default, Main.rand.NextFloat(1.3f, 2.2f));
                Main.dust[d].noGravity = false;
            }
            for (int i = 0; i < 24; i++)
            {
                int d = Dust.NewDust(lavaPos - new Vector2(16, 12), 32, 20, DustID.Torch, Main.rand.NextFloat(-4f, 4f), Main.rand.NextFloat(-7f, -1.5f), 0, default, 1.9f);
                Main.dust[d].noGravity = true;
            }
            for (int i = 0; i < 16; i++)
            {
                int d = Dust.NewDust(lavaPos - new Vector2(16, 16), 32, 16, DustID.Smoke, Main.rand.NextFloat(-2.5f, 2.5f), Main.rand.NextFloat(-4f, -1f), 90, default, 1.6f);
                Main.dust[d].noGravity = true;
            }

            // Genuinely kill the real Guide NPC (broadcasts authentic red "向导 XXX 已被杀害!" & spawns real gore!)
            guide.dontTakeDamage = false;
            guide.immortal = false;
            guide.lavaImmune = false;
            guide.rotation = 0f;
            guide.StrikeInstantKill();

            State = GuideSacrificeState.Idle;
            HeldGuideWhoAmI = -1;

            // Notify DesktopOverlay immediately so the 1080p full-screen Wall of Flesh erupts from the left edge!
            WofBreakoutSystem.GuideSacrificedFlag = true;
            BreakoutBridgeSystem.PushBorderEvent("wof_guide_sacrificed", lavaPos, 1f);

            // Schedule dramatic 0.36s beat -> Summon real vanilla Wall of Flesh!
            _pendingWofPos = lavaPos;
            _pendingWofTicks = 22;
        }

        private static void UpdateGuideRevenge(Player player)
        {
            if (RevengeState == GuideRevengeState.ArmedForRespawn)
            {
                if (player.dead)
                {
                    _revengeSawPlayerDead = true;
                    if (player.respawnTimer > 75)
                        player.respawnTimer = 75;
                    return;
                }

                // Trigger 0.45s after player respawns right at the Hell bed!
                if (_revengeSawPlayerDead)
                {
                    _revengeTicks++;
                    if (_revengeTicks >= 28)
                    {
                        TriggerGuideRevengeNow(player);
                    }
                }
                return;
            }

            if (!IsValidGuide(RevengeGuideWhoAmI))
            {
                CancelGuideRevenge(player);
                return;
            }

            NPC guide = Main.npc[RevengeGuideWhoAmI];
            _revengeTicks++;

            if (RevengeState == GuideRevengeState.SpawnedStare)
            {
                guide.velocity.X *= 0.8f;
                int facePlayer = player.Center.X >= guide.Center.X ? 1 : -1;
                guide.direction = facePlayer;
                guide.spriteDirection = facePlayer;
                player.direction = -facePlayer;
                player.velocity.X *= 0.6f;

                // 0.65s dramatic stare after popping "刚刚谁扔的我？"
                if (_revengeTicks >= 40)
                {
                    RevengeState = GuideRevengeState.WalkToPlayer;
                    _revengeTicks = 0;
                }
                return;
            }

            if (RevengeState == GuideRevengeState.WalkToPlayer)
            {
                float dx = player.Center.X - guide.Center.X;
                int moveDir = dx >= 0f ? 1 : -1;
                guide.direction = moveDir;
                guide.spriteDirection = moveDir;
                guide.velocity.X = moveDir * 3.8f;
                guide.frameCounter += 0.25;
                player.velocity.X *= 0.5f;

                if (MathF.Abs(dx) <= 34f || _revengeTicks >= 80)
                {
                    guide.velocity.X = 0f;
                    RevengeState = GuideRevengeState.HoistingCarry;
                    _revengeTicks = 0;
                    _revengeHoldLavaTicks = 0;
                    SoundEngine.PlaySound(SoundID.Item1 with { Volume = 0.9f, Pitch = 0.2f }, player.Center);
                    SoundEngine.PlaySound(SoundID.NPCHit1 with { Volume = 0.7f, Pitch = 0.35f }, player.Center);
                    CombatText.NewText(player.Hitbox, new Color(255, 235, 110), "？！", dramatic: true);
                }
                return;
            }

            if (RevengeState == GuideRevengeState.HoistingCarry)
            {
                // Walk hoisted player directly to the nearest real lava pool edge!
                float targetX = _revengeHasLavaTarget ? _revengeTargetLavaX : (guide.Center.X + RevengeThrowDir * 64f);
                float dx = targetX - guide.Center.X;
                bool atEdge = MathF.Abs(dx) <= 18f || _revengeTicks >= 110;

                if (!atEdge)
                {
                    int moveDir = dx >= 0f ? 1 : -1;
                    guide.direction = moveDir;
                    guide.spriteDirection = moveDir;
                    guide.velocity.X = moveDir * 3.4f;
                }
                else
                {
                    guide.velocity.X *= 0.6f;
                    guide.direction = RevengeThrowDir;
                    guide.spriteDirection = RevengeThrowDir;
                    _revengeHoldLavaTicks++;
                }

                // Frantic squirming pendulum swing of the REAL player hoisted aloft by their collar!
                float squirm = MathF.Sin(_revengeTicks * 0.46f) * 0.17f + MathF.Sin(_revengeTicks * 0.89f) * 0.09f;
                RevengePendulumAngle = MathHelper.Clamp(squirm + guide.velocity.X * -0.055f, -0.46f, 0.46f);
                Vector2 squirmJitter = new Vector2(MathF.Sin(_revengeTicks * 0.65f) * 1.6f, MathF.Cos(_revengeTicks * 0.82f) * 1.5f);
                Vector2 hoistPos = guide.Center + new Vector2(guide.direction * 20f, -34f) + squirmJitter;
                player.Center = hoistPos;
                player.velocity = Vector2.Zero;
                player.direction = -guide.direction;
                player.fullRotation = RevengePendulumAngle;
                player.fullRotationOrigin = new Vector2(player.width * 0.5f, 8f);
                player.fallStart = (int)(player.position.Y / 16f);
                player.itemAnimation = 0;

                // Animate Guide's walking legs smoothly while marching the struggling player toward lava!
                if (MathF.Abs(guide.velocity.X) > 0.4f)
                    guide.frameCounter += 0.28;

                // Frantic flying panic sweat droplets!
                if (_revengeTicks % 6 == 0)
                {
                    int d = Dust.NewDust(player.TopLeft, player.width, 8, DustID.Water, guide.direction * Main.rand.NextFloat(1.0f, 2.6f), Main.rand.NextFloat(-2.6f, -1.0f), 80, new Color(120, 220, 255), 0.85f);
                    Main.dust[d].noGravity = false;
                }

                if (_revengeTicks == 16)
                {
                    CombatText.NewText(new Rectangle((int)player.Center.X - 30, (int)player.Top.Y - 34, 60, 20), new Color(255, 195, 95), "别扔我!!", dramatic: true);
                    SoundEngine.PlaySound(SoundID.NPCHit1 with { Volume = 0.45f, Pitch = 0.45f }, player.Center);
                }
                else if (_revengeTicks == 56)
                {
                    CombatText.NewText(new Rectangle((int)player.Center.X - 36, (int)player.Top.Y - 36, 72, 20), new Color(255, 220, 110), "放我下来!!", dramatic: false);
                    SoundEngine.PlaySound(SoundID.NPCHit1 with { Volume = 0.40f, Pitch = 0.55f }, player.Center);
                }

                // Hold struggling aloft at the lava edge for ~0.75s so viewers clearly see the kicking struggle, then HURL DOWN into lava!
                if (_revengeHoldLavaTicks >= 42)
                {
                    RevengeState = GuideRevengeState.PlayerThrown;
                    _revengeTicks = 0;
                    _revengeGuideThrowArmTicks = 20;
                    _revengePlayerSpin = guide.direction * 0.30f;
                    // Decisive forward-downward toss straight into the real lava pool!
                    player.velocity = new Vector2(guide.direction * 6.8f, 1.4f);
                    SoundEngine.PlaySound(SoundID.Item1 with { Volume = 1.0f, Pitch = -0.25f }, guide.Center);
                    SoundEngine.PlaySound(SoundID.NPCHit1 with { Volume = 0.85f, Pitch = 0.45f }, player.Center);
                    CombatText.NewText(player.Hitbox, new Color(255, 95, 70), "啊啊啊啊——!!", dramatic: true);

                    for (int i = 0; i < 10; i++)
                    {
                        int d = Dust.NewDust(player.Center - new Vector2(8, 8), 16, 16, DustID.Cloud, guide.direction * Main.rand.NextFloat(1.5f, 4.0f), Main.rand.NextFloat(-1.0f, 2.5f), 80, default, 1.05f);
                        Main.dust[d].noGravity = true;
                    }
                }
                return;
            }

            if (RevengeState == GuideRevengeState.PlayerThrown)
            {
                guide.velocity.X *= 0.8f;
                player.fullRotation += _revengePlayerSpin;
                player.fullRotationOrigin = new Vector2(player.width * 0.5f, player.height * 0.5f);

                // Panic sweat/air trail while tumbling down into the lava!
                if (_revengeTicks % 3 == 0)
                {
                    int d = Dust.NewDust(player.position, player.width, player.height, DustID.Water, -player.velocity.X * 0.2f, -player.velocity.Y * 0.2f, 90, new Color(130, 220, 255), 0.78f);
                    Main.dust[d].noGravity = true;
                }

                bool hitLava = player.lavaWet || Collision.LavaCollision(player.position, player.width, player.height);
                if (hitLava || _revengeTicks >= 95)
                {
                    Vector2 splashPos = player.Center;
                    SoundEngine.PlaySound(SoundID.Splash with { Volume = 1.0f, Pitch = -0.25f }, splashPos);
                    SoundEngine.PlaySound(SoundID.Item14 with { Volume = 0.95f, Pitch = -0.30f }, splashPos);
                    SoundEngine.PlaySound(SoundID.NPCDeath1 with { Volume = 0.9f, Pitch = 0.05f }, splashPos);

                    for (int i = 0; i < 48; i++)
                    {
                        int d = Dust.NewDust(splashPos - new Vector2(18, 12), 36, 20, DustID.Lava, Main.rand.NextFloat(-5.5f, 5.5f), Main.rand.NextFloat(-9.5f, -2.5f), 0, default, Main.rand.NextFloat(1.3f, 2.2f));
                        Main.dust[d].noGravity = false;
                    }
                    for (int i = 0; i < 24; i++)
                    {
                        int d = Dust.NewDust(splashPos - new Vector2(16, 12), 32, 20, DustID.Torch, Main.rand.NextFloat(-4f, 4f), Main.rand.NextFloat(-7f, -1.5f), 0, default, 1.9f);
                        Main.dust[d].noGravity = true;
                    }

                    player.fullRotation = 0f;
                    RevengeState = GuideRevengeState.None;
                    RevengeGuideWhoAmI = -1;
                    BreakoutBridgeSystem.DealRealDramaDamage(player, 9999, RevengeThrowDir, $"{player.name} 被向导扔进了岩浆！", allowKill: true);
                }
            }
        }

        private static void TrySummonWallOfFlesh(Vector2 lavaPos)
        {
            if (NPC.AnyNPCs(NPCID.WallofFlesh))
                return;

            // Check Underworld depth (vanilla Terraria requirement for NPC.SpawnWOF)
            if (lavaPos.Y > (Main.maxTilesY - 210) * 16f)
            {
                NPC.SpawnWOF(lavaPos);
            }
            else
            {
                Main.NewText("向导已在岩浆中献祭！（在地狱岩浆中扔入即可直接召唤血肉墙）", Color.OrangeRed);
            }
        }

        private static void QuickResetForRetake(Player player)
        {
            _pendingWofTicks = 0;
            ThrowAnimTicks = 0;

            // Cleanly clear any active Wall of Flesh parts + Hungry + Leeches for instant 1-second retake!
            for (int i = 0; i < Main.maxNPCs; i++)
            {
                NPC n = Main.npc[i];
                if (!n.active) continue;
                if (n.type == NPCID.WallofFlesh || n.type == NPCID.WallofFleshEye
                    || n.type == NPCID.TheHungry || n.type == NPCID.TheHungryII
                    || n.type == NPCID.LeechHead || n.type == NPCID.LeechBody || n.type == NPCID.LeechTail)
                {
                    n.active = false;
                }
            }

            // Clear Horrified / The Tongue debuffs if present
            int horrifiedIdx = player.FindBuffIndex(BuffID.Horrified);
            if (horrifiedIdx != -1) player.DelBuff(horrifiedIdx);
            int tongueIdx = player.FindBuffIndex(BuffID.TheTongue);
            if (tongueIdx != -1) player.DelBuff(tongueIdx);

            // Ensure a fresh real Guide stands right next to the player ready for the next take!
            int gIdx = FindAnyGuide();
            if (gIdx == -1)
            {
                var src = new EntitySource_Misc("GuideSacrificeReset");
                gIdx = NPC.NewNPC(src, (int)(player.Center.X + player.direction * 44f), (int)(player.Center.Y - 8f), NPCID.Guide);
            }
            else
            {
                NPC g = Main.npc[gIdx];
                g.Center = player.Center + new Vector2(player.direction * 44f, -8f);
                g.velocity = Vector2.Zero;
                g.rotation = 0f;
                g.noGravity = false;
                g.noTileCollide = false;
                g.dontTakeDamage = false;
                g.life = g.lifeMax;
            }

            State = GuideSacrificeState.Idle;
            HeldGuideWhoAmI = -1;
            CancelGuideRevenge(player);
            WofBreakoutSystem.GuideSacrificedFlag = false;
            _grabCooldownTicks = 10;
            SoundEngine.PlaySound(SoundID.MenuTick with { Volume = 0.8f, Pitch = 0.2f });
            Main.NewText("【已重置】向导已就位，按 G 拎起向导胸前衣服扔岩浆；按 J 可单测向导复仇结局！", Color.LightGoldenrodYellow);
        }

        private static int FindAnyGuide()
        {
            for (int i = 0; i < Main.maxNPCs; i++)
            {
                if (Main.npc[i].active && Main.npc[i].type == NPCID.Guide)
                    return i;
            }
            return -1;
        }
    }
}
