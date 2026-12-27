using Microsoft.Xna.Framework;
using Microsoft.Xna.Framework.Graphics;
using Terraria;
using Terraria.DataStructures;
using Terraria.ModLoader;

namespace TerrariaChaosLab.Systems
{
    /// <summary>
    /// Draws the struggling real Guide NPC right BETWEEN the Player's Torso and Front Arm (`ArmOverItem`),
    /// so the Player's REAL equipped front fist/gauntlet visually grips directly over the Guide's pinched chest shirt!
    /// Also renders the panicked comic speech bubble (`!? / !!!`) above the Guide's head.
    /// </summary>
    public class GuideCollarGrabLayer : PlayerDrawLayer
    {
        // Exact pinched chest-shirt anchor inside each 48x56 frame of GuideCollarStruggle.png (left-facing native)
        private const float ChestAnchorX = 12f;
        private const float ChestAnchorY = 33f;
        private const int FrameW = 48;
        private const int FrameH = 56;

        public override Position GetDefaultPosition() => new BeforeParent(PlayerDrawLayers.ArmOverItem);

        public override bool GetDefaultVisibility(PlayerDrawSet drawInfo)
        {
            if (drawInfo.shadow != 0f || drawInfo.drawPlayer == null)
                return false;
            return drawInfo.drawPlayer.whoAmI == Main.myPlayer && GuideSacrificeSystem.IsHoldingGuide;
        }

        protected override void Draw(ref PlayerDrawSet drawInfo)
        {
            Player player = drawInfo.drawPlayer;
            Texture2D struggleTex = GuideSacrificeSystem.TexGuideStruggle?.Value;
            if (struggleTex == null) return;

            Vector2 handWorldPos = GuideSacrificeSystem.GetPlayerFrontHandWorldPos(player, GuideSacrificeSystem.ArmRotation);
            Vector2 gripPos = handWorldPos + new Vector2(player.direction * 2f, -1f);
            Vector2 drawPos = gripPos - Main.screenPosition;

            // Player facing right (+1) -> Guide faces left (SpriteEffects.None), chest anchor at x=12
            // Player facing left (-1) -> Guide faces right (SpriteEffects.FlipHorizontally), mirrored anchor at x=48-12=36
            bool flip = player.direction == -1;
            SpriteEffects fx = flip ? SpriteEffects.FlipHorizontally : SpriteEffects.None;
            Vector2 origin = new Vector2(flip ? (FrameW - ChestAnchorX) : ChestAnchorX, ChestAnchorY);

            int frame = GuideSacrificeSystem.StruggleFrame % 6;
            Rectangle src = new Rectangle(0, frame * FrameH, FrameW, FrameH);

            Color lightCol = Lighting.GetColor(handWorldPos.ToTileCoordinates());
            Color finalCol = Color.Lerp(lightCol, Color.White, 0.25f);

            // 1. Struggling Guide dangling from his pinched front chest shirt directly beneath Player's fist!
            drawInfo.DrawDataCache.Add(new DrawData(
                struggleTex,
                new Vector2((int)drawPos.X, (int)drawPos.Y),
                src,
                finalCol,
                GuideSacrificeSystem.PendulumAngle,
                origin,
                1.0f,
                fx,
                0
            ));

            // 2. Crisp pixel-art panic speech bubble (`!? / !!!`) hovering above the struggling Guide's head!
            Texture2D bubbleTex = GuideSacrificeSystem.TexGuidePanicBubble?.Value;
            if (bubbleTex != null)
            {
                const int bw = 80;
                const int bh = 64;
                int bFrame = GuideSacrificeSystem.PanicBubbleFrame % 4;
                Rectangle bSrc = new Rectangle(0, bFrame * bh, bw, bh);
                // Offset bubble above Guide's head (slightly forward in front of player so it never hides player's face!)
                Vector2 bubblePos = drawPos + new Vector2(player.direction * 16f, -46f);
                drawInfo.DrawDataCache.Add(new DrawData(
                    bubbleTex,
                    new Vector2((int)bubblePos.X, (int)bubblePos.Y),
                    bSrc,
                    Color.White,
                    0f,
                    new Vector2(bw * 0.5f, bh * 0.5f),
                    0.52f,
                    SpriteEffects.None,
                    0
                ));
            }
        }
    }
}
