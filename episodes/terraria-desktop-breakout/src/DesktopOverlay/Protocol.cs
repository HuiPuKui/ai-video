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
    public string Kind { get; set; } = "skull";
    public int FileIndex { get; set; }
    public float Vx { get; set; }
    public float Vy { get; set; }
    public float Rot { get; set; }
    public float Scale { get; set; }
    public int Frame { get; set; }
    public bool FlipX { get; set; }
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
    public string State { get; set; } = "Idle";

    public bool PlayerAlive { get; set; }
    public int PlayerLife { get; set; }
    public int PlayerMaxLife { get; set; }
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
    public List<ProjDto> Projectiles { get; set; } = new();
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
}
