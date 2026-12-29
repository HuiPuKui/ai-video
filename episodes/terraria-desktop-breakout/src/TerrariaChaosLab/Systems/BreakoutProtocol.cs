using System.Collections.Generic;

namespace TerrariaChaosLab.Systems
{
    public class BoneSegDto
    {
        public float Vx { get; set; }
        public float Vy { get; set; }
        public float Rot { get; set; }
    }

    public class HandDto
    {
        public bool Active { get; set; }
        public int WhoAmI { get; set; }
        public float Side { get; set; } // +1 = left side of screen (vanilla ai[0]=+1), -1 = right side of screen (vanilla ai[0]=-1)
        public float Vx { get; set; }
        public float Vy { get; set; }
        public float WorldX { get; set; }
        public float WorldY { get; set; }
        public float Rot { get; set; }
        public bool FlipX { get; set; }
        public float Scale { get; set; }
        public List<BoneSegDto> Bones { get; set; } = new List<BoneSegDto>();
    }

    public class ProjDto
    {
        public int WhoAmI { get; set; }
        public string Kind { get; set; } = "skull"; // "skull" | "file" | "mana_star" | "heart"
        public int FileIndex { get; set; }
        public float Vx { get; set; }
        public float Vy { get; set; }
        public float Rot { get; set; }
        public float Scale { get; set; }
        public int Frame { get; set; }
        public bool FlipX { get; set; }
    }

    public class UiSlotDto
    {
        public int Index { get; set; }
        public float Vx { get; set; }
        public float Vy { get; set; }
        public bool Eaten { get; set; }
        public bool IsGolden { get; set; }
    }

    public class EocDto
    {
        public bool Active { get; set; }
        public int WhoAmI { get; set; }
        public float Vx { get; set; }
        public float Vy { get; set; }
        public float WorldX { get; set; }
        public float WorldY { get; set; }
        public float Rot { get; set; }
        public float Scale { get; set; }
        public float ScaleX { get; set; } = 1f;     // Squash & stretch horizontal multiplier (Retching heave!)
        public float ScaleY { get; set; } = 1f;     // Squash & stretch vertical multiplier
        public int Frame { get; set; }             // 0..2 Phase1, 3..5 Phase2 mouth
        public int Life { get; set; }
        public int LifeMax { get; set; }
        public bool Phase2 { get; set; }
        public string ActionState { get; set; } = "Vanilla";
        public bool IsGrabbed { get; set; }
        public bool IsDashing { get; set; }
        public bool IsOutsideWindow { get; set; }
        public string EntryEdge { get; set; } = "none"; // "none" | "left" | "right" | "top" | "bottom"
        public int GrabInterruptCount { get; set; }
        public int ConfusionLevel { get; set; }    // 0 = none, 1 = ?, 2 = ??, 3 = ???
        public int ConfusionTimer { get; set; }
        public float GagProgress { get; set; }     // 0..1 disgust shudder when eating mana star
        public float RetchProgress { get; set; }   // 0..1 sickly green nausea tint when retching/shaken
        public string BubbleKind { get; set; } = "none"; // "none" | "retch" | "disgust" | "confused"
        public int BubbleFrame { get; set; } = -1;       // Frame index into Bubble*.png (-1 = hidden)
        public int DizzyFrame { get; set; } = -1;        // Frame index into EocDizzyRing.png (-1 = hidden)
        public int PuffFrame { get; set; } = -1;         // Frame index into EocRetchPuff.png (-1 = hidden)
        public string PuffTint { get; set; } = "green";  // "green" | "blue"
        public float TargetUiVx { get; set; }
        public float TargetUiVy { get; set; }
        public int EatenHearts { get; set; }
        public int PendingRestoringHearts { get; set; }
        public int EatenManaStars { get; set; }
    }

    public class BorderEventDto
    {
        public long EventId { get; set; }
        public string Kind { get; set; } = ""; // "glass_bounce" | "file_hit" | "skull_fire" | "eoc_phase2" | "eoc_eat_heart" | "eoc_retch_start" | "eoc_spit_heart" | "eoc_heart_restored" | "eoc_eat_mana" | "eoc_gag_mana" | "eoc_spit_mana" | "eoc_dash_roar" | "eoc_grabbed" | "eoc_released" | "eoc_confused" | "eoc_border_slam" | "eoc_border_breach" | "eoc_recycled"
        public int FileIndex { get; set; }
        public float Vx { get; set; }
        public float Vy { get; set; }
        public float Power { get; set; }
    }

    public class PrimeArmDto
    {
        public bool Active { get; set; }
        public int WhoAmI { get; set; }
        public int Kind { get; set; } // 0=Cannon(128), 1=Saw(129), 2=Vice(130), 3=Laser(131)
        public float Side { get; set; } // ai[0]: +1 or -1
        public float Vx { get; set; }
        public float Vy { get; set; }
        public float WorldX { get; set; }
        public float WorldY { get; set; }
        public float Rot { get; set; }
        public int Frame { get; set; }
        public bool FlipX { get; set; }
        public float Scale { get; set; }
        public List<BoneSegDto> Bones { get; set; } = new List<BoneSegDto>();
    }

    public class PrimeDto
    {
        public bool Active { get; set; }
        public int WhoAmI { get; set; }
        public float Vx { get; set; }
        public float Vy { get; set; }
        public float WorldX { get; set; }
        public float WorldY { get; set; }
        public float Rot { get; set; }
        public float Scale { get; set; }
        public int Frame { get; set; } // 0..1 normal, 2 spiked spin
        public int Life { get; set; }
        public int LifeMax { get; set; }
        public bool Spinning { get; set; }
        public List<PrimeArmDto> Arms { get; set; } = new List<PrimeArmDto>();
    }

    public class WofDto
    {
        public bool Active { get; set; }
        public int WhoAmI { get; set; }
        public int Life { get; set; }
        public int LifeMax { get; set; }
        public bool GuideSacrificed { get; set; }
        public bool RooftopActive { get; set; }
        public bool PlayerSpriteExported { get; set; }
        public bool GunSpriteExported { get; set; }
        public string GunName { get; set; } = "";
        public string RevengeState { get; set; } = "None";

        // Real in-game player movement physics & Space Gun stats (so rooftop feels 100% identical to in-game!)
        public float MaxRunSpeed { get; set; } = 3.0f;
        public float AccRunSpeed { get; set; } = 6.0f;
        public float RunAccel { get; set; } = 0.10f;
        public float RunSlowdown { get; set; } = 0.20f;
        public float JumpSpeed { get; set; } = 5.01f;
        public float Gravity { get; set; } = 0.40f;
        public int SpaceGunUseTime { get; set; } = 17;
        public int SpaceGunDamage { get; set; } = 22;
        public float SpaceGunScale { get; set; } = 1.0f;
    }

    public class TmlToOverlayPacket
    {
        public long Seq { get; set; }
        public bool InWorld { get; set; }
        public int ScreenW { get; set; }
        public int ScreenH { get; set; }
        public float ZoomX { get; set; }
        public float ZoomY { get; set; }
        public bool OverlayOwnsDraw { get; set; }
        public bool AssetsExported { get; set; }
        public bool EocAssetsExported { get; set; }
        public bool PrimeAssetsExported { get; set; }
        public bool WofAssetsExported { get; set; }
        public string State { get; set; } = "Idle";

        public bool PlayerAlive { get; set; }
        public bool PlayerEmptyHand { get; set; }
        public int PlayerLife { get; set; }
        public int PlayerMaxLife { get; set; }
        public int PlayerMana { get; set; }
        public int PlayerMaxMana { get; set; }
        public float PlayerVx { get; set; }
        public float PlayerVy { get; set; }

        public bool HeadActive { get; set; }
        public int HeadWhoAmI { get; set; }
        public float HeadVx { get; set; }
        public float HeadVy { get; set; }
        public float HeadWorldX { get; set; }
        public float HeadWorldY { get; set; }
        public float HeadRot { get; set; }
        public float HeadScale { get; set; }
        public int HeadLife { get; set; }
        public int HeadLifeMax { get; set; }

        public HandDto LeftHand { get; set; } = new HandDto();
        public HandDto RightHand { get; set; } = new HandDto();

        // Eye of Cthulhu (Episode 2) telemetry + exact top-right UI icon viewport coords
        public EocDto Eoc { get; set; } = new EocDto();
        public List<UiSlotDto> HeartSlots { get; set; } = new List<UiSlotDto>();
        public List<UiSlotDto> ManaSlots { get; set; } = new List<UiSlotDto>();

        // Skeletron Prime (Episode 3) telemetry: head + 4 arms with exact vanilla BoneArm2 segments
        public PrimeDto Prime { get; set; } = new PrimeDto();

        // Wall of Flesh (Episode 5) telemetry
        public WofDto Wof { get; set; } = new WofDto();

        public List<ProjDto> Projectiles { get; set; } = new List<ProjDto>();
        public List<ProjDto> Servants { get; set; } = new List<ProjDto>();
        public List<BorderEventDto> Events { get; set; } = new List<BorderEventDto>();
    }

    public class OverlayToTmlPacket
    {
        public long Seq { get; set; }
        public string Command { get; set; } = "";
        public int CommandId { get; set; }

        // Mode flags (shared + Skeletron)
        public bool BreakoutMode { get; set; }     // Vanilla AI + hover bias + bullet bounce + skull mirror
        public bool BossTakeover { get; set; }     // Hand/head driven by Overlay choreography (F4/F7/X-rip/F3)
        public bool OverlayOwnsDraw { get; set; }  // Suppress vanilla DrawNPCDirect (0 ghosting!)
        public bool HeadSpin { get; set; }
        public bool CrushLockActive { get; set; }
        public int CrushStage { get; set; }        // 0, 1, 2, 3

        // Payload for THROW_FILE
        public int FileIndex { get; set; }
        public float ThrowFileVx { get; set; }
        public float ThrowFileVy { get; set; }
        public int ThrowFileDamage { get; set; }

        // Desired hover height above Win11 title bar (viewport Y)
        public float BreakoutHoverVy { get; set; }

        // Targets used during Skeletron BossTakeover (viewport coords)
        public float TargetHeadVx { get; set; }
        public float TargetHeadVy { get; set; }
        public float TargetLeftHandVx { get; set; }
        public float TargetLeftHandVy { get; set; }
        public float TargetRightHandVx { get; set; }
        public float TargetRightHandVy { get; set; }
        public float TargetLeftHandRot { get; set; }
        public float TargetRightHandRot { get; set; }

        // Eye of Cthulhu (Episode 2) Overlay takeover & out-of-window mouse drag
        public bool EocTakeover { get; set; }          // Overlay directly sets EoC viewport target (even outside window!)
        public bool EocMouseGrabbed { get; set; }      // Global Win32 mouse is actively dragging EoC
        public float TargetEocVx { get; set; }         // Desired viewport X (can be < 0 or > ScreenW on desktop)
        public float TargetEocVy { get; set; }         // Desired viewport Y (can be < 0 or > ScreenH on desktop)
        public float TargetEocVelVx { get; set; }      // Throw velocity X in viewport px/tick on EOC_DRAG_RELEASE
        public float TargetEocVelVy { get; set; }      // Throw velocity Y in viewport px/tick on EOC_DRAG_RELEASE
        public float TargetEocRot { get; set; }        // Optional rotation override when EocTakeover is true
        public int EocEatCount { get; set; }           // Optional heart count for EOC_EAT_HEARTS (default 2)
        public int EocConfusionLevel { get; set; }     // Optional level (1..3) for EOC_CONFUSED
        public bool EocSuppressBounce { get; set; }    // True when flinging toward desktop Recycle Bin (skip inner border bounce)

        // Skeletron Prime (Episode 3) breakout & 4-arm choreography takeover
        public bool PrimeBreakoutMode { get; set; }    // Vanilla AI + hover bias above title bar
        public bool PrimeTakeover { get; set; }        // Overlay drives head + 4 arms (window sawing, calculator, etc.)
        public bool PrimeHeadSpin { get; set; }
        public float TargetPrimeHeadVx { get; set; }
        public float TargetPrimeHeadVy { get; set; }
        public float[] TargetPrimeArmVx { get; set; } = new float[4]; // 0=Cannon, 1=Saw, 2=Vice, 3=Laser
        public float[] TargetPrimeArmVy { get; set; } = new float[4];
        public float[] TargetPrimeArmRot { get; set; } = new float[4];

        // Wall of Flesh (Episode 5) real-desktop breakout & rooftop choreography
        public bool WofBreakoutMode { get; set; }
        public bool WofOverlayOwnsDraw { get; set; }
        public bool WofRooftopActive { get; set; }
        public bool WofLeftBounceActive { get; set; }
        public bool WofHorizontalCrushActive { get; set; }
        public int WofCrushStage { get; set; } // 0, 1, 2, 3
        public float WofFrontVx { get; set; }  // Wall of Flesh front X in game viewport coordinates
        public int WofRooftopFacing { get; set; } = -1; // -1 left, +1 right
        public float WofRooftopMoveSpeed { get; set; }  // 0 = idle, >0 = vanilla walk speed
        public float WofRooftopVelY { get; set; }       // 0 = grounded, !=0 = airborne jump/fall
        public bool WofRooftopShooting { get; set; }    // true while firing held weapon on title bar
        public float WofRooftopAimAngle { get; set; }   // radians in screen space from shoulder to aim target
    }
}
