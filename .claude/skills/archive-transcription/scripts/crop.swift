// Увеличенный фрагмент страницы для перечитывания трудного места.
//
// Использование:
//   crop <page_NN.png> <выход.png> <x0> <y0> <x1> <y1> [--contrast 1.4] [--width 1600]
//
// Координаты — доли от 0 до 1 от ширины и высоты страницы, начало — левый верхний угол.
// Фрагмент увеличивается или уменьшается до ширины --width (не больше чем втрое).
// Берите широкие и невысокие фрагменты (одна-три строки): так буквы видны крупнее всего.
import Foundation
import CoreImage
import ImageIO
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
let contrast = option("--contrast", 1.4)
let targetWidth = option("--width", 1600)
guard args.count == 6, let x0 = Double(args[2]), let y0 = Double(args[3]),
      let x1 = Double(args[4]), let y1 = Double(args[5]), x1 > x0, y1 > y0 else {
    FileHandle.standardError.write("Использование: crop <страница.png> <выход.png> <x0> <y0> <x1> <y1> [--contrast 1.4] [--width 1600]\n".data(using: .utf8)!)
    exit(2)
}
guard let img = CIImage(contentsOf: URL(fileURLWithPath: args[0])) else { print("Не удалось открыть \(args[0])"); exit(1) }
let W = img.extent.width, H = img.extent.height
let rect = CGRect(x: CGFloat(x0) * W, y: (1 - CGFloat(y1)) * H,
                  width: CGFloat(x1 - x0) * W, height: CGFloat(y1 - y0) * H)
var out = img.cropped(to: rect)
out = out.transformed(by: CGAffineTransform(translationX: -out.extent.minX, y: -out.extent.minY))
if let f = CIFilter(name: "CIColorControls") {
    f.setValue(out, forKey: kCIInputImageKey)
    f.setValue(0.0, forKey: kCIInputSaturationKey)
    f.setValue(contrast, forKey: kCIInputContrastKey)
    out = f.outputImage ?? out
}
let scale = min(3.0, targetWidth / Double(out.extent.width))
if let f = CIFilter(name: "CILanczosScaleTransform") {
    f.setValue(out, forKey: kCIInputImageKey)
    f.setValue(scale, forKey: kCIInputScaleKey)
    f.setValue(1.0, forKey: kCIInputAspectRatioKey)
    out = f.outputImage ?? out
}
let ctx = CIContext()
guard let cg = ctx.createCGImage(out, from: out.extent),
      let dst = CGImageDestinationCreateWithURL(URL(fileURLWithPath: args[1]) as CFURL, UTType.png.identifier as CFString, 1, nil) else { exit(1) }
CGImageDestinationAddImage(dst, cg, nil)
CGImageDestinationFinalize(dst)
print("фрагмент \(Int(rect.width))x\(Int(rect.height)) → \(cg.width)x\(cg.height)")
