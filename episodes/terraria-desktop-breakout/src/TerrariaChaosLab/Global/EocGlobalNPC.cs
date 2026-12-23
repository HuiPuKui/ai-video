using System;
using Microsoft.Xna.Framework;
using Microsoft.Xna.Framework.Graphics;
using Terraria;
using Terraria.GameContent;
using Terraria.ID;
using Terraria.ModLoader;
using TerrariaChaosLab.Systems;

namespace TerrariaChaosLab.Global
{
    public class EocGlobalNPC : GlobalNPC
    {
        public override bool AppliesToEntity(NPC entity, bool lateInstantiation)
        {
            return entity.type == NPCID.EyeofCthulhu;
        }

        public override bool PreAI(NPC npc)
        {
            return EocBreakoutSystem.UpdateEocAI(npc);
        }

        public override bool CanHitPlayer(NPC npc, Player target, ref int cooldownSlot)
        {
            if (EocBreakoutSystem.ShouldSuppressContactDamage())
                return false;

            return base.CanHitPlayer(npc, target, ref cooldownSlot);
        }

        public override void FindFrame(NPC npc, int frameHeight)
        {
            if (frameHeight <= 0)
                return;

            // Keep Phase 2 open toothed mouth frames (3..5) lively even while PreAI takes over!
            if (EocBreakoutSystem.State == EocActionState.Vanilla && !EocBreakoutSystem.OverlayEocTakeover)
                return;

            if (!EocBreakoutSystem.IsEocPhase2(npc))
                return;

            if (EocBreakoutSystem.State == EocActionState.EatManaGag)
            {
                // Freeze on widest mouth frame while gagging
                npc.frame.Y = 4 * frameHeight;
                return;
            }

            if (EocBreakoutSystem.State == EocActionState.Retching)
            {
                // Rapid dry-heave jaw clench -> wide open on heart spit!
                int f = EocBreakoutSystem.BubbleFrame == 3 ? 4 : (((int)(Main.GameUpdateCount / 4)) % 3 + 3);
                npc.frame.Y = f * frameHeight;
                return;
            }

            if (EocBreakoutSystem.State == EocActionState.Confused)
            {
                // Slow bewildered blink between frame 3 and 4
                npc.frameCounter += 0.35;
                int f = ((int)npc.frameCounter / 18) % 2;
                npc.frame.Y = (3 + f) * frameHeight;
                return;
            }

            double speed = EocBreakoutSystem.State == EocActionState.EatHeartChomp || EocBreakoutSystem.IsDashing ? 1.6 : 1.0;
            npc.frameCounter += speed;
            if (npc.frameCounter >= 6.0)
            {
                npc.frameCounter = 0.0;
                int curIdx = npc.frame.Y / frameHeight;
                int nextIdx = (curIdx < 3 || curIdx >= 5) ? 3 : curIdx + 1;
                npc.frame.Y = nextIdx * frameHeight;
            }
        }

        public override bool PreDraw(NPC npc, SpriteBatch spriteBatch, Vector2 screenPos, Color drawColor)
        {
            // Hide world-space draw when DesktopOverlay owns drawing OR standalone UI layer draws EoC over hearts/mana
            if (BreakoutBridgeSystem.OverlayOwnsDraw || EocBreakoutSystem.ModUiOwnsEocDraw)
                return false;

            // Custom squash-and-stretch + sickly green nausea tint during Retching / Shaking!
            if (EocBreakoutSystem.HasCustomBodyTransform())
            {
                Texture2D tex = TextureAssets.Npc[NPCID.EyeofCthulhu].Value;
                if (tex == null)
                    return true;

                int frameCount = Math.Max(1, Main.npcFrameCount[NPCID.EyeofCthulhu]);
                int frameH = tex.Height / frameCount;
                int frameIdx = Math.Clamp(npc.frame.Y / Math.Max(1, frameH), 0, frameCount - 1);
                Rectangle src = new Rectangle(0, frameIdx * frameH, tex.Width, frameH);
                Vector2 origin = new Vector2(tex.Width * 0.5f, frameH * 0.5f);

                float greenMix = Math.Clamp(MathF.Max(EocBreakoutSystem.RetchProgress, EocBreakoutSystem.GagProgress) * 0.72f, 0f, 0.75f);
                Color tint = Color.Lerp(drawColor, new Color(152, 248, 156), greenMix);
                Vector2 scale = new Vector2(npc.scale * EocBreakoutSystem.BodyScaleX, npc.scale * EocBreakoutSystem.BodyScaleY);

                spriteBatch.Draw(tex, npc.Center - screenPos, src, tint, npc.rotation, origin, scale, SpriteEffects.None, 0f);
                return false;
            }

            return true;
        }
    }
}
