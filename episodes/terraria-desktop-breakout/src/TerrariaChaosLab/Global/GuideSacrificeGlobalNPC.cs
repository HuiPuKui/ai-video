using Microsoft.Xna.Framework;
using Microsoft.Xna.Framework.Graphics;
using Terraria;
using Terraria.ID;
using Terraria.ModLoader;
using TerrariaChaosLab.Systems;

namespace TerrariaChaosLab.Global
{
    public class GuideSacrificeGlobalNPC : GlobalNPC
    {
        public override bool AppliesToEntity(NPC entity, bool lateInstantiation)
        {
            return entity.type == NPCID.Guide;
        }

        public override bool PreAI(NPC npc)
        {
            return GuideSacrificeSystem.UpdateGuideAI(npc);
        }

        public override bool PreDraw(NPC npc, SpriteBatch spriteBatch, Vector2 screenPos, Color drawColor)
        {
            if (!GuideSacrificeSystem.IsTrackedGuide(npc))
                return true;

            // While held aloft, GuideCollarGrabLayer draws the Guide cleanly BETWEEN Player Torso and Player Front Arm!
            if (GuideSacrificeSystem.State == GuideSacrificeState.Holding)
                return false;

            // While tumbling through mid-air after being thrown, render the screaming kicking struggle sheet spinning!
            if (GuideSacrificeSystem.State == GuideSacrificeState.Thrown)
            {
                Texture2D tex = GuideSacrificeSystem.TexGuideStruggle?.Value;
                if (tex == null)
                    return true;

                const int fw = 48;
                const int fh = 56;
                int frame = GuideSacrificeSystem.StruggleFrame % 6;
                Rectangle src = new Rectangle(0, frame * fh, fw, fh);
                Vector2 origin = new Vector2(fw * 0.5f, fh * 0.5f);
                SpriteEffects fx = npc.spriteDirection == 1 ? SpriteEffects.FlipHorizontally : SpriteEffects.None;

                // Keep bright enough to read cleanly against dim Underworld background
                Color brightColor = Color.Lerp(drawColor, Color.White, 0.28f);
                spriteBatch.Draw(tex, npc.Center - screenPos, src, brightColor, npc.rotation, origin, npc.scale, fx, 0f);
                return false;
            }

            return true;
        }
    }
}
