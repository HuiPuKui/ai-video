using Microsoft.Xna.Framework;
using Microsoft.Xna.Framework.Graphics;
using Terraria;
using Terraria.ID;
using Terraria.ModLoader;
using TerrariaChaosLab.Systems;

namespace TerrariaChaosLab.Global
{
    public class BreakoutGlobalNPC : GlobalNPC
    {
        public override bool AppliesToEntity(NPC entity, bool lateInstantiation)
        {
            return entity.type == NPCID.SkeletronHead || entity.type == NPCID.SkeletronHand;
        }

        public override bool PreAI(NPC npc)
        {
            if (BreakoutBridgeSystem.LockMidnight || BreakoutBridgeSystem.BreakoutMode || BreakoutBridgeSystem.BossTakeover)
            {
                npc.timeLeft = 7200;
            }

            if (!BreakoutBridgeSystem.BossTakeover)
            {
                npc.dontTakeDamage = false;
                return true; // 100% authentic vanilla Skeletron aiStyle 11 & 12
            }

            // Overlay Choreography Takeover (F4 file grab / F7 trash / Auto X-rip / F3 hydraulic crush)
            npc.dontTakeDamage = true;

            if (npc.type == NPCID.SkeletronHead)
            {
                Vector2 target = BreakoutBridgeSystem.TargetHeadWorld;
                Vector2 diff = target - npc.Center;
                npc.Center += diff * 0.28f;
                npc.velocity = Vector2.Zero;

                if (BreakoutBridgeSystem.HeadSpin)
                    npc.rotation += 0.34f;
                else
                    npc.rotation = MathHelper.Lerp(npc.rotation, MathHelper.Clamp(diff.X * 0.004f, -0.35f, 0.35f), 0.22f);

                return false;
            }

            if (npc.type == NPCID.SkeletronHand)
            {
                bool isLeftOnScreen = npc.ai[0] > 0f;
                Vector2 target = isLeftOnScreen
                    ? BreakoutBridgeSystem.TargetLeftHandWorld
                    : BreakoutBridgeSystem.TargetRightHandWorld;

                Vector2 diff = target - npc.Center;
                npc.Center += diff * 0.36f; // Crisp snappy grab feel!
                npc.velocity = Vector2.Zero;

                npc.spriteDirection = -(int)npc.ai[0];
                float desiredRot = isLeftOnScreen
                    ? BreakoutBridgeSystem.TargetLeftHandRot
                    : BreakoutBridgeSystem.TargetRightHandRot;
                npc.rotation = MathHelper.Lerp(npc.rotation, desiredRot, 0.28f);
                return false;
            }

            return true;
        }

        public override void PostAI(NPC npc)
        {
            if (!BreakoutBridgeSystem.BreakoutMode || BreakoutBridgeSystem.BossTakeover)
                return;

            if (npc.type == NPCID.SkeletronHead)
            {
                if (npc.ai[1] == 3f)
                    npc.ai[1] = 0f;

                if (npc.ai[1] == 0f)
                {
                    float desiredY = BreakoutBridgeSystem.BreakoutHoverWorldY;
                    float dy = desiredY - npc.Center.Y;
                    if (dy < -15f)
                    {
                        if (npc.velocity.Y > 0f) npc.velocity.Y *= 0.92f;
                        npc.velocity.Y = MathHelper.Max(npc.velocity.Y - 0.24f, -7.5f);
                    }
                    else if (dy > 15f)
                    {
                        if (npc.velocity.Y < 0f) npc.velocity.Y *= 0.92f;
                        npc.velocity.Y = MathHelper.Min(npc.velocity.Y + 0.16f, 4.5f);
                    }
                }
            }
        }

        public override bool PreDraw(NPC npc, SpriteBatch spriteBatch, Vector2 screenPos, Color drawColor)
        {
            // Hook_DrawNPCDirect in BreakoutBridgeSystem handles full suppression incl. BoneArm
            return !BreakoutBridgeSystem.OverlayOwnsDraw;
        }
    }
}
