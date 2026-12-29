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

            // During Guide Revenge hoist/throw, draw vanilla Guide using his REAL built-in raised-arm frame
            // (frame num36-4 / num36-5 in NPC_22.png) combined with walking legs — 100% authentic 2 arms, NEVER 3 arms!
            if (npc.whoAmI == GuideSacrificeSystem.RevengeGuideWhoAmI && GuideSacrificeSystem.RevengeState != GuideRevengeState.None)
            {
                bool hoisting = GuideSacrificeSystem.IsRevengeHoisting;
                bool throwFollow = GuideSacrificeSystem.RevengeGuideThrowArmTicks > 0;
                if (!hoisting && !throwFollow)
                    return true;

                Texture2D guideTex = Terraria.GameContent.TextureAssets.Npc[NPCID.Guide]?.Value;
                if (guideTex == null)
                    return true;

                int totalFrames = System.Math.Max(1, Main.npcFrameCount[NPCID.Guide]);
                int attackFrames = NPCID.Sets.AttackFrameCount[NPCID.Guide];
                int num36 = System.Math.Max(6, totalFrames - attackFrames);
                int fw = guideTex.Width;
                int fh = guideTex.Height / totalFrames;

                // Vanilla Town NPC frames: num36-4 = arm raised high (hoisting!), num36-5 = arm swung forward (throw!)
                int topFrameIdx = System.Math.Clamp(hoisting ? (num36 - 4) : (num36 - 5), 0, totalFrames - 1);
                int legFrameIdx = (hoisting && System.Math.Abs(npc.velocity.X) > 0.35f)
                    ? System.Math.Clamp(npc.frame.Y / System.Math.Max(1, fh), 0, totalFrames - 1)
                    : topFrameIdx;

                SpriteEffects fx = npc.spriteDirection == 1 ? SpriteEffects.FlipHorizontally : SpriteEffects.None;
                Vector2 footPos = new Vector2(npc.Center.X, npc.Bottom.Y + 4f + npc.gfxOffY) - screenPos;

                if (legFrameIdx == topFrameIdx)
                {
                    Rectangle fullSrc = new Rectangle(0, topFrameIdx * fh, fw, fh);
                    spriteBatch.Draw(guideTex, footPos, fullSrc, drawColor, npc.rotation, new Vector2(fw * 0.5f, fh), npc.scale, fx, 0f);
                }
                else
                {
                    int splitY = (int)(fh * 0.64f); // Clean waist seam (~36px on 56px vanilla NPC frame)
                    int legH = fh - splitY;
                    Rectangle topSrc = new Rectangle(0, topFrameIdx * fh, fw, splitY);
                    Rectangle botSrc = new Rectangle(0, legFrameIdx * fh + splitY, fw, legH);
                    spriteBatch.Draw(guideTex, footPos - new Vector2(0f, legH * npc.scale), topSrc, drawColor, npc.rotation, new Vector2(fw * 0.5f, splitY), npc.scale, fx, 0f);
                    spriteBatch.Draw(guideTex, footPos, botSrc, drawColor, npc.rotation, new Vector2(fw * 0.5f, legH), npc.scale, fx, 0f);
                }
                return false;
            }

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
            if (npc.whoAmI != GuideSacrificeSystem.RevengeGuideWhoAmI || !GuideSacrificeSystem.IsRevengeHoisting)
                return;

            // Draw ONLY the crisp pixel panic bubble (!? / !!!) above the hoisted struggling REAL player's head!
            Player p = Main.LocalPlayer;
            if (p != null && p.active)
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
