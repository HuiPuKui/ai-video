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
            if ((!BreakoutBridgeSystem.BreakoutMode && !BreakoutBridgeSystem.PrimeBreakoutMode && !WofBreakoutSystem.WofLeftBounceActive) || !proj.active)
                return;

            // Only bounce normal flying friendly projectiles off the real Win11 window glass!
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

            // Episode 5 Wall of Flesh: Space Gun lasers (or other shots) fired LEFT inside the window bounce visibly off the real Win11 LEFT glass border!
            if (WofBreakoutSystem.WofLeftBounceActive && proj.velocity.X < -0.5f && BorderBounces < 3)
            {
                Vector2 vpPos = BreakoutBridgeSystem.WorldToViewport(proj.Center);
                if (vpPos.X <= 22f)
                {
                    BorderBounces++;
                    Vector2 clampedWorld = BreakoutBridgeSystem.ViewportToWorld(new Vector2(26f, vpPos.Y));
                    proj.Center = new Vector2(clampedWorld.X, proj.Center.Y);
                    proj.velocity.X = MathF.Abs(proj.velocity.X) * 0.90f + 2.0f;
                    proj.velocity.Y += Main.rand.NextFloat(-3.4f, 3.4f);
                    if (proj.type == ProjectileID.GreenLaser)
                        proj.rotation = proj.velocity.ToRotation() + MathHelper.PiOver2;
                    proj.netUpdate = true;

                    bool isGreenLaser = proj.type == ProjectileID.GreenLaser;
                    for (int i = 0; i < 9; i++)
                    {
                        int dType = i % 2 == 0 ? (isGreenLaser ? DustID.GreenTorch : DustID.Torch) : DustID.Glass;
                        int d = Dust.NewDust(new Vector2(clampedWorld.X - 4f, proj.Center.Y - 8f), 8, 16, dType, Main.rand.NextFloat(1.8f, 5.5f), Main.rand.NextFloat(-3.5f, 3.5f), 0, default, 1.55f);
                        Main.dust[d].noGravity = dType != DustID.Glass;
                    }

                    BreakoutBridgeSystem.TryPlayBounceSound(proj.Center);
                    BreakoutBridgeSystem.PushBorderEvent("wof_left_bounce", new Vector2(clampedWorld.X, proj.Center.Y), 1f);
                    return;
                }
            }

            if (!BreakoutBridgeSystem.BreakoutMode && !BreakoutBridgeSystem.PrimeBreakoutMode)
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
