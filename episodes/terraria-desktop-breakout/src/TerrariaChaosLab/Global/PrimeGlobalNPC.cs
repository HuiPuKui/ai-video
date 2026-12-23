using Microsoft.Xna.Framework;
using Microsoft.Xna.Framework.Graphics;
using Terraria;
using Terraria.ID;
using Terraria.ModLoader;
using TerrariaChaosLab.Systems;

namespace TerrariaChaosLab.Global
{
    public class PrimeGlobalNPC : GlobalNPC
    {
        public static bool IsPrimeNpc(int type)
        {
            return type == NPCID.SkeletronPrime
                || type == NPCID.PrimeCannon
                || type == NPCID.PrimeSaw
                || type == NPCID.PrimeVice
                || type == NPCID.PrimeLaser;
        }

        // Exact vanilla Terraria 1.4.4 NPC.VanillaAI_Inner (aiStyle 32..36):
        //   0 = PrimeCannon (128, aiStyle 35, ai[0] = -1) -> TOP-RIGHT
        //   1 = PrimeSaw    (129, aiStyle 33, ai[0] = +1) -> BOTTOM-LEFT
        //   2 = PrimeVice   (130, aiStyle 34, ai[0] = -1) -> BOTTOM-RIGHT
        //   3 = PrimeLaser  (131, aiStyle 36, ai[0] = +1) -> TOP-LEFT
        public static int ArmKindFromType(int type) => type switch
        {
            NPCID.PrimeCannon => 0,
            NPCID.PrimeSaw => 1,
            NPCID.PrimeVice => 2,
            NPCID.PrimeLaser => 3,
            _ => -1
        };

        public override bool AppliesToEntity(NPC entity, bool lateInstantiation)
        {
            return IsPrimeNpc(entity.type);
        }

        private static bool _headWasTakeover;

        public override bool PreAI(NPC npc)
        {
            if (BreakoutBridgeSystem.LockMidnight || BreakoutBridgeSystem.PrimeBreakoutMode || BreakoutBridgeSystem.PrimeTakeover)
            {
                npc.timeLeft = 7200;
            }

            if (!BreakoutBridgeSystem.PrimeTakeover)
            {
                npc.dontTakeDamage = false;
                // On the exact tick Takeover releases into Daytime Enrage, give Prime's head an instant diagonal launch
                // velocity straight toward the player so it NEVER starts sluggishly from zero velocity!
                if (npc.type == NPCID.SkeletronPrime)
                {
                    if (_headWasTakeover && Main.IsItDay())
                    {
                        npc.ai[1] = 2f;
                        Player p = Main.LocalPlayer;
                        if (p != null && p.active && !p.dead)
                        {
                            Vector2 dir = p.Center - npc.Center;
                            if (dir.LengthSquared() > 1f)
                            {
                                dir.Normalize();
                                npc.velocity = dir * 19f;
                            }
                        }
                    }
                    _headWasTakeover = false;
                }
                // 100% unmodified vanilla Terraria 1.4.4 Skeletron Prime AI (aiStyle 32..36)!
                // Includes normal hover/spin/bomb/laser/saw/vice AND native daytime enrage (ai[1] == 2)!
                return true;
            }

            if (npc.type == NPCID.SkeletronPrime)
                _headWasTakeover = true;

            // Overlay Choreography Takeover (only active during scripted desktop gags like SawCut, CMD/BSOD, HERO Clicks)
            npc.dontTakeDamage = true;

            if (npc.type == NPCID.SkeletronPrime)
            {
                // Always let vanilla tick-1 spawn all 4 arms with exact vanilla ai[0]/ai[1]/ai[3]
                if (npc.ai[0] == 0f)
                {
                    npc.dontTakeDamage = false;
                    return true;
                }

                Vector2 target = BreakoutBridgeSystem.TargetPrimeHeadWorld;
                Vector2 diff = target - npc.Center;
                npc.Center += diff * 0.30f;
                npc.velocity = Vector2.Zero;

                if (BreakoutBridgeSystem.PrimeHeadSpin)
                {
                    // Preserve daytime enrage state (ai[1] == 2) when daytime is active so release launches instantaneously!
                    npc.ai[1] = Main.IsItDay() ? 2f : 1f;
                    npc.rotation += (float)(npc.direction == 0 ? 1 : npc.direction) * 0.30f; // Exact vanilla spin rate!
                }
                else
                {
                    npc.ai[1] = Main.IsItDay() ? 2f : 0f;
                    npc.rotation = MathHelper.Lerp(npc.rotation, MathHelper.Clamp(diff.X * 0.004f, -0.35f, 0.35f), 0.24f);
                }

                return false;
            }

            int kind = ArmKindFromType(npc.type);
            if (kind >= 0 && kind < 4)
            {
                Vector2 target = BreakoutBridgeSystem.TargetPrimeArmWorld[kind];
                Vector2 diff = target - npc.Center;
                npc.Center += diff * 0.38f;
                npc.velocity = Vector2.Zero;

                float desiredRot = BreakoutBridgeSystem.TargetPrimeArmRot[kind];
                npc.rotation = MathHelper.Lerp(npc.rotation, desiredRot, 0.34f);

                // Exact vanilla spriteDirection = -(int)ai[0] (NPC_VanillaAI_Inner L13637/13931/14216/14454)
                int vanDir = -(int)npc.ai[0];
                if (vanDir == 0) vanDir = (kind == 0 || kind == 2) ? 1 : -1;
                npc.direction = vanDir;
                npc.spriteDirection = vanDir;

                return false;
            }

            return true;
        }

        public override void PostAI(NPC npc)
        {
            if (!BreakoutBridgeSystem.PrimeBreakoutMode || BreakoutBridgeSystem.PrimeTakeover)
                return;

            // Do NOT touch velocity or hover height while player is alive — 100% pure 1:1 vanilla movement!
            // Only prevent despawn/sink-offscreen right after killing the player so the camera holds cleanly before Beat 5.
            if (npc.type == NPCID.SkeletronPrime && npc.ai[1] == 3f)
            {
                bool targetDead = npc.target >= 0 && npc.target < Main.maxPlayers && Main.player[npc.target].dead;
                if (targetDead && Main.IsItDay())
                {
                    npc.ai[1] = 2f;
                    npc.velocity *= 0.84f;
                }
                else
                {
                    npc.ai[1] = 0f;
                }
            }
        }

        public override bool PreDraw(NPC npc, SpriteBatch spriteBatch, Vector2 screenPos, Color drawColor)
        {
            // Hook_DrawNPCDirect in BreakoutBridgeSystem handles full suppression incl. BoneArm2
            return !BreakoutBridgeSystem.OverlayOwnsDraw;
        }
    }
}
