using Microsoft.Xna.Framework;
using Microsoft.Xna.Framework.Graphics;
using Terraria;
using Terraria.Audio;
using Terraria.GameContent;
using Terraria.ID;
using Terraria.ModLoader;
using TerrariaChaosLab.Systems;

namespace TerrariaChaosLab.Projectiles
{
    /// <summary>
    /// A Mana Star that Eye of Cthulhu bit off the top-right UI, hated the taste of,
    /// and spat straight toward the player's position at launch time.
    /// STRICTLY NO HOMING: maintains straight-line velocity so the player can visibly dodge it.
    /// </summary>
    public class SpatManaStarProjectile : ModProjectile
    {
        // Reuse guaranteed built-in vanilla sprite path; PreDraw renders the exact TextureAssets.Mana UI star.
        public override string Texture => "Terraria/Images/Item_" + ItemID.Star;

        public override void SetDefaults()
        {
            Projectile.width = 28;
            Projectile.height = 28;
            Projectile.hostile = false; // Handled manually for crisp comedic non-lethal hit
            Projectile.friendly = false;
            Projectile.penetrate = -1;
            Projectile.tileCollide = false;
            Projectile.ignoreWater = true;
            Projectile.timeLeft = 240;
            Projectile.scale = 1.25f;
        }

        public override void AI()
        {
            // Pure straight-line motion — ZERO homing!
            Projectile.rotation += 0.32f;

            // Blue mana + saliva-sparkle trail
            if (Main.rand.NextBool(2))
            {
                int dustType = Main.rand.NextBool(3) ? DustID.MagicMirror : DustID.ManaRegeneration;
                int d = Dust.NewDust(
                    Projectile.position,
                    Projectile.width,
                    Projectile.height,
                    dustType,
                    -Projectile.velocity.X * 0.18f + Main.rand.NextFloat(-1.2f, 1.2f),
                    -Projectile.velocity.Y * 0.18f + Main.rand.NextFloat(-1.2f, 1.2f),
                    100,
                    default,
                    1.25f
                );
                Main.dust[d].noGravity = true;
            }

            Player player = Main.LocalPlayer;
            if (player == null || !player.active || player.dead)
                return;

            // Manual comedic hit check (only if player actually gets hit by the straight shot)
            if (Projectile.Hitbox.Intersects(player.Hitbox) || Vector2.Distance(Projectile.Center, player.Center) < 30f)
            {
                int dmg = Projectile.ai[0] > 0f ? (int)Projectile.ai[0] : 38;
                int hitDir = Projectile.velocity.X >= 0f ? 1 : -1;

                BreakoutBridgeSystem.DealRealDramaDamage(
                    player,
                    dmg,
                    hitDir,
                    $"{player.name} 被克苏鲁之眼吐出来的魔力星糊了一脸！",
                    allowKill: false
                );

                SoundEngine.PlaySound(SoundID.Item29 with { Volume = 0.9f, Pitch = -0.2f }, Projectile.Center);
                SoundEngine.PlaySound(SoundID.Shatter with { Volume = 0.75f, Pitch = 0.25f }, Projectile.Center);

                for (int i = 0; i < 24; i++)
                {
                    int dt = i % 2 == 0 ? DustID.ManaRegeneration : DustID.MagicMirror;
                    int d = Dust.NewDust(
                        Projectile.Center,
                        12,
                        12,
                        dt,
                        Main.rand.NextFloat(-5.5f, 5.5f),
                        Main.rand.NextFloat(-5.5f, 5.5f),
                        80,
                        default,
                        1.45f
                    );
                    Main.dust[d].noGravity = true;
                }

                BreakoutBridgeSystem.PushBorderEvent("eoc_mana_hit", Projectile.Center, 1.2f);
                Projectile.Kill();
            }
        }

        public override bool PreDraw(ref Color lightColor)
        {
            // When DesktopOverlay owns drawing, let Overlay draw it seamlessly across the window border
            if (BreakoutBridgeSystem.OverlayOwnsDraw)
                return false;

            Texture2D tex = TextureAssets.Mana.Value;
            if (tex == null)
                return false;

            Vector2 drawPos = Projectile.Center - Main.screenPosition;
            Vector2 origin = new Vector2(tex.Width * 0.5f, tex.Height * 0.5f);

            // Slight glow + crisp spinning vanilla Mana Star
            Main.EntitySpriteDraw(
                tex,
                drawPos,
                null,
                Color.DeepSkyBlue * 0.45f,
                Projectile.rotation,
                origin,
                Projectile.scale * 1.25f,
                SpriteEffects.None,
                0
            );
            Main.EntitySpriteDraw(
                tex,
                drawPos,
                null,
                Color.White,
                Projectile.rotation,
                origin,
                Projectile.scale,
                SpriteEffects.None,
                0
            );

            return false;
        }
    }
}
