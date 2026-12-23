using System;
using Microsoft.Xna.Framework;
using Microsoft.Xna.Framework.Graphics;
using Terraria;
using Terraria.ID;
using Terraria.ModLoader;
using TerrariaChaosLab.Systems;

namespace TerrariaChaosLab.Global
{
    public class BreakoutGlobalProjectile : GlobalProjectile
    {
        public override bool InstancePerEntity => true;

        public int BorderBounces;

        public override void PostAI(Projectile proj)
        {
            if ((!BreakoutBridgeSystem.BreakoutMode && !BreakoutBridgeSystem.PrimeBreakoutMode) || !proj.active)
                return;

            // Only bounce normal flying friendly projectiles off the real Win11 title-bar glass!
            // Skip held swords, Zenith, spears, drills, flails, pets, minions, bobbers, whips.
            if (!proj.friendly || proj.hostile || proj.damage <= 0)
                return;
            if (Main.projPet[proj.type] || proj.minion || proj.sentry || proj.bobber)
                return;

            int ai = proj.aiStyle;
            if (ai == ProjAIStyleID.Spear || ai == ProjAIStyleID.Drill || ai == ProjAIStyleID.Flail ||
                ai == ProjAIStyleID.HeldProjectile || ai == ProjAIStyleID.Whip || ai == ProjAIStyleID.Yoyo ||
                ai == 161 /* Zenith */ || ai == 7 /* Grapple */ || ai == 75 /* Arkhalis */)
                return;

            float glassY = Main.screenPosition.Y + 10f;
            if (proj.velocity.Y < -0.5f && proj.Top.Y <= glassY && BorderBounces < 3)
            {
                BorderBounces++;
                proj.position.Y = glassY + 2f;
                proj.velocity.Y = MathF.Abs(proj.velocity.Y) * 0.72f + 1.5f;
                proj.velocity.X += Main.rand.NextFloat(-2.2f, 2.2f);
                proj.netUpdate = true;

                // Spark burst inside window
                for (int i = 0; i < 6; i++)
                {
                    int d = Dust.NewDust(new Vector2(proj.Center.X - 8f, glassY), 16, 6, DustID.Glass, Main.rand.NextFloat(-3.5f, 3.5f), Main.rand.NextFloat(1.0f, 4.5f), 0, default, 1.35f);
                    Main.dust[d].noGravity = false;
                }

                BreakoutBridgeSystem.TryPlayBounceSound(proj.Center);
                BreakoutBridgeSystem.PushBorderEvent("glass_bounce", new Vector2(proj.Center.X, glassY), 1f);
            }
        }

        public override bool PreDraw(Projectile proj, ref Color lightColor)
        {
            // Hide Boss skulls / Prime bombs & death lasers inside window when Overlay draws them seamlessly across borders
            if (BreakoutBridgeSystem.OverlayOwnsDraw &&
                (proj.type == ProjectileID.Skull || proj.type == ProjectileID.BombSkeletronPrime || proj.type == ProjectileID.DeathLaser))
                return false;

            return true;
        }
    }
}
