using System;
using Microsoft.Xna.Framework;
using Microsoft.Xna.Framework.Graphics;
using Terraria;
using Terraria.GameContent;
using Terraria.ID;
using Terraria.ModLoader;
using TerrariaChaosLab.Systems;

namespace TerrariaChaosLab.Projectiles
{
    /// <summary>
    /// An eaten Heart UI icon that got shaken or slammed back out of Eye of Cthulhu's mouth!
    /// Bursts out in a short comedic arc, then smoothly flies back to Terraria's top-right Heart bar
    /// and snaps back into the player's max HP on arrival.
    /// </summary>
    public class RegurgitatedHeartProjectile : ModProjectile
    {
        private bool _completedRestore;

        // Safe guaranteed built-in vanilla sprite path; PreDraw renders the exact UI Heart texture.
        public override string Texture => "Terraria/Images/Item_" + ItemID.Heart;

        public override void SetDefaults()
        {
            Projectile.width = 24;
            Projectile.height = 24;
            Projectile.hostile = false;
            Projectile.friendly = false;
            Projectile.penetrate = -1;
            Projectile.tileCollide = false;
            Projectile.ignoreWater = true;
            Projectile.timeLeft = 180;
            Projectile.scale = 1.2f;
        }

        public override void AI()
        {
            // ai[0] = isGolden (0 or 1), ai[1] = age ticks
            Projectile.ai[1] += 1f;
            float age = Projectile.ai[1];

            Vector2 targetVp = ResourceUiOverlay.GetNextHeartRestoreViewportPos();
            Vector2 targetWorld = BreakoutBridgeSystem.ViewportToWorld(targetVp);

            if (age < 34f)
            {
                // Initial comedic downward retch arc out of EoC's mouth BEFORE curving back up to the Heart bar!
                Projectile.velocity.Y += 0.28f;
                Projectile.velocity *= 0.965f;
                Projectile.rotation += 0.22f;
            }
            else
            {
                // Smooth curving return straight back into the top-right Heart UI bar
                Vector2 toBar = targetWorld - Projectile.Center;
                float dist = toBar.Length();

                if (dist < 28f || Projectile.timeLeft <= 8)
                {
                    FinishRestore(targetWorld);
                    Projectile.Kill();
                    return;
                }

                Vector2 desiredDir = toBar / dist;
                float desiredSpeed = MathHelper.Clamp(dist * 0.14f, 13f, 34f);
                Projectile.velocity = Vector2.Lerp(Projectile.velocity, desiredDir * desiredSpeed, 0.20f);
                Projectile.rotation = MathHelper.Lerp(Projectile.rotation, 0f, 0.18f);
            }

            // Red/pink healing sparkle trail
            if (Main.rand.NextBool(2))
            {
                int dt = Main.rand.NextBool(3) ? DustID.Blood : DustID.RedTorch;
                int d = Dust.NewDust(
                    Projectile.position,
                    Projectile.width,
                    Projectile.height,
                    dt,
                    -Projectile.velocity.X * 0.15f,
                    -Projectile.velocity.Y * 0.15f,
                    80,
                    default,
                    1.15f
                );
                Main.dust[d].noGravity = true;
            }
        }

        public override void OnKill(int timeLeft)
        {
            // Safety net: ensure PendingRestoringHearts never leaks if killed early
            if (!_completedRestore)
            {
                _completedRestore = true;
                EocBreakoutSystem.CompleteHeartRestore(Projectile.Center, playEffects: false);
            }
        }

        private void FinishRestore(Vector2 targetWorld)
        {
            if (_completedRestore) return;
            _completedRestore = true;
            EocBreakoutSystem.CompleteHeartRestore(targetWorld, playEffects: true);
        }

        public override bool PreDraw(ref Color lightColor)
        {
            // When DesktopOverlay owns drawing, let Overlay draw it seamlessly across the window border
            if (BreakoutBridgeSystem.OverlayOwnsDraw)
                return false;

            bool isGolden = Projectile.ai[0] > 0.5f;
            Texture2D tex = isGolden ? TextureAssets.Heart2.Value : TextureAssets.Heart.Value;
            if (tex == null)
                return false;

            Vector2 drawPos = Projectile.Center - Main.screenPosition;
            Vector2 origin = new Vector2(tex.Width * 0.5f, tex.Height * 0.5f);

            Color glow = isGolden ? Color.Gold * 0.45f : Color.HotPink * 0.45f;
            Main.EntitySpriteDraw(tex, drawPos, null, glow, Projectile.rotation, origin, Projectile.scale * 1.25f, SpriteEffects.None, 0);
            Main.EntitySpriteDraw(tex, drawPos, null, Color.White, Projectile.rotation, origin, Projectile.scale, SpriteEffects.None, 0);

            return false;
        }
    }
}
