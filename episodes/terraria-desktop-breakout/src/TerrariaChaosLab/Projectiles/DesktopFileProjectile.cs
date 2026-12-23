using Microsoft.Xna.Framework;
using Microsoft.Xna.Framework.Graphics;
using Terraria;
using Terraria.Audio;
using Terraria.ID;
using Terraria.ModLoader;
using TerrariaChaosLab.Systems;

namespace TerrariaChaosLab.Projectiles
{
    public class DesktopFileProjectile : ModProjectile
    {
        // Reuse built-in texture path so zero extra PNG file is needed in ModSources;
        // Overlay draws the real Windows shell transparent icon + Chinese filename seamlessly!
        public override string Texture => "Terraria/Images/Projectile_" + ProjectileID.Skull;

        public override void SetDefaults()
        {
            Projectile.width = 48;
            Projectile.height = 48;
            Projectile.hostile = false; // Handled manually for guaranteed exact -88 / -140 comedic hit
            Projectile.friendly = false;
            Projectile.penetrate = -1;
            Projectile.tileCollide = false;
            Projectile.ignoreWater = true;
            Projectile.timeLeft = 240;
        }

        public override void AI()
        {
            Projectile.rotation += 0.38f;
            Projectile.ai[1] = Projectile.ai[1] > 0f ? Projectile.ai[1] : 88f;

            // Gentle paper/dust trail inside game window
            if (Main.rand.NextBool(2))
            {
                int d = Dust.NewDust(Projectile.position, Projectile.width, Projectile.height, DustID.Cloud, -Projectile.velocity.X * 0.2f, -Projectile.velocity.Y * 0.2f, 100, default, 1.15f);
                Main.dust[d].noGravity = true;
            }

            Player player = Main.LocalPlayer;
            if (player == null || !player.active || player.dead)
                return;

            // Subtle homing in first 35 ticks so the thrown desktop file ALWAYS lands cleanly on camera!
            if (Projectile.timeLeft > 205)
            {
                Vector2 toPlayer = player.Center - Projectile.Center;
                float dist = toPlayer.Length();
                if (dist > 1f)
                {
                    toPlayer /= dist;
                    Projectile.velocity = Vector2.Lerp(Projectile.velocity, toPlayer * 14.5f, 0.16f);
                }
            }

            // Direct hit check
            if (Projectile.Hitbox.Intersects(player.Hitbox) || Vector2.Distance(Projectile.Center, player.Center) < 42f)
            {
                int fileIdx = (int)Projectile.ai[0];
                int dmg = (int)Projectile.ai[1];
                int hitDir = Projectile.velocity.X >= 0f ? 1 : -1;

                string fileName = fileIdx == 0 ? "高数作业.txt" : (fileIdx == 1 ? "神秘压缩包.zip" : "毕业论文");
                BreakoutBridgeSystem.DealRealDramaDamage(player, dmg, hitDir, $"{player.name} 被 {fileName} 砸中了！", allowKill: false);

                SoundEngine.PlaySound(SoundID.Item14 with { Volume = 0.95f }, Projectile.Center);
                SoundEngine.PlaySound(SoundID.Shatter with { Volume = 0.85f, Pitch = 0.15f }, Projectile.Center);

                for (int i = 0; i < 28; i++)
                {
                    int dt = i % 3 == 0 ? DustID.Bone : (i % 3 == 1 ? DustID.Cloud : DustID.Blood);
                    int d = Dust.NewDust(Projectile.Center, 14, 14, dt, Main.rand.NextFloat(-6f, 6f), Main.rand.NextFloat(-7f, 2f), 0, default, 1.55f);
                    Main.dust[d].noGravity = false;
                }

                BreakoutBridgeSystem.PushBorderEvent("file_hit", Projectile.Center, 1.5f, fileIdx);
                Projectile.Kill();
            }
        }

        public override bool PreDraw(ref Color lightColor)
        {
            // Drawn seamlessly by DesktopOverlay using real Windows shell icon + label
            return false;
        }
    }
}
