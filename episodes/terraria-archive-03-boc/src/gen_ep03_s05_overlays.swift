import Foundation
import AppKit
import CoreGraphics

let scriptDir = URL(fileURLWithPath: #file).deletingLastPathComponent()
let epDir = scriptDir.deletingLastPathComponent()
let outDir = epDir.appendingPathComponent("assets/textures/ep03_ui")
try FileManager.default.createDirectory(at: outDir, withIntermediateDirectories: true)

func savePNG(_ image: NSImage, to url: URL) throws {
    guard let tiff = image.tiffRepresentation,
          let rep = NSBitmapImageRep(data: tiff),
          let png = rep.representation(using: .png, properties: [:]) else {
        throw NSError(domain: "PNG", code: 1)
    }
    try png.write(to: url)
    print("[SAVED]", url.path)
}

func makeFont(_ names: [String], size: CGFloat, weight: NSFont.Weight = .bold) -> NSFont {
    for n in names {
        if let f = NSFont(name: n, size: size) { return f }
    }
    return NSFont.systemFont(ofSize: size, weight: weight)
}

let cnBold = ["PingFangSC-Semibold", "PingFangSC-Medium", "Heiti SC"]
let cnHeavy = ["PingFangSC-Semibold", "STHeitiSC-Medium", "PingFangSC-Regular"]
let monoBold = ["Menlo-Bold", "CourierNewPS-BoldMT", "Monaco"]

// 1) S05c Transparent Surface Alert HUD (1920x1080)
do {
    let w: CGFloat = 1920, h: CGFloat = 1080
    let img = NSImage(size: NSSize(width: w, height: h))
    img.lockFocus()
    NSColor.clear.setFill()
    NSRect(x: 0, y: 0, width: w, height: h).fill()

    // Top-left subtle recorder badge
    let tlBox = NSRect(x: 56, y: h - 124, width: 560, height: 68)
    NSColor(calibratedRed: 0.04, green: 0.05, blue: 0.06, alpha: 0.68).setFill()
    NSBezierPath(roundedRect: tlBox, xRadius: 4, yRadius: 4).fill()
    NSColor(calibratedRed: 0.55, green: 0.72, blue: 0.65, alpha: 0.55).setStroke()
    let tlBorder = NSBezierPath(roundedRect: tlBox, xRadius: 4, yRadius: 4)
    tlBorder.lineWidth = 2.0
    tlBorder.stroke()

    let tlMain: [NSAttributedString.Key: Any] = [
        .font: makeFont(cnBold, size: 24),
        .foregroundColor: NSColor(calibratedRed: 0.88, green: 0.96, blue: 0.92, alpha: 0.96)
    ]
    let tlSub: [NSAttributedString.Key: Any] = [
        .font: makeFont(monoBold, size: 17),
        .foregroundColor: NSColor(calibratedRed: 0.62, green: 0.80, blue: 0.72, alpha: 0.88)
    ]
    NSString(string: "● REC  CONTAIN-03 // 异常封控组").draw(at: NSPoint(x: 74, y: h - 90), withAttributes: tlMain)
    NSString(string: "SECTOR-0516 // DEPTH: 0.0m SURFACE").draw(at: NSPoint(x: 76, y: h - 116), withAttributes: tlSub)

    // Top-right Cold-Red Contamination Alert Box (super crisp for mobile 40% brightness!)
    let trBox = NSRect(x: w - 820, y: h - 178, width: 764, height: 122)
    NSColor(calibratedRed: 0.14, green: 0.015, blue: 0.018, alpha: 0.86).setFill()
    NSBezierPath(roundedRect: trBox, xRadius: 6, yRadius: 6).fill()
    NSColor(calibratedRed: 1.0, green: 0.18, blue: 0.14, alpha: 0.98).setStroke()
    let trBorder = NSBezierPath(roundedRect: trBox, xRadius: 6, yRadius: 6)
    trBorder.lineWidth = 4.0
    trBorder.stroke()

    // Left red bar accent
    NSColor(calibratedRed: 1.0, green: 0.16, blue: 0.12, alpha: 1.0).setFill()
    NSRect(x: trBox.minX, y: trBox.minY, width: 14, height: trBox.height).fill()

    let trTag: [NSAttributedString.Key: Any] = [
        .font: makeFont(monoBold, size: 22),
        .foregroundColor: NSColor(calibratedRed: 1.0, green: 0.45, blue: 0.36, alpha: 1.0)
    ]
    let trMain: [NSAttributedString.Key: Any] = [
        .font: makeFont(cnHeavy, size: 42),
        .foregroundColor: NSColor(calibratedRed: 1.0, green: 0.24, blue: 0.18, alpha: 1.0)
    ]
    NSString(string: "[!] BIO-CONTAINMENT BREACH // 封控失效警报").draw(at: NSPoint(x: trBox.minX + 34, y: trBox.maxY - 38), withAttributes: trTag)
    NSString(string: "地表异常源：0 → 1（正在蔓延）").draw(at: NSPoint(x: trBox.minX + 32, y: trBox.minY + 18), withAttributes: trMain)

    img.unlockFocus()
    try savePNG(img, to: outDir.appendingPathComponent("ep03_s05_surface_alert_hud.png"))
}

// 2) S05d Final Dossier Black Card (1920x1080, 3.0s steady hold)
do {
    let w: CGFloat = 1920, h: CGFloat = 1080
    let img = NSImage(size: NSSize(width: w, height: h))
    img.lockFocus()
    NSColor(calibratedRed: 0.008, green: 0.009, blue: 0.011, alpha: 1.0).setFill()
    NSRect(x: 0, y: 0, width: w, height: h).fill()

    // Subtle thin dark crimson divider line
    NSColor(calibratedRed: 0.62, green: 0.10, blue: 0.08, alpha: 0.85).setFill()
    NSRect(x: 160, y: 315, width: w - 320, height: 3).fill()

    let pCenter = NSMutableParagraphStyle()
    pCenter.alignment = .center

    let stampAttrs: [NSAttributedString.Key: Any] = [
        .font: makeFont(monoBold, size: 26),
        .foregroundColor: NSColor(calibratedRed: 0.72, green: 0.22, blue: 0.18, alpha: 0.95),
        .paragraphStyle: pCenter
    ]
    NSString(string: "ARCHIVE #03 // SECTOR-0516 // 1998-07-16 01:43:09 // SIGNAL TERMINATED")
        .draw(in: NSRect(x: 80, y: 342, width: w - 160, height: 42), withAttributes: stampAttrs)

    // Main single-line archive sentence (crisp white + bold crimson tag)
    let full = NSMutableAttributedString()
    full.append(NSAttributedString(string: "【卷宗 #03 封存】", attributes: [
        .font: makeFont(cnHeavy, size: 46),
        .foregroundColor: NSColor(calibratedRed: 0.98, green: 0.24, blue: 0.18, alpha: 1.0),
        .paragraphStyle: pCenter
    ]))
    full.append(NSAttributedString(string: "封控失效・样本带出地表｜SECTOR-0516 确认双生态蔓延", attributes: [
        .font: makeFont(cnBold, size: 44),
        .foregroundColor: NSColor(calibratedRed: 0.94, green: 0.94, blue: 0.93, alpha: 0.98),
        .paragraphStyle: pCenter
    ]))
    full.draw(in: NSRect(x: 60, y: 218, width: w - 120, height: 78))

    // Bottom compliance line
    let subAttrs: [NSAttributedString.Key: Any] = [
        .font: makeFont(cnBold, size: 20),
        .foregroundColor: NSColor(calibratedRed: 0.45, green: 0.46, blue: 0.48, alpha: 0.85),
        .paragraphStyle: pCenter
    ]
    NSString(string: "※ 基于《泰拉瑞亚》世界观虚构创作 ｜ 泰拉瑞亚现实异常档案 #03")
        .draw(in: NSRect(x: 80, y: 58, width: w - 160, height: 34), withAttributes: subAttrs)

    img.unlockFocus()
    try savePNG(img, to: outDir.appendingPathComponent("ep03_s05_dossier_ending_card.png"))
}
