import Foundation
import AppKit
import CoreGraphics

let outDir = "/Users/huipukui/Desktop/All/github/ai-video/episodes/terraria-archive-02-eow/assets/props/terminal"
try? FileManager.default.createDirectory(atPath: outDir, withIntermediateDirectories: true)

let W = 1024
let H = 768

func color(_ r: CGFloat, _ g: CGFloat, _ b: CGFloat, _ a: CGFloat = 1.0) -> NSColor {
    return NSColor(calibratedRed: r/255.0, green: g/255.0, blue: b/255.0, alpha: a)
}

func makeFont(_ name: String, _ size: CGFloat, fallbackBold: Bool = false) -> NSFont {
    if let f = NSFont(name: name, size: size) { return f }
    return fallbackBold ? NSFont.boldSystemFont(ofSize: size) : NSFont.systemFont(ofSize: size)
}

func drawText(_ str: String, x: CGFloat, yTop: CGFloat, font: NSFont, col: NSColor, maxW: CGFloat = 960) {
    let attrs: [NSAttributedString.Key: Any] = [
        .font: font,
        .foregroundColor: col,
    ]
    let ns = NSAttributedString(string: str, attributes: attrs)
    let sz = ns.size()
    let rect = NSRect(x: x, y: CGFloat(H) - yTop - sz.height, width: maxW, height: sz.height + 12)
    ns.draw(in: rect)
}

func renderScreen(filename: String, drawBlock: (CGContext) -> Void) {
    guard let rep = NSBitmapImageRep(
        bitmapDataPlanes: nil, pixelsWide: W, pixelsHigh: H,
        bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
        colorSpaceName: .calibratedRGB, bytesPerRow: 0, bitsPerPixel: 0
    ) else { fatalError("Failed to create bitmap") }

    NSGraphicsContext.saveGraphicsState()
    let ctx = NSGraphicsContext(bitmapImageRep: rep)!
    NSGraphicsContext.current = ctx
    let cg = ctx.cgContext
    cg.setShouldAntialias(true)
    cg.setAllowsAntialiasing(true)

    drawBlock(cg)

    // Subtle 1998 retro LCD scanlines + pixel matrix grid
    cg.setFillColor(red: 0, green: 0, blue: 0, alpha: 0.22)
    for y in stride(from: 0, to: H, by: 4) {
        cg.fill(CGRect(x: 0.0, y: CGFloat(y), width: CGFloat(W), height: 1.5))
    }
    cg.setFillColor(red: 0, green: 0, blue: 0, alpha: 0.08)
    for x in stride(from: 0, to: W, by: 4) {
        cg.fill(CGRect(x: CGFloat(x), y: 0.0, width: 1.0, height: CGFloat(H)))
    }

    // Subtle CRT edge vignette
    let gradColors = [
        CGColor(red: 0, green: 0, blue: 0, alpha: 0.0),
        CGColor(red: 0, green: 0, blue: 0, alpha: 0.55)
    ] as CFArray
    if let grad = CGGradient(colorsSpace: CGColorSpaceCreateDeviceRGB(), colors: gradColors, locations: [0.62, 1.0]) {
        cg.drawRadialGradient(
            grad,
            startCenter: CGPoint(x: W/2, y: H/2), startRadius: 220,
            endCenter: CGPoint(x: W/2, y: H/2), endRadius: 650,
            options: [.drawsAfterEndLocation]
        )
    }

    NSGraphicsContext.restoreGraphicsState()

    guard let pngData = rep.representation(using: .png, properties: [:]) else {
        fatalError("PNG encoding failed")
    }
    let path = "\(outDir)/\(filename)"
    try! pngData.write(to: URL(fileURLWithPath: path))
    print("Saved \(path)")
}

let fHeader   = makeFont("STHeitiSC-Medium", 28, fallbackBold: true)
let fSub      = makeFont("Menlo-Bold", 23, fallbackBold: true)
let fBody     = makeFont("STHeitiSC-Medium", 33, fallbackBold: true)
let fAlertBig = makeFont("STHeitiSC-Medium", 44, fallbackBold: true)
let fFooter   = makeFont("Menlo-Bold", 24, fallbackBold: true)
let fWarnCn   = makeFont("STHeitiSC-Medium", 26, fallbackBold: true)

// ---------------- STAGE 1: Scanning (Green Phosphor, #01 & #02 logged) ----------------
renderScreen(filename: "term_screen_s1_scan.png") { cg in
    // Background
    color(6, 22, 11).setFill()
    NSBezierPath.fill(NSRect(x: 0, y: 0, width: W, height: H))

    // Outer double bezel border
    color(48, 220, 102, 0.85).setStroke()
    let border = NSBezierPath(rect: NSRect(x: 24, y: 24, width: W - 48, height: H - 48))
    border.lineWidth = 4
    border.stroke()

    // Inverted phosphor-green header bar
    color(56, 238, 118).setFill()
    NSBezierPath.fill(NSRect(x: 24, y: H - 96, width: W - 48, height: 72))
    drawText("FIELD-MON 07号矿区异常终端", x: 44, yTop: 42, font: fHeader, col: color(5, 20, 10))
    drawText("1998-07-14 02:14", x: 735, yTop: 46, font: fSub, col: color(5, 20, 10))

    // Section title
    drawText(">> SEISMIC / ANOMALY EVENT LOG", x: 48, yTop: 124, font: fSub, col: color(65, 245, 130))
    color(40, 175, 85, 0.7).setFill()
    NSBezierPath.fill(NSRect(x: 48, y: H - 166, width: W - 96, height: 3))

    // Logged alerts #01 and #02
    drawText("[已破损 #01]", x: 48, yTop: 194, font: fBody, col: color(52, 198, 96))
    drawText("一阵可怕的寒意顺着你的脊背蔓延……", x: 266, yTop: 194, font: fBody, col: color(75, 230, 125))

    drawText("[已破损 #02]", x: 48, yTop: 282, font: fBody, col: color(65, 228, 115))
    drawText("尖叫声在你周围回荡……", x: 266, yTop: 282, font: fBody, col: color(105, 255, 150))

    // Active scanning box
    color(14, 46, 24).setFill()
    NSBezierPath.fill(NSRect(x: 48, y: H - 515, width: W - 96, height: 142))
    color(65, 240, 125, 0.85).setStroke()
    let scanBox = NSBezierPath(rect: NSRect(x: 48, y: H - 515, width: W - 96, height: 142))
    scanBox.lineWidth = 3
    scanBox.stroke()

    drawText("[实时扫描 #03]  检测到地下强震源……", x: 74, yTop: 398, font: fBody, col: color(135, 255, 170))
    drawText("ANALYZING SUBTERRANEAN CAVITY  [||||||....]", x: 74, yTop: 458, font: fSub, col: color(85, 235, 135))

    // Bottom separator & telemetry footer
    color(40, 175, 85, 0.7).setFill()
    NSBezierPath.fill(NSRect(x: 48, y: 175, width: W - 96, height: 3))

    drawText("EBON_HARDNESS: >65%   |   BIO_SIGNALS: SCANNING...", x: 48, yTop: 618, font: fFooter, col: color(88, 245, 140))
    drawText(">> 警告：前方裂隙深度未知，停止向前照射 <<", x: 48, yTop: 676, font: fWarnCn, col: color(185, 255, 120))
}

// ---------------- STAGE 2: Glitch Transition Frame (Electric Violet-Green Tear!) ----------------
renderScreen(filename: "term_screen_s2_glitch.png") { cg in
    color(12, 8, 22).setFill()
    NSBezierPath.fill(NSRect(x: 0, y: 0, width: W, height: H))

    // Corrupted horizontal tear bands
    let bands: [(CGFloat, CGFloat, NSColor)] = [
        (40,  58, color(190, 75, 255, 0.55)),
        (135, 22, color(65, 255, 140, 0.45)),
        (210, 44, color(215, 110, 255, 0.70)),
        (330, 88, color(150, 45, 240, 0.65)),
        (450, 26, color(245, 235, 255, 0.80)),
        (520, 62, color(85, 255, 150, 0.40)),
        (640, 46, color(200, 65, 255, 0.72)),
    ]
    for (y, h, c) in bands {
        c.setFill()
        NSBezierPath.fill(NSRect(x: 0, y: CGFloat(H) - y - h, width: CGFloat(W), height: h))
    }
    // Offset glitched ghost text
    drawText("[已破损 #02]  尖叫声在你周围回荡……", x: 112, yTop: 268, font: fBody, col: color(90, 255, 150, 0.75))
    drawText("[实时告警 #03] 世界吞噬怪苏醒了！", x: 24, yTop: 392, font: fAlertBig, col: color(255, 175, 255, 0.95))
    drawText("世界吞噬怪苏醒了！", x: 356, yTop: 406, font: fAlertBig, col: color(95, 255, 180, 0.65))
    drawText("ERR_SIGNAL_OVERFLOW // BIO_SIGNALS: 72 72 72", x: 64, yTop: 618, font: fFooter, col: color(255, 210, 255))
}

// ---------------- STAGE 3: Eater of Worlds Has Awoken! (Official Terraria Purple Alert!) ----------------
renderScreen(filename: "term_screen_s3_awoke.png") { cg in
    // Dark corrupted violet-black phosphor background
    color(14, 7, 24).setFill()
    NSBezierPath.fill(NSRect(x: 0, y: 0, width: W, height: H))

    // Glowing corrupted purple outer frame
    color(202, 88, 255, 0.95).setStroke()
    let border = NSBezierPath(rect: NSRect(x: 24, y: 24, width: W - 48, height: H - 48))
    border.lineWidth = 5
    border.stroke()

    // Inverted purple critical header bar
    color(196, 72, 255).setFill()
    NSBezierPath.fill(NSRect(x: 24, y: H - 96, width: W - 48, height: 72))
    drawText("!! 异常危机 // 07号矿区监测终端", x: 44, yTop: 42, font: fHeader, col: color(14, 6, 22))
    drawText("CRITICAL [ERR-03]", x: 705, yTop: 46, font: fSub, col: color(14, 6, 22))

    // Previous 2 logged alerts (dimmed green above the purple emergency!)
    drawText("[已破损 #01]", x: 48, yTop: 132, font: fBody, col: color(44, 155, 82))
    drawText("一阵可怕的寒意顺着你的脊背蔓延……", x: 266, yTop: 132, font: fBody, col: color(56, 178, 98))

    drawText("[已破损 #02]", x: 48, yTop: 212, font: fBody, col: color(54, 176, 94))
    drawText("尖叫声在你周围回荡……", x: 266, yTop: 212, font: fBody, col: color(72, 206, 118))

    // HERO OFFICIAL TERRARIA PURPLE ALERT BOX!
    color(42, 12, 72).setFill()
    NSBezierPath.fill(NSRect(x: 42, y: H - 525, width: W - 84, height: 220))
    color(224, 115, 255).setStroke()
    let heroBox = NSBezierPath(rect: NSRect(x: 42, y: H - 525, width: W - 84, height: 220))
    heroBox.lineWidth = 5
    heroBox.stroke()

    drawText("[ 实时告警 #03 // BOSS AWAKENING ]", x: 72, yTop: 328, font: fSub, col: color(238, 150, 255))
    drawText("世界吞噬怪苏醒了！", x: 72, yTop: 392, font: makeFont("STHeitiSC-Medium", 66, fallbackBold: true), col: color(248, 212, 255))
    drawText("THE EATER OF WORLDS HAS AWOKEN!", x: 74, yTop: 474, font: fSub, col: color(214, 128, 255))

    // Bottom critical telemetry bar (72 segments!)
    color(192, 76, 255, 0.8).setFill()
    NSBezierPath.fill(NSRect(x: 48, y: 185, width: W - 96, height: 3))

    drawText("EBON_HARDNESS: >65%   |   BIO_SIGNALS: 72", x: 48, yTop: 610, font: makeFont("Menlo-Bold", 28, fallbackBold: true), col: color(255, 108, 148))
    drawText(">> 检测到 72 处独立生命体征高速逼近 // 立即撤离 <<", x: 48, yTop: 672, font: fWarnCn, col: color(246, 178, 255))
}
