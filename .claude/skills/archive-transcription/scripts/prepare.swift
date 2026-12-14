// Подготовка скана к чтению: каждая страница → PNG в правильной ориентации,
// уменьшенный обзор и горизонтальные полосы с перекрытием.
//
// Использование:
//   prepare <файл: pdf|tif|tiff|jpg|jpeg|png|heic> <папка> [--dpi 300] [--strips 8] [--contrast 1.3] [--preview 900]
//
// На выходе для каждой страницы NN:
//   page_NN.png             — полная страница (для crop)
//   page_NN_preview.png     — обзор, длинная сторона --preview px (по умолчанию 900, как «превью 600–900 px» в SKILL.md)
//   page_NN_strip_KK.png    — полосы во всю ширину, ширина ≤ 1600 px, серые, с контрастом
import Foundation
import AppKit
import PDFKit
import ImageIO
import CoreImage
import UniformTypeIdentifiers

var args = Array(CommandLine.arguments.dropFirst())
func option(_ name: String, _ def: Double) -> Double {
    if let i = args.firstIndex(of: name), i + 1 < args.count {
        let v = Double(args[i + 1]) ?? def
        args.removeSubrange(i...(i + 1))
        return v
    }
    return def
}
let dpi = option("--dpi", 300)
let stripCount = Int(option("--strips", 8))
let contrast = option("--contrast", 1.3)
let previewSide = option("--preview", 900)
guard args.count == 2 else {
    FileHandle.standardError.write("Использование: prepare <файл> <папка> [--dpi 300] [--strips 8] [--contrast 1.3] [--preview 900]\n".data(using: .utf8)!)
    exit(2)
}
let input = URL(fileURLWithPath: args[0])
let outDir = URL(fileURLWithPath: args[1])
try? FileManager.default.createDirectory(at: outDir, withIntermediateDirectories: true)

// Страницы в правильной ориентации (EXIF-поворот применяется сразу к пикселям,
// чтобы у PNG на выходе не было тега ориентации и картинка не переворачивалась при показе).
func loadPages(_ url: URL) -> [CGImage] {
    if url.pathExtension.lowercased() == "pdf" {
        guard let doc = PDFDocument(url: url) else { return [] }
        return (0..<doc.pageCount).compactMap { i in
            guard let page = doc.page(at: i) else { return nil }
            let box = page.bounds(for: .mediaBox)
            let rotated = page.rotation % 180 != 0
            let s = CGFloat(dpi) / 72
            let w = Int((rotated ? box.height : box.width) * s), h = Int((rotated ? box.width : box.height) * s)
            guard let ctx = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: 0,
                                      space: CGColorSpaceCreateDeviceRGB(),
                                      bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue) else { return nil }
            ctx.setFillColor(NSColor.white.cgColor)
            ctx.fill(CGRect(x: 0, y: 0, width: w, height: h))
            ctx.scaleBy(x: s, y: s)
            NSGraphicsContext.saveGraphicsState()
            NSGraphicsContext.current = NSGraphicsContext(cgContext: ctx, flipped: false)
            page.draw(with: .mediaBox, to: ctx)
            NSGraphicsContext.restoreGraphicsState()
            return ctx.makeImage()
        }
    }
    guard let src = CGImageSourceCreateWithURL(url as CFURL, nil) else { return [] }
    return (0..<CGImageSourceGetCount(src)).compactMap { i in
        let props = CGImageSourceCopyPropertiesAtIndex(src, i, nil) as? [CFString: Any] ?? [:]
        let w = props[kCGImagePropertyPixelWidth] as? Int ?? 4000
        let h = props[kCGImagePropertyPixelHeight] as? Int ?? 4000
        let opts: [CFString: Any] = [
            kCGImageSourceCreateThumbnailFromImageAlways: true,
            kCGImageSourceCreateThumbnailWithTransform: true,
            kCGImageSourceThumbnailMaxPixelSize: max(w, h),
        ]
        return CGImageSourceCreateThumbnailAtIndex(src, i, opts as CFDictionary)
    }
}

let ci = CIContext()
func save(_ img: CGImage, _ name: String) {
    let url = outDir.appendingPathComponent(name)
    guard let dst = CGImageDestinationCreateWithURL(url as CFURL, UTType.png.identifier as CFString, 1, nil) else { return }
    CGImageDestinationAddImage(dst, img, nil)
    CGImageDestinationFinalize(dst)
}
func process(_ img: CGImage, crop: CGRect, maxWidth: CGFloat, gray: Bool) -> CGImage? {
    var c = CIImage(cgImage: img).cropped(to: crop)
    c = c.transformed(by: CGAffineTransform(translationX: -c.extent.minX, y: -c.extent.minY))
    if gray, let f = CIFilter(name: "CIColorControls") {
        f.setValue(c, forKey: kCIInputImageKey)
        f.setValue(0.0, forKey: kCIInputSaturationKey)
        f.setValue(contrast, forKey: kCIInputContrastKey)
        c = f.outputImage ?? c
    }
    let scale = min(1.0, maxWidth / c.extent.width)
    if scale < 1 { c = c.transformed(by: CGAffineTransform(scaleX: scale, y: scale)) }
    return ci.createCGImage(c, from: c.extent)
}

let pages = loadPages(input)
guard !pages.isEmpty else { print("Не удалось открыть \(input.path)"); exit(1) }
print("страниц: \(pages.count)")
for (i, page) in pages.enumerated() {
    let n = String(format: "%02d", i + 1)
    let W = CGFloat(page.width), H = CGFloat(page.height)
    save(page, "page_\(n).png")
    let pv = CGFloat(previewSide) / max(W, H)
    if let p = process(page, crop: CGRect(x: 0, y: 0, width: W, height: H), maxWidth: W * min(1, pv), gray: false) {
        save(p, "page_\(n)_preview.png")
    }
    // Полосы сверху вниз с перекрытием 15 %, чтобы строка на границе целиком попала хотя бы в одну.
    let k = max(1, stripCount)
    let step = H / CGFloat(k)
    let overlap = step * 0.15
    for j in 0..<k {
        let top = max(0, CGFloat(j) * step - overlap)
        let bottom = min(H, CGFloat(j + 1) * step + overlap)
        // В CoreImage начало координат внизу, поэтому y считаем от нижнего края.
        let rect = CGRect(x: 0, y: H - bottom, width: W, height: bottom - top)
        if let s = process(page, crop: rect, maxWidth: 1600, gray: true) {
            save(s, "page_\(n)_strip_\(String(format: "%02d", j + 1)).png")
        }
    }
    print("page_\(n): \(Int(W))x\(Int(H)), полос: \(k)")
}
