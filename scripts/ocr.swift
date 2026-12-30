// Reads page pictures with the Mac's built-in text recognition. Usage: ocr out.json img1.png img2.png ...
import Foundation
import Vision
import AppKit
var out: [String: String] = [:]
for p in CommandLine.arguments.dropFirst(2) {
    guard let img = NSImage(contentsOfFile: p), let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { out[p] = ""; continue }
    let r = VNRecognizeTextRequest(); r.recognitionLevel = .accurate; r.usesLanguageCorrection = true; r.recognitionLanguages = ["en-US"]
    try? VNImageRequestHandler(cgImage: cg).perform([r])
    out[p] = (r.results ?? []).compactMap { $0.topCandidates(1).first?.string }.joined(separator: "\n")
}
try! JSONSerialization.data(withJSONObject: out).write(to: URL(fileURLWithPath: CommandLine.arguments[1]))
