using Microsoft.Xna.Framework;
using Microsoft.Xna.Framework.Graphics;
using Terraria;
using Terraria.ID;
using Terraria.ModLoader;
using TerrariaChaosLab.Systems;

namespace TerrariaChaosLab.Global
{
    public class WofGlobalNPC : GlobalNPC
    {
        public override bool AppliesToEntity(NPC entity, bool lateInstantiation)
        {
            return WofBreakoutSystem.IsWofPart(entity.type);
        }

        public override bool PreAI(NPC npc)
        {
            if (!WofBreakoutSystem.WofBreakoutMode)
                return true;

            // Keep vanilla WoF alive off-side as the authoritative HP/boss entity while DesktopOverlay performs the full-screen choreography!
            npc.timeLeft = 7200;

            Player p = Main.LocalPlayer;
            if (p != null && p.active && !p.dead)
            {
                // Hold the hidden vanilla WoF safely off to the left of the player so it never deals accidental contact damage
                // or kills the player prematurely with vanilla lasers/tongues during the scripted beats.
                if (npc.type == NPCID.WallofFlesh)
                {
                    npc.Center = new Vector2(p.Center.X - 680f, p.Center.Y);
                    npc.velocity = Vector2.Zero;
                    npc.direction = 1;
                    npc.spriteDirection = 1;
                    Main.wofNPCIndex = npc.whoAmI;
                    return false;
                }

                if (npc.type == NPCID.WallofFleshEye)
                {
                    npc.Center = new Vector2(p.Center.X - 680f, p.Center.Y + (npc.ai[0] > 0f ? -140f : 140f));
                    npc.velocity = Vector2.Zero;
                    return false;
                }

                if (npc.type == NPCID.TheHungry || npc.type == NPCID.TheHungryII
                    || npc.type == NPCID.LeechHead || npc.type == NPCID.LeechBody || npc.type == NPCID.LeechTail)
                {
                    npc.active = false;
                    return false;
                }
            }

            return true;
        }

        public override bool PreDraw(NPC npc, SpriteBatch spriteBatch, Vector2 screenPos, Color drawColor)
        {
            // Prevent double Wall of Flesh inside the game window while DesktopOverlay draws the full-screen 1080p WoF
            if (WofBreakoutSystem.WofOverlayOwnsDraw)
                return false;

            return true;
        }
    }
}
