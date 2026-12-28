import Foundation
import ImageIO
import PDFKit
import Vision

func fail(_ reason: String) -> Never {
  print(reason)
  exit(1)
}

func recognise(_ image: CGImage) throws -> String {
  let request = VNRecognizeTextRequest()
  request.recognitionLevel = .accurate
  request.usesLanguageCorrection = true
  try VNImageRequestHandler(cgImage: image).perform([request])
  return request.results?.compactMap { $0.topCandidates(1).first?.string }
    .joined(separator: "\n") ?? ""
}

if CommandLine.arguments.dropFirst().first == "--version" {
  print("ReadText 1.0 · Apple Vision + PDFKit")
  exit(0)
}
guard CommandLine.arguments.count == 3, let number = Int(CommandLine.arguments[2]), number > 0
else { fail("Specify a positive page number.") }
let url = URL(fileURLWithPath: CommandLine.arguments[1])
do {
  let text: String
  if url.pathExtension.lowercased() == "pdf" {
    guard let doc = PDFDocument(url: url), !doc.isLocked, doc.allowsCopying,
      let page = doc.page(at: number - 1)
    else {
      fail("Check the PDF, its permissions and the requested page.")
    }
    if let native = page.string, !native.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
      text = native
    } else {
      let thumbnail = page.thumbnail(of: CGSize(width: 2200, height: 2200), for: .cropBox)
      guard let image = thumbnail.cgImage(forProposedRect: nil, context: nil, hints: nil)
      else { fail("Cannot read this page.") }
      text = try recognise(image)
    }
  } else {
    let options =
      [
        kCGImageSourceCreateThumbnailFromImageAlways: true,
        kCGImageSourceCreateThumbnailWithTransform: true,
        kCGImageSourceThumbnailMaxPixelSize: 3500,
      ] as CFDictionary
    guard number == 1, let src = CGImageSourceCreateWithURL(url as CFURL, nil),
      let image = CGImageSourceCreateThumbnailAtIndex(src, 0, options)
    else {
      fail("Use page 1 for a readable image.")
    }
    text = try recognise(image)
  }
  if text.isEmpty { fail("No readable text on this page.") }
  print(text)
} catch { fail("Text recognition failed. Try a sharper image.") }
