using System;
using Microsoft.Xna.Framework;
using Terraria;
using Terraria.DataStructures;
using Terraria.ID;
using Terraria.ModLoader;

namespace TerrariaChaosLab.Systems
{
    public class BreakoutPlayer : ModPlayer
    {
        public bool KeepSafe = false;

        // Eye of Cthulhu (Episode 2): eaten top-right UI hearts & mana stars
        public int EatenHearts = 0;
        public int EatenManaStars = 0;

        public override void PostUpdateEquips()
        {
            if (EatenHearts > 0)
            {
                Player.statLifeMax2 = Math.Max(20, Player.statLifeMax2 - EatenHearts * 20);
                if (Player.statLife > Player.statLifeMax2)
                    Player.statLife = Player.statLifeMax2;
            }

            if (EatenManaStars > 0)
            {
                Player.statManaMax2 = Math.Max(0, Player.statManaMax2 - EatenManaStars * 20);
                if (Player.statMana > Player.statManaMax2)
                    Player.statMana = Player.statManaMax2;
            }
        }

        public override bool CanUseItem(Item item)
        {
            // Prevent swinging/shooting when clicking directly on Phase 2 Eye of Cthulhu to grab & drag it
            if (EocBreakoutSystem.ShouldBlockItemUseForGrab())
                return false;

            // Prevent swinging weapons when holding/throwing the real Guide or while on Win11 desktop rooftop!
            if (GuideSacrificeSystem.ShouldBlockItemUse() || WofBreakoutSystem.WofRooftopActive)
                return false;

            return base.CanUseItem(item);
        }

        public override void SetControls()
        {
            if (Player.whoAmI != Main.myPlayer) return;

            if (GuideSacrificeSystem.IsRevengeControllingPlayer && !Player.dead)
            {
                Player.controlLeft = false;
                Player.controlRight = false;
                Player.controlUp = false;
                Player.controlJump = false;
                Player.controlHook = false;
                Player.controlMount = false;
                Player.controlUseItem = false;
                // Drop cleanly through Hellbridge platforms straight into real lava when the Guide throws you!
                Player.controlDown = GuideSacrificeSystem.IsRevengePlayerThrown;
            }
        }

        public override void PostUpdate()
        {
            if (Player.whoAmI == Main.myPlayer)
                GuideSacrificeSystem.UpdatePlayerArm(Player);
        }

        public override void HideDrawLayers(PlayerDrawSet drawInfo)
        {
            // 100% hide the in-window character while they are walking/shooting on top of the real Win11 title bar!
            // (Keep visible during our offscreen RenderTarget2D capture!)
            if (drawInfo.drawPlayer.whoAmI == Main.myPlayer
                && WofBreakoutSystem.WofRooftopActive
                && !WofBreakoutSystem.IsCapturingLivePlayer)
            {
                foreach (var layer in PlayerDrawLayerLoader.Layers)
                    layer.Hide();
            }
        }

        public override void ModifyDrawInfo(ref PlayerDrawSet drawInfo)
        {
            if (Player.whoAmI == Main.myPlayer)
            {
                GuideSacrificeSystem.UpdatePlayerArm(Player);

                if (WofBreakoutSystem.IsCapturingLivePlayer)
                {
                    // Use crisp full-bright colors when capturing the live player for the real Win11 desktop
                    // so armor, vanity, hair, skin, clothes & accessories match daylight Terraria instead of dim Underworld shadow.
                    drawInfo.colorArmorHead = Color.White;
                    drawInfo.colorArmorBody = Color.White;
                    drawInfo.colorArmorLegs = Color.White;
                    drawInfo.colorEyeWhites = Color.White;
                    drawInfo.colorEyes = Player.eyeColor;
                    drawInfo.colorHead = Player.skinColor;
                    drawInfo.colorBodySkin = Player.skinColor;
                    drawInfo.colorLegs = Player.skinColor;
                    drawInfo.colorShirt = Player.shirtColor;
                    drawInfo.colorUnderShirt = Player.underShirtColor;
                    drawInfo.colorPants = Player.pantsColor;
                    drawInfo.colorShoes = Player.shoeColor;
                    drawInfo.colorHair = Player.GetHairColor(useLighting: false);
                    drawInfo.colorMount = Color.White;
                    drawInfo.itemColor = Color.White;
                }
            }
        }

        public override bool CanBeHitByNPC(NPC npc, ref int cooldownSlot)
        {
            if (KeepSafe)
                return false;
            return base.CanBeHitByNPC(npc, ref cooldownSlot);
        }

        public override bool CanBeHitByProjectile(Projectile proj)
        {
            if (KeepSafe)
                return false;
            return base.CanBeHitByProjectile(proj);
        }

        public override void PreUpdateMovement()
        {
            if (WofBreakoutSystem.WofRooftopActive && !Player.dead)
            {
                Player.velocity = Vector2.Zero;
                return;
            }

            if (GuideSacrificeSystem.IsRevengeHoisting && !Player.dead)
            {
                Player.velocity = Vector2.Zero;
                return;
            }

            // During active Wall of Flesh horizontal window crush, nudge player toward right-side crush zone & spray panic smoke
            if (WofBreakoutSystem.WofHorizontalCrushActive && WofBreakoutSystem.WofCrushStage >= 1 && !Player.dead)
            {
                if (Player.velocity.X < 0f)
                    Player.velocity.X *= 0.25f;

                if (WofBreakoutSystem.WofCrushStage >= 2 && Main.rand.NextBool(3))
                {
                    int d = Dust.NewDust(Player.TopLeft, Player.width, Player.height, DustID.Smoke, 1.2f, -0.5f, 100, default, 1.2f);
                    Main.dust[d].noGravity = true;
                }
            }

            // During active hydraulic crush hits 1 & 2, clamp vertical jumping so player feels trapped between window edges
            if (BreakoutBridgeSystem.CrushLockActive && BreakoutBridgeSystem.CrushStage >= 1 && !Player.dead)
            {
                if (Player.velocity.Y < 0f)
                    Player.velocity.Y *= 0.2f;

                if (BreakoutBridgeSystem.CrushStage >= 2 && Main.rand.NextBool(3))
                {
                    int d = Dust.NewDust(Player.TopLeft, Player.width, 4, DustID.Smoke, 0f, 1.5f, 100, default, 1.2f);
                    Main.dust[d].noGravity = true;
                }
            }
        }
    }
}
