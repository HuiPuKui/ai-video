using System;
using System.Collections.Generic;
using Microsoft.Xna.Framework;
using Microsoft.Xna.Framework.Graphics;
using ReLogic.Content;
using Terraria;
using Terraria.GameContent;
using Terraria.ModLoader;

namespace TerrariaChaosLab.Systems
{
    public struct UiSlotInfo
    {
        public int Index;
        public Vector2 UiCenter;       // Virtual UI space (pre-UIScaleMatrix)
        public Vector2 ViewportCenter; // Actual backbuffer viewport pixel coords (post-UIScaleMatrix)
        public bool IsGolden;
        public uint LastSeenTick;
    }

    /// <summary>
    /// Captures exact screen/viewport coordinates of Terraria's top-right Heart &amp; Mana Star UI
    /// across Classic / Fancy resource display sets, hides eaten slots, and makes nearby hearts
    /// tremble in fear while Eye of Cthulhu is chomping them.
    /// </summary>
    public class ResourceUiOverlay : ModResourceOverlay
    {
        public static readonly Dictionary<int, UiSlotInfo> HeartSlots = new Dictionary<int, UiSlotInfo>();
        public static readonly Dictionary<int, UiSlotInfo> ManaSlots = new Dictionary<int, UiSlotInfo>();
        private static readonly Dictionary<int, Vector2> LastKnownHeartViewportPos = new Dictionary<int, Vector2>();

        public static readonly HashSet<int> HiddenHeartIndices = new HashSet<int>();
        public static readonly HashSet<int> HiddenManaIndices = new HashSet<int>();

        public static void ClearHiddenSlots()
        {
            HiddenHeartIndices.Clear();
            HiddenManaIndices.Clear();
        }

        /// <summary>
        /// Unhides the lowest-index hidden heart slot (so restored hearts re-appear left-to-right cleanly).
        /// </summary>
        public static void UnhideOneHeartSlot()
        {
            if (HiddenHeartIndices.Count == 0)
                return;

            int minIdx = int.MaxValue;
            foreach (int idx in HiddenHeartIndices)
            {
                if (idx < minIdx)
                    minIdx = idx;
            }
            if (minIdx != int.MaxValue)
                HiddenHeartIndices.Remove(minIdx);
        }

        /// <summary>
        /// Computes the exact viewport pixel coordinate where the next restored heart should snap back into the top-right UI.
        /// </summary>
        public static Vector2 GetNextHeartRestoreViewportPos()
        {
            // Prefer exact cached position of the lowest-index hidden heart if still known
            int minHidden = int.MaxValue;
            foreach (int idx in HiddenHeartIndices)
            {
                if (idx < minHidden && (HeartSlots.ContainsKey(idx) || LastKnownHeartViewportPos.ContainsKey(idx)))
                    minHidden = idx;
            }
            if (minHidden != int.MaxValue)
            {
                if (HeartSlots.TryGetValue(minHidden, out UiSlotInfo activeInfo))
                    return activeInfo.ViewportCenter;
                return LastKnownHeartViewportPos[minHidden];
            }

            // Otherwise compute next slot position relative to slot 0 & slot 1 spacing
            if (TryGetRightmostVisibleHeart(out UiSlotInfo rightmost))
            {
                int nextIdx = rightmost.Index + 1;
                if (HeartSlots.TryGetValue(0, out UiSlotInfo slot0))
                {
                    float dx = HeartSlots.TryGetValue(1, out UiSlotInfo slot1)
                        ? (slot1.ViewportCenter.X - slot0.ViewportCenter.X)
                        : (26f * Main.UIScale);
                    float dy = 26f * Main.UIScale;
                    int col = nextIdx % 10;
                    int row = nextIdx / 10;
                    return new Vector2(slot0.ViewportCenter.X + col * dx, slot0.ViewportCenter.Y + row * dy);
                }

                return rightmost.ViewportCenter + new Vector2(26f * Main.UIScale, 0f);
            }

            return new Vector2(Main.screenWidth - 280f * Main.UIScale, 46f * Main.UIScale);
        }

        public static void ClearAllCaches()
        {
            HeartSlots.Clear();
            ManaSlots.Clear();
            LastKnownHeartViewportPos.Clear();
            HiddenHeartIndices.Clear();
            HiddenManaIndices.Clear();
        }

        public static void PruneStaleSlots(uint currentTick)
        {
            PruneDict(HeartSlots, currentTick);
            PruneDict(ManaSlots, currentTick);
        }

        private static void PruneDict(Dictionary<int, UiSlotInfo> dict, uint currentTick)
        {
            if (dict.Count == 0) return;
            List<int> stale = null;
            foreach (var kv in dict)
            {
                if (currentTick > kv.Value.LastSeenTick + 12)
                {
                    stale ??= new List<int>();
                    stale.Add(kv.Key);
                }
            }
            if (stale != null)
            {
                for (int i = 0; i < stale.Count; i++)
                    dict.Remove(stale[i]);
            }
        }

        public static bool TryGetRightmostVisibleHeart(out UiSlotInfo result)
        {
            result = default;
            bool found = false;
            int bestIdx = -1;

            foreach (var kv in HeartSlots)
            {
                if (HiddenHeartIndices.Contains(kv.Key))
                    continue;
                if (kv.Key > bestIdx)
                {
                    bestIdx = kv.Key;
                    result = kv.Value;
                    found = true;
                }
            }
            return found;
        }

        public static bool TryGetTargetManaStar(out UiSlotInfo result)
        {
            result = default;
            bool found = false;
            int bestIdx = -1;

            // Pick the lowest/outermost visible mana star (or index 0 if only 1 left)
            foreach (var kv in ManaSlots)
            {
                if (HiddenManaIndices.Contains(kv.Key))
                    continue;
                if (kv.Key > bestIdx)
                {
                    bestIdx = kv.Key;
                    result = kv.Value;
                    found = true;
                }
            }
            return found;
        }

        public static List<UiSlotDto> BuildHeartDtos()
        {
            var list = new List<UiSlotDto>(HeartSlots.Count);
            foreach (var kv in HeartSlots)
            {
                list.Add(new UiSlotDto
                {
                    Index = kv.Key,
                    Vx = kv.Value.ViewportCenter.X,
                    Vy = kv.Value.ViewportCenter.Y,
                    Eaten = HiddenHeartIndices.Contains(kv.Key),
                    IsGolden = kv.Value.IsGolden
                });
            }
            list.Sort((a, b) => a.Index.CompareTo(b.Index));
            return list;
        }

        public static List<UiSlotDto> BuildManaDtos()
        {
            var list = new List<UiSlotDto>(ManaSlots.Count);
            foreach (var kv in ManaSlots)
            {
                list.Add(new UiSlotDto
                {
                    Index = kv.Key,
                    Vx = kv.Value.ViewportCenter.X,
                    Vy = kv.Value.ViewportCenter.Y,
                    Eaten = HiddenManaIndices.Contains(kv.Key),
                    IsGolden = false
                });
            }
            list.Sort((a, b) => a.Index.CompareTo(b.Index));
            return list;
        }

        public override bool PreDrawResource(ResourceOverlayDrawContext context)
        {
            Asset<Texture2D> asset = context.texture;
            if (asset == null)
                return true;

            bool isHeartFill = IsHeartFillAsset(asset, out bool isGolden);
            bool isHeartPanel = !isHeartFill && IsHeartPanelAsset(asset);
            bool isManaFill = !isHeartFill && !isHeartPanel && IsManaFillAsset(asset);
            bool isManaPanel = !isHeartFill && !isHeartPanel && !isManaFill && IsManaPanelAsset(asset);

            if (!isHeartFill && !isHeartPanel && !isManaFill && !isManaPanel)
                return true;

            int idx = context.resourceNumber;

            // Record exact coordinates for heart & mana fills
            if (isHeartFill || isManaFill)
            {
                Vector2 texSize = context.source.HasValue
                    ? new Vector2(context.source.Value.Width, context.source.Value.Height)
                    : (asset.Value != null ? new Vector2(asset.Value.Width, asset.Value.Height) : new Vector2(22f, 22f));
                Vector2 uiCenter = context.position + (texSize * 0.5f - context.origin) * context.scale;
                Vector2 vpCenter = Vector2.Transform(uiCenter, Main.UIScaleMatrix);

                var info = new UiSlotInfo
                {
                    Index = idx,
                    UiCenter = uiCenter,
                    ViewportCenter = vpCenter,
                    IsGolden = isGolden,
                    LastSeenTick = Main.GameUpdateCount
                };

                if (isHeartFill)
                {
                    HeartSlots[idx] = info;
                    LastKnownHeartViewportPos[idx] = vpCenter;
                }
                else
                    ManaSlots[idx] = info;
            }

            // Hide eaten hearts or eaten mana stars
            if ((isHeartFill || isHeartPanel) && HiddenHeartIndices.Contains(idx))
                return false;

            if ((isManaFill || isManaPanel) && HiddenManaIndices.Contains(idx))
                return false;

            // Comedic visual polish: when Eye of Cthulhu is eating UI, target slot shrinks/shakes into mouth,
            // and neighboring hearts tremble in panic!
            if (isHeartFill || isHeartPanel)
            {
                if (EocBreakoutSystem.TryGetHeartPanicOffset(idx, out Vector2 offset, out float rotOffset, out float scaleMul))
                {
                    context.position += offset;
                    context.rotation += rotOffset;
                    context.scale *= scaleMul;
                    context.Draw();
                    return false;
                }
            }
            else if (isManaFill || isManaPanel)
            {
                if (EocBreakoutSystem.TryGetManaPanicOffset(idx, out Vector2 offset, out float rotOffset, out float scaleMul))
                {
                    context.position += offset;
                    context.rotation += rotOffset;
                    context.scale *= scaleMul;
                    context.Draw();
                    return false;
                }
            }

            return true;
        }

        private static bool IsHeartFillAsset(Asset<Texture2D> asset, out bool isGolden)
        {
            isGolden = false;
            if (asset == TextureAssets.Heart)
                return true;
            if (asset == TextureAssets.Heart2)
            {
                isGolden = true;
                return true;
            }

            string name = asset.Name;
            if (string.IsNullOrEmpty(name))
                return false;

            if (name.Contains("Heart_Fill_B", StringComparison.Ordinal))
            {
                isGolden = true;
                return true;
            }
            if (name.Contains("Heart_Fill", StringComparison.Ordinal))
                return true;

            return false;
        }

        private static bool IsHeartPanelAsset(Asset<Texture2D> asset)
        {
            string name = asset.Name;
            if (string.IsNullOrEmpty(name))
                return false;

            return name.Contains("Heart_Panel", StringComparison.Ordinal) ||
                   name.Contains("Heart_Left", StringComparison.Ordinal) ||
                   name.Contains("Heart_Middle", StringComparison.Ordinal) ||
                   name.Contains("Heart_Right", StringComparison.Ordinal) ||
                   name.Contains("Heart_Single", StringComparison.Ordinal);
        }

        private static bool IsManaFillAsset(Asset<Texture2D> asset)
        {
            if (asset == TextureAssets.Mana)
                return true;

            string name = asset.Name;
            return !string.IsNullOrEmpty(name) && name.Contains("Star_Fill", StringComparison.Ordinal);
        }

        private static bool IsManaPanelAsset(Asset<Texture2D> asset)
        {
            string name = asset.Name;
            if (string.IsNullOrEmpty(name))
                return false;

            return name.Contains("Star_A", StringComparison.Ordinal) ||
                   name.Contains("Star_B", StringComparison.Ordinal) ||
                   name.Contains("Star_C", StringComparison.Ordinal) ||
                   name.Contains("Star_Single", StringComparison.Ordinal);
        }
    }
}
