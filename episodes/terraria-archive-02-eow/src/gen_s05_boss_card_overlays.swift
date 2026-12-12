#!/usr/bin/env swift
import Foundation
import AppKit
import CoreGraphics

let outDir = "/Users/huipukui/Desktop/All/github/ai-video/episodes/terraria-archive-02-eow/assets/props/boss_card"
try? FileManager.default.createDirectory(atPath: outDir, withIntermediateDirectories: true)

let W = 1920
let H = 1080

func makeCtx() -> CGContext {
    let cs = CGColorSpaceCreateDeviceRGB()
    let ctx = CGContext(
        data: nil, width: W, height: H, bitsPerComponent: 8, bytesPerRow: W * 4,
        space: cs, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue
    )!
    ctx.setAllowsAntialiasing(true)
    ctx.setShouldAntialias(true)
    return ctx
}

func savePNG(_ ctx: CGContext, path: String) {
    let img = ctx.makeImage()!
    let rep = NSBitmapImageRep(cgImage: img)
    let data = rep.representation(using: .png, properties: [:])!
    try! data.write(to: URL(fileURLWithPath: path))
    print("[SAVED] \(path)")
}

// Simple deterministic PRNG so grunge flecks & ink splatters are reproducible
struct SplitMix64 {
    var s: UInt64
    mutating func next() -> Double {
        s &+= 0x9e3779b97f4a7c15
        var z = s
        z = (z ^ (z >> 30)) &* 0xbf58476d1ce4e5b9
        z = (z ^ (z >> 27)) &* 0x94d049bb133111eb
        z = z ^ (z >> 31)
        return Double(z & 0xFFFFFFFF) / Double(0x100000000)
    }
}

func drawOutlinedText(
    _ ctx: CGContext, _ text: String, font: NSFont, x: CGFloat, y: CGFloat,
    fill: NSColor, stroke: NSColor, strokeWidth: CGFloat,
    shadowOffset: CGSize = .zero, shadowColor: NSColor = .black
) {
    NSGraphicsContext.saveGraphicsState()
    NSGraphicsContext.current = NSGraphicsContext(cgContext: ctx, flipped: false)

    if shadowOffset != .zero {
        let shadowAttrs: [NSAttributedString.Key: Any] = [
            .font: font,
            .foregroundColor: shadowColor,
            .strokeColor: shadowColor,
            .strokeWidth: -strokeWidth,
        ]
        NSAttributedString(string: text, attributes: shadowAttrs)
            .draw(at: NSPoint(x: x + shadowOffset.width, y: y + shadowOffset.height))
    }

    // Pass 1: thick outer stroke
    if strokeWidth > 0 {
        let sAttrs: [NSAttributedString.Key: Any] = [
            .font: font,
            .strokeColor: stroke,
            .strokeWidth: strokeWidth,
        ]
        NSAttributedString(string: text, attributes: sAttrs).draw(at: NSPoint(x: x, y: y))
    }

    // Pass 2: crisp inner fill
    let fAttrs: [NSAttributedString.Key: Any] = [
        .font: font,
        .foregroundColor: fill,
    ]
    NSAttributedString(string: text, attributes: fAttrs).draw(at: NSPoint(x: x, y: y))

    NSGraphicsContext.restoreGraphicsState()
}

// =========================================================================
// 1. s05_hazard_yellow_bg.png — Grungy Dave-the-Diver Hazard Yellow Poster BG
// =========================================================================
do {
    let ctx = makeCtx()
    let cs = CGColorSpaceCreateDeviceRGB()

    // Base radial gradient: bright industrial hazard yellow center -> deep warm ochre grunge edges
    let colors = [
        CGColor(red: 0.96, green: 0.78, blue: 0.14, alpha: 1.0),
        CGColor(red: 0.88, green: 0.67, blue: 0.09, alpha: 1.0),
        CGColor(red: 0.66, green: 0.45, blue: 0.05, alpha: 1.0),
    ] as CFArray
    let grad = CGGradient(colorsSpace: cs, colors: colors, locations: [0.0, 0.55, 1.0])!
    ctx.drawRadialGradient(
        grad,
        startCenter: CGPoint(x: 1120, y: 540), startRadius: 60,
        endCenter: CGPoint(x: 960, y: 540), endRadius: 1220,
        options: [.drawsBeforeStartLocation, .drawsAfterEndLocation]
    )

    // Subtle graphic manga burst speed-lines radiating behind the roaring 3D boss on right-center (1220, 540)
    var rng = SplitMix64(s: 5051)
    let cx: CGFloat = 1220
    let cy: CGFloat = 540
    for _ in 0..<110 {
        let ang = rng.next() * 2.0 * Double.pi
        let spread = 0.008 + rng.next() * 0.022
        let r0 = 260.0 + rng.next() * 220.0
        let r1 = 1500.0
        let alpha = 0.04 + rng.next() * 0.075
        let isLight = rng.next() > 0.65
        if isLight {
            ctx.setFillColor(red: 1.0, green: 0.94, blue: 0.55, alpha: alpha)
        } else {
            ctx.setFillColor(red: 0.25, green: 0.15, blue: 0.02, alpha: alpha)
        }
        ctx.beginPath()
        ctx.move(to: CGPoint(x: cx + cos(ang) * r0, y: cy + sin(ang) * r0))
        ctx.addLine(to: CGPoint(x: cx + cos(ang - spread) * r1, y: cy + sin(ang - spread) * r1))
        ctx.addLine(to: CGPoint(x: cx + cos(ang + spread) * r1, y: cy + sin(ang + spread) * r1))
        ctx.closePath()
        ctx.fillPath()
    }

    // Subtle comic halftone dot pattern around outer corners
    ctx.setFillColor(red: 0.12, green: 0.08, blue: 0.01, alpha: 0.11)
    let step = 18
    for gy in stride(from: 0, to: H, by: step) {
        for gx in stride(from: 0, to: W, by: step) {
            let dx = (Double(gx) - 1020.0) / 1000.0
            let dy = (Double(gy) - 540.0) / 620.0
            let dist = sqrt(dx * dx + dy * dy)
            if dist > 0.55 {
                let rad = min(4.8, (dist - 0.55) * 5.2)
                ctx.fillEllipse(in: CGRect(x: Double(gx) - rad, y: Double(gy) - rad, width: rad * 2, height: rad * 2))
            }
        }
    }

    // Distressed ink splatters & grunge specks (authentic print poster feel!)
    for _ in 0..<420 {
        let px = rng.next() * Double(W)
        let py = rng.next() * Double(H)
        let r = 1.0 + pow(rng.next(), 3.0) * 10.5
        let a = 0.08 + rng.next() * 0.26
        ctx.setFillColor(red: 0.06, green: 0.05, blue: 0.03, alpha: a)
        ctx.fillEllipse(in: CGRect(x: px - r, y: py - r, width: r * 2, height: r * 2))
    }

    // Subtle dark dramatic vignette around extreme border
    let vigColors = [
        CGColor(red: 0.0, green: 0.0, blue: 0.0, alpha: 0.0),
        CGColor(red: 0.05, green: 0.03, blue: 0.01, alpha: 0.42),
    ] as CFArray
    let vig = CGGradient(colorsSpace: cs, colors: vigColors, locations: [0.62, 1.0])!
    ctx.drawRadialGradient(
        vig,
        startCenter: CGPoint(x: 960, y: 540), startRadius: 100,
        endCenter: CGPoint(x: 960, y: 540), endRadius: 1180,
        options: [.drawsAfterEndLocation]
    )

    savePNG(ctx, path: "\(outDir)/s05_hazard_yellow_bg.png")
}

// =========================================================================
// 2. s05_boss_title_overlay.png — Transparent Foreground Hazard Bars + Typography
// =========================================================================
do {
    let ctx = makeCtx()
    ctx.clear(CGRect(x: 0, y: 0, width: W, height: H))

    var rng = SplitMix64(s: 5052)

    // Helper: draw tilted black & hazard-yellow caution stripe banner along top & bottom edges!
    func drawHazardStrip(yBase: CGFloat, stripH: CGFloat, angleDeg: CGFloat) {
        ctx.saveGState()
        ctx.translateBy(x: CGFloat(W) * 0.5, y: yBase)
        ctx.rotate(by: angleDeg * CGFloat.pi / 180.0)

        let totalW: CGFloat = 2400
        let rect = CGRect(x: -totalW / 2, y: -stripH / 2, width: totalW, height: stripH)

        // Solid dark outline border behind stripes
        ctx.setFillColor(red: 0.05, green: 0.04, blue: 0.03, alpha: 1.0)
        ctx.fill(rect.insetBy(dx: 0, dy: -6))

        // Clip to strip and paint bold alternating yellow & black diagonal stripes
        ctx.clip(to: rect)
        ctx.setFillColor(red: 0.94, green: 0.74, blue: 0.11, alpha: 1.0)
        ctx.fill(rect)

        ctx.setFillColor(red: 0.06, green: 0.05, blue: 0.04, alpha: 1.0)
        let stripeW: CGFloat = 58
        let slant: CGFloat = 65
        for sx in stride(from: -totalW / 2 - 120, to: totalW / 2 + 120, by: stripeW * 2) {
            ctx.beginPath()
            ctx.move(to: CGPoint(x: sx, y: -stripH / 2 - 4))
            ctx.addLine(to: CGPoint(x: sx + stripeW, y: -stripH / 2 - 4))
            ctx.addLine(to: CGPoint(x: sx + stripeW + slant, y: stripH / 2 + 4))
            ctx.addLine(to: CGPoint(x: sx + slant, y: stripH / 2 + 4))
            ctx.closePath()
            ctx.fillPath()
        }

        // Subtle grunge scratches over caution strip
        for _ in 0..<80 {
            let gx = CGFloat(rng.next()) * totalW - totalW / 2
            let gy = CGFloat(rng.next()) * stripH - stripH / 2
            let gr = CGFloat(1.5 + rng.next() * 4.5)
            ctx.setFillColor(red: 0.08, green: 0.06, blue: 0.02, alpha: 0.35)
            ctx.fillEllipse(in: CGRect(x: gx, y: gy, width: gr * 2, height: gr))
        }
        ctx.restoreGState()
    }

    // Slanted caution tape framing full top & bottom edges (classic Dave the Diver boss freeze frame!)
    drawHazardStrip(yBase: CGFloat(H) - 22, stripH: 68, angleDeg: 2.8)
    drawHazardStrip(yBase: 22, stripH: 68, angleDeg: 2.8)

    // Left Graphic Typography Block (slanted +6.2 deg upward-right like Dave the Diver / ref_04!)
    ctx.saveGState()
    ctx.translateBy(x: 82, y: 315)
    ctx.rotate(by: 6.2 * CGFloat.pi / 180.0)

    // (a) Top Black Distressed Tag Bar: "[!] 异常实体确认 // 07号矿井"
    let tagRect = CGRect(x: 4, y: 345, width: 575, height: 68)
    ctx.setFillColor(red: 0.06, green: 0.06, blue: 0.05, alpha: 0.96)
    ctx.fill(tagRect)
    // Crisp jagged ink specks along bar edges
    for _ in 0..<45 {
        let sx = tagRect.minX + CGFloat(rng.next()) * tagRect.width
        let sy = (rng.next() > 0.5 ? tagRect.maxY : tagRect.minY) + CGFloat(rng.next() * 8 - 4)
        let sr = CGFloat(2.0 + rng.next() * 4.0)
        ctx.fillEllipse(in: CGRect(x: sx, y: sy, width: sr, height: sr))
    }
    let tagFont = NSFont(name: "HiraginoSansGB-W6", size: 37) ?? NSFont.boldSystemFont(ofSize: 37)
    drawOutlinedText(
        ctx, "[!] 异常实体确认 // 07号矿井",
        font: tagFont, x: 32, y: 358,
        fill: NSColor(red: 0.98, green: 0.80, blue: 0.14, alpha: 1.0),
        stroke: .clear, strokeWidth: 0
    )

    // (b) Giant Ultra-Bold Boss Title: "世界吞噬怪"
    let titleFont = NSFont(name: "HiraginoSansGB-W6", size: 152) ?? NSFont.boldSystemFont(ofSize: 152)
    drawOutlinedText(
        ctx, "世界吞噬怪",
        font: titleFont, x: -4, y: 158,
        fill: NSColor(red: 0.99, green: 0.98, blue: 0.95, alpha: 1.0),
        stroke: NSColor(red: 0.04, green: 0.04, blue: 0.04, alpha: 1.0),
        strokeWidth: 16.0,
        shadowOffset: CGSize(width: 9, height: -9),
        shadowColor: NSColor(red: 0.03, green: 0.03, blue: 0.03, alpha: 0.96)
    )

    // (c) Bold Condensed English Subtitle: "EATER OF WORLDS"
    let subFont = NSFont(name: "HelveticaNeue-CondensedBlack", size: 84)
        ?? NSFont(name: "Impact", size: 84)
        ?? NSFont.boldSystemFont(ofSize: 80)
    drawOutlinedText(
        ctx, "EATER OF WORLDS",
        font: subFont, x: 18, y: 58,
        fill: NSColor(red: 0.99, green: 0.98, blue: 0.95, alpha: 1.0),
        stroke: NSColor(red: 0.04, green: 0.04, blue: 0.04, alpha: 1.0),
        strokeWidth: 13.0,
        shadowOffset: CGSize(width: 6, height: -6),
        shadowColor: NSColor(red: 0.03, green: 0.03, blue: 0.03, alpha: 0.96)
    )

    // (d) Dark Crimson Stamped Double-Border Warning Badge: "检测到 72 处独立生命体征"
    let badgeRect = CGRect(x: 24, y: -42, width: 515, height: 74)
    let badgePath = CGPath(roundedRect: badgeRect, cornerWidth: 9, cornerHeight: 9, transform: nil)
    // Hard black drop shadow under badge
    ctx.saveGState()
    ctx.translateBy(x: 5, y: -5)
    ctx.setFillColor(red: 0.04, green: 0.03, blue: 0.02, alpha: 0.85)
    ctx.addPath(badgePath)
    ctx.fillPath()
    ctx.restoreGState()

    // Crimson fill + outer/inner gold-cream stamp lines
    ctx.setFillColor(red: 0.56, green: 0.09, blue: 0.08, alpha: 0.97)
    ctx.addPath(badgePath)
    ctx.fillPath()

    ctx.setStrokeColor(red: 0.96, green: 0.79, blue: 0.18, alpha: 0.95)
    ctx.setLineWidth(3.5)
    let innerBadge = CGPath(roundedRect: badgeRect.insetBy(dx: 7, dy: 7), cornerWidth: 5, cornerHeight: 5, transform: nil)
    ctx.addPath(innerBadge)
    ctx.strokePath()

    ctx.setStrokeColor(red: 0.12, green: 0.03, blue: 0.03, alpha: 1.0)
    ctx.setLineWidth(4.5)
    ctx.addPath(badgePath)
    ctx.strokePath()

    let badgeFont = NSFont(name: "HiraginoSansGB-W6", size: 37) ?? NSFont.boldSystemFont(ofSize: 37)
    drawOutlinedText(
        ctx, "检测到 72 处独立生命体征",
        font: badgeFont, x: 52, y: -23,
        fill: NSColor(red: 0.99, green: 0.95, blue: 0.84, alpha: 1.0),
        stroke: NSColor(red: 0.14, green: 0.02, blue: 0.02, alpha: 0.9),
        strokeWidth: 4.0
    )

    ctx.restoreGState()

    savePNG(ctx, path: "\(outDir)/s05_boss_title_overlay.png")
}
