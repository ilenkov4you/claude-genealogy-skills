// Распознаёт PDF или папку с изображениями через macOS Vision и дописывает текст в файл.
// Каждый кадр начинается строкой "=== frame N" (для папки — "=== frame N  имя_файла").
// Кадр пишется в файл целиком сразу после распознавания, поэтому обрыв теряет не больше одного кадра.
//
//   ocr <файл.pdf|папка> <выход.txt> [--from N] [--to N] [--lang de-DE,ru-RU] [--size 2000] [--force-ocr]
//   ocr --count <файл.pdf|папка>
//   ocr <файл.pdf> --render <кадр.png> --from N [--size 3000]   — кадр N картинкой, чтобы проверить находку глазами
//
// Если у страницы PDF есть текстовый слой (от 100 знаков), берётся он, без распознавания:
// так быстрее и точнее. --force-ocr распознаёт всё заново.
import PDFKit
import Vision
import AppKit

var args = Array(CommandLine.arguments.dropFirst())
func opt(_ name: String) -> String? {
    guard let i = args.firstIndex(of: name), i + 1 < args.count else { return nil }
    let v = args[i + 1]; args.removeSubrange(i...i + 1); return v
}
func flag(_ name: String) -> Bool {
    guard let i = args.firstIndex(of: name) else { return false }
    args.remove(at: i); return true
}
let countOnly = flag("--count")
let renderOut = opt("--render")
let forceOCR = flag("--force-ocr")
let from = Int(opt("--from") ?? "1") ?? 1
let toArg = opt("--to").flatMap { Int($0) }
let langs = (opt("--lang") ?? "de-DE").split(separator: ",").map(String.init)
let size = CGFloat(Double(opt("--size") ?? "2000") ?? 2000)
guard let input = args.first else {
    FileHandle.standardError.write("usage: ocr <pdf|dir> <out.txt> [--from N] [--to N] [--lang de-DE,ru-RU] [--size 2000] [--force-ocr] | ocr --count <pdf|dir>\n".data(using: .utf8)!)
    exit(2)
}

var isDir: ObjCBool = false
FileManager.default.fileExists(atPath: input, isDirectory: &isDir)
let imageExt: Set<String> = ["jpg", "jpeg", "png", "tif", "tiff", "heic", "bmp", "gif"]
var images: [String] = []
var pdf: PDFDocument? = nil
if isDir.boolValue {
    images = ((try? FileManager.default.contentsOfDirectory(atPath: input)) ?? [])
        .filter { imageExt.contains(($0 as NSString).pathExtension.lowercased()) }
        .sorted { $0.localizedStandardCompare($1) == .orderedAscending }
} else if input.lowercased().hasSuffix(".pdf") {
    pdf = PDFDocument(url: URL(fileURLWithPath: input))
} else {
    images = [(input as NSString).lastPathComponent]
}
let total = pdf?.pageCount ?? images.count
if countOnly { print(total); exit(0) }
if let png = renderOut {
    guard let page = pdf?.page(at: from - 1), let cg = render(page),
          let data = NSBitmapImageRep(cgImage: cg).representation(using: .png, properties: [:]) else { exit(1) }
    try? data.write(to: URL(fileURLWithPath: png))
    exit(0)
}
guard args.count >= 2 else { FileHandle.standardError.write("нет выходного файла\n".data(using: .utf8)!); exit(2) }
let outPath = args[1]
if !FileManager.default.fileExists(atPath: outPath) { FileManager.default.createFile(atPath: outPath, contents: nil) }
guard let out = FileHandle(forWritingAtPath: outPath) else { exit(1) }
out.seekToEndOfFile()

func render(_ page: PDFPage) -> CGImage? {
    let b = page.bounds(for: .mediaBox)
    let scale = size / max(b.width, b.height)
    let w = Int(b.width * scale), h = Int(b.height * scale)
    guard let ctx = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: 0,
                              space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGImageAlphaInfo.none.rawValue) else { return nil }
    ctx.setFillColor(gray: 1, alpha: 1); ctx.fill(CGRect(x: 0, y: 0, width: w, height: h))
    ctx.scaleBy(x: scale, y: scale)
    page.draw(with: .mediaBox, to: ctx)
    return ctx.makeImage()
}
func recognize(_ cg: CGImage) -> String {
    let req = VNRecognizeTextRequest()
    req.recognitionLevel = .accurate
    req.recognitionLanguages = langs
    req.usesLanguageCorrection = false
    try? VNImageRequestHandler(cgImage: cg).perform([req])
    return (req.results ?? []).compactMap { $0.topCandidates(1).first?.string }.joined(separator: "\n")
}

let last = min(toArg ?? total, total)
if from <= last {
    for n in from...last {
        autoreleasepool {
            var header = "=== frame \(n)"
            var text = ""
            if let doc = pdf, let page = doc.page(at: n - 1) {
                let layer = page.string ?? ""
                if !forceOCR && layer.trimmingCharacters(in: .whitespacesAndNewlines).count >= 100 {
                    text = layer
                } else if let cg = render(page) {
                    text = recognize(cg)
                }
            } else if !images.isEmpty {
                let name = images[n - 1]
                header += "  \(name)"
                let path = isDir.boolValue ? (input as NSString).appendingPathComponent(name) : input
                if let img = NSImage(contentsOfFile: path),
                   let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) {
                    text = recognize(cg)
                }
            }
            out.write((header + "\n" + text + "\n").data(using: .utf8)!)
        }
    }
}
out.closeFile()
