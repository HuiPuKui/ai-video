namespace DesktopOverlay;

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
    public float Side { get; set; }
    public float Vx { get; set; }
    public float Vy { get; set; }
    public float WorldX { get; set; }
    public float WorldY { get; set; }
    public float Rot { get; set; }
    public bool FlipX { get; set; }
    public float Scale { get; set; }
    public List<BoneSegDto> Bones { get; set; } = new();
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
    public float ScaleX { get; set; } = 1f;
    public float ScaleY { get; set; } = 1f;
    public int Frame { get; set; }
    public int Life { get; set; }
    public int LifeMax { get; set; }
    public bool Phase2 { get; set; }
    public string ActionState { get; set; } = "Vanilla";
    public bool IsGrabbed { get; set; }
    public bool IsDashing { get; set; }
    public bool IsOutsideWindow { get; set; }
    public string EntryEdge { get; set; } = "none";
    public int GrabInterruptCount { get; set; }
    public int ConfusionLevel { get; set; }
    public int ConfusionTimer { get; set; }
    public float GagProgress { get; set; }
    public float RetchProgress { get; set; }
    public string BubbleKind { get; set; } = "none";
    public int BubbleFrame { get; set; } = -1;
    public int DizzyFrame { get; set; } = -1;
    public int PuffFrame { get; set; } = -1;
    public string PuffTint { get; set; } = "green";
    public float TargetUiVx { get; set; }
    public float TargetUiVy { get; set; }
    public int EatenHearts { get; set; }
    public int PendingRestoringHearts { get; set; }
    public int EatenManaStars { get; set; }
}

public class BorderEventDto
{
    public long EventId { get; set; }
    public string Kind { get; set; } = "";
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
    public float Side { get; set; }
    public float Vx { get; set; }
    public float Vy { get; set; }
    public float WorldX { get; set; }
    public float WorldY { get; set; }
    public float Rot { get; set; }
    public int Frame { get; set; }
    public bool FlipX { get; set; }
    public float Scale { get; set; }
    public List<BoneSegDto> Bones { get; set; } = new();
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
    public int Frame { get; set; }
    public int Life { get; set; }
    public int LifeMax { get; set; }
    public bool Spinning { get; set; }
    public List<PrimeArmDto> Arms { get; set; } = new();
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

    public HandDto LeftHand { get; set; } = new();
    public HandDto RightHand { get; set; } = new();

    public EocDto Eoc { get; set; } = new();
    public List<UiSlotDto> HeartSlots { get; set; } = new();
    public List<UiSlotDto> ManaSlots { get; set; } = new();

    public PrimeDto Prime { get; set; } = new();
    public WofDto Wof { get; set; } = new();

    public List<ProjDto> Projectiles { get; set; } = new();
    public List<ProjDto> Servants { get; set; } = new();
    public List<BorderEventDto> Events { get; set; } = new();
}

public class OverlayToTmlPacket
{
    public long Seq { get; set; }
    public string Command { get; set; } = "";
    public int CommandId { get; set; }

    public bool BreakoutMode { get; set; }
    public bool BossTakeover { get; set; }
    public bool OverlayOwnsDraw { get; set; }
    public bool HeadSpin { get; set; }
    public bool CrushLockActive { get; set; }
    public int CrushStage { get; set; }

    public int FileIndex { get; set; }
    public float ThrowFileVx { get; set; }
    public float ThrowFileVy { get; set; }
    public int ThrowFileDamage { get; set; }

    public float BreakoutHoverVy { get; set; }

    public float TargetHeadVx { get; set; }
    public float TargetHeadVy { get; set; }
    public float TargetLeftHandVx { get; set; }
    public float TargetLeftHandVy { get; set; }
    public float TargetRightHandVx { get; set; }
    public float TargetRightHandVy { get; set; }
    public float TargetLeftHandRot { get; set; }
    public float TargetRightHandRot { get; set; }

    public bool EocTakeover { get; set; }
    public bool EocMouseGrabbed { get; set; }
    public float TargetEocVx { get; set; }
    public float TargetEocVy { get; set; }
    public float TargetEocVelVx { get; set; }
    public float TargetEocVelVy { get; set; }
    public float TargetEocRot { get; set; }
    public int EocEatCount { get; set; }
    public int EocConfusionLevel { get; set; }
    public bool EocSuppressBounce { get; set; }

    // Skeletron Prime (Episode 3)
    public bool PrimeBreakoutMode { get; set; }
    public bool PrimeTakeover { get; set; }
    public bool PrimeHeadSpin { get; set; }
    public float TargetPrimeHeadVx { get; set; }
    public float TargetPrimeHeadVy { get; set; }
    public float[] TargetPrimeArmVx { get; set; } = new float[4];
    public float[] TargetPrimeArmVy { get; set; } = new float[4];
    public float[] TargetPrimeArmRot { get; set; } = new float[4];

    // Wall of Flesh (Episode 5)
    public bool WofBreakoutMode { get; set; }
    public bool WofOverlayOwnsDraw { get; set; }
    public bool WofRooftopActive { get; set; }
    public bool WofLeftBounceActive { get; set; }
    public bool WofHorizontalCrushActive { get; set; }
    public int WofCrushStage { get; set; }
    public float WofFrontVx { get; set; }
    public int WofRooftopFacing { get; set; } = -1;
    public float WofRooftopMoveSpeed { get; set; }
    public float WofRooftopVelY { get; set; }
    public bool WofRooftopShooting { get; set; }
    public float WofRooftopAimAngle { get; set; }
}
