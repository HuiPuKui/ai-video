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

            // During Guide Revenge, draw normal vanilla Guide (PostDraw adds raised collar-grab arm + panic bubble!)
            if (npc.whoAmI == GuideSacrificeSystem.RevengeGuideWhoAmI && GuideSacrificeSystem.RevengeState != GuideRevengeState.None)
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

        public override void PostDraw(NPC npc, SpriteBatch spriteBatch, Vector2 screenPos, Color drawColor)
        {
            if (npc.whoAmI != GuideSacrificeSystem.RevengeGuideWhoAmI)
                return;

            bool hoisting = GuideSacrificeSystem.IsRevengeHoisting;
            bool throwFollow = GuideSacrificeSystem.RevengeGuideThrowArmTicks > 0;
            if (!hoisting && !throwFollow)
                return;

            // Draw pixel-crisp raised Guide arm gripping the struggling player's collar (and whipping forward on throw!)
            Texture2D px = Terraria.GameContent.TextureAssets.MagicPixel.Value;
            Player p = Main.LocalPlayer;
            if (px != null)
            {
                Vector2 shoulder = npc.Center + new Vector2(npc.direction * 4f, -4f);
                Vector2 handTarget;
                if (hoisting && p != null && p.active)
                {
                    handTarget = p.Center + new Vector2(-npc.direction * 2f, -10f);
                }
                else
                {
                    float t = 1f - (GuideSacrificeSystem.RevengeGuideThrowArmTicks / 20f);
                    float eased = 1f - (1f - t) * (1f - t) * (1f - t);
                    Vector2 startHand = shoulder + new Vector2(npc.direction * 14f, -24f);
                    Vector2 endHand = shoulder + new Vector2(npc.direction * 20f, 10f);
                    handTarget = Vector2.Lerp(startHand, endHand, eased);
                }

                Vector2 delta = handTarget - shoulder;
                float len = delta.Length();
                if (len > 2f)
                {
                    float rot = delta.ToRotation();
                    Vector2 shScr = shoulder - screenPos;
                    Color outline = new Color(36, 22, 16);
                    Color sleeve = Color.Lerp(drawColor, new Color(215, 198, 168), 0.35f);
                    Color skin = Color.Lerp(drawColor, new Color(245, 194, 154), 0.35f);

                    // Dark pixel outline + Guide shirt sleeve + hand gripping collar
                    spriteBatch.Draw(px, shScr, new Rectangle(0, 0, 1, 1), outline, rot, new Vector2(0f, 0.5f), new Vector2(len + 2f, 8f), SpriteEffects.None, 0f);
                    spriteBatch.Draw(px, shScr, new Rectangle(0, 0, 1, 1), sleeve, rot, new Vector2(0f, 0.5f), new Vector2(len * 0.65f, 4f), SpriteEffects.None, 0f);
                    Vector2 wristScr = Vector2.Lerp(shoulder, handTarget, 0.62f) - screenPos;
                    spriteBatch.Draw(px, wristScr, new Rectangle(0, 0, 1, 1), skin, rot, new Vector2(0f, 0.5f), new Vector2(len * 0.42f, 4f), SpriteEffects.None, 0f);
                }
            }

            // Draw crisp pixel panic bubble (!? / !!!) above the hoisted struggling REAL player's head!
            if (hoisting && p != null && p.active)
            {
                Texture2D bubbleTex = GuideSacrificeSystem.TexGuidePanicBubble?.Value;
                if (bubbleTex != null)
                {
                    const int bw = 80;
                    const int bh = 64;
                    int bFrame = ((int)Main.GameUpdateCount / 8) % 4;
                    Rectangle bSrc = new Rectangle(0, bFrame * bh, bw, bh);
                    Vector2 bPos = p.Top - screenPos + new Vector2(npc.direction * 8f, -24f);
                    spriteBatch.Draw(bubbleTex, bPos, bSrc, Color.White, 0f, new Vector2(bw * 0.5f, bh * 0.5f), 0.52f, SpriteEffects.None, 0f);
                }
            }
        }
    }
}
