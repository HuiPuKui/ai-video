using System.IO;
using Terraria.ModLoader;

namespace TerrariaChaosLab
{
    public class TerrariaChaosLab : Mod
    {
        public const int PortTmlToOverlay = 27841;
        public const int PortOverlayToTml = 27842;

        public static string SharedAssetDir => Path.Combine(Path.GetTempPath(), "TerrariaDesktopBreakout");

        public override void Load()
        {
            Directory.CreateDirectory(SharedAssetDir);
        }

        public override void Unload()
        {
        }
    }
}
