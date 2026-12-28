import AVFoundation
import AppKit

struct Job: Decodable {
  struct Cue: Decodable {
    let start, end: Double
    let text: String
  }
  let path: String
  let items: [Cue]
}
func fail(_ reason: String) -> Never {
  print(reason)
  exit(1)
}

func bubble(_ text: String, size: CGSize) -> Data {
  let scale = min(size.width / 960, size.height / 540)
  let width = min(size.width * 0.84, 790 * scale)
  let style = NSMutableParagraphStyle()
  style.alignment = .center
  let ink = NSColor(srgbRed: 0.07, green: 0.15, blue: 0.24, alpha: 1)
  var font: CGFloat = 45 * scale
  var string: NSAttributedString
  var bounds: CGRect
  repeat {
    string = NSAttributedString(
      string: text,
      attributes: [
        .font: NSFont.systemFont(ofSize: font, weight: .bold), .foregroundColor: ink,
        .paragraphStyle: style,
      ])
    bounds = string.boundingRect(
      with: CGSize(width: width - 56 * scale, height: 10000),
      options: [.usesLineFragmentOrigin, .usesFontLeading])
    font -= 2 * scale
  } while bounds.height > 120 * scale && font >= 20 * scale
  let w = ceil(min(width, max(180 * scale, bounds.width + 60 * scale)))
  let h = ceil(bounds.height + 72 * scale)
  guard h < size.height * 0.45,
    let rep = NSBitmapImageRep(
      bitmapDataPlanes: nil, pixelsWide: Int(w), pixelsHigh: Int(h), bitsPerSample: 8,
      samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB,
      bytesPerRow: 0, bitsPerPixel: 0)
  else { fail("Shorten the bubble text.") }
  NSGraphicsContext.saveGraphicsState()
  NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)
  NSColor.clear.setFill()
  NSRect(x: 0, y: 0, width: w, height: h).fill(using: .copy)
  for inset in [CGFloat(0), CGFloat(4 * scale)] {
    (inset == 0 ? ink : NSColor.white).setFill()
    let box = NSRect(
      x: inset, y: 26 * scale + inset, width: w - 2 * inset, height: h - 26 * scale - 2 * inset)
    NSBezierPath(roundedRect: box, xRadius: 26 * scale, yRadius: 26 * scale).fill()
    let tail = NSBezierPath()
    tail.move(to: NSPoint(x: w * 0.31 + inset, y: inset * 2.4))
    tail.line(to: NSPoint(x: w * 0.35 + inset, y: 35 * scale))
    tail.line(to: NSPoint(x: w * 0.35 + 43 * scale - inset * 2, y: 35 * scale))
    tail.close()
    tail.fill()
  }
  string.draw(
    with: NSRect(x: 25 * scale, y: 42 * scale, width: w - 50 * scale, height: h - 63 * scale),
    options: [.usesLineFragmentOrigin, .usesFontLeading])
  NSGraphicsContext.restoreGraphicsState()
  guard let data = rep.representation(using: .png, properties: [:]) else {
    fail("Cannot draw bubble.")
  }
  return data
}
func render() throws {
  let job = try JSONDecoder().decode(Job.self, from: FileHandle.standardInput.readDataToEndOfFile())
  let src = AVURLAsset(url: URL(fileURLWithPath: job.path))
  guard let track = src.tracks(withMediaType: .video).first else { fail("No video track found.") }
  let length = src.duration.seconds
  guard length.isFinite && length > 0 && job.items.allSatisfy({ $0.end <= length + 0.001 }) else {
    fail("A bubble ends beyond the video. Check duration with file 1 duration.")
  }
  let composition = AVMutableVideoComposition(propertiesOf: src)
  let size = composition.renderSize
  guard min(size.width, size.height) >= 200, max(size.width, size.height) <= 4096 else {
    fail("Use a video between 200 and 4096 pixels per side.")
  }
  let scratch = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
  try FileManager.default.createDirectory(
    at: scratch, withIntermediateDirectories: false, attributes: [.posixPermissions: 0o700])
  defer { try? FileManager.default.removeItem(at: scratch) }
  var args = [
    "-nostdin", "-v", "error", "-n", "-protocol_whitelist", "file", "-format_whitelist",
    "mov,mp4,m4a,3gp,3g2,mj2", "-i", job.path,
  ]
  var filters = [String]()
  var previous = "[0:v:0]"
  for (i, cue) in job.items.enumerated() {
    let image = scratch.appendingPathComponent("bubble-\(i).png")
    try bubble(cue.text, size: size).write(to: image)
    args += ["-f", "image2", "-c:v", "png", "-i", image.path]
    let next = "[v\(i)]"
    filters.append(
      previous + "[\(i+1):v]overlay=(W-w)/2:H*0.055:enable='gte(t,\(cue.start))*lt(t,\(cue.end))'"
        + next)
    previous = next
  }
  let home =
    ProcessInfo.processInfo.environment["HOME"].map { URL(fileURLWithPath: $0) }
    ?? FileManager.default.homeDirectoryForCurrentUser
  let dir = home.appendingPathComponent("Backstage")
  let url = dir.appendingPathComponent("Bubbles-" + UUID().uuidString.prefix(8) + ".mp4")
  let draft = scratch.appendingPathComponent("export.mp4")
  args += [
    "-filter_complex", filters.joined(separator: ";"), "-map", previous, "-map", "0:a?", "-c:v",
    "h264_videotoolbox", "-q:v", "70", "-pix_fmt", "yuv420p", "-c:a", "aac", "-movflags",
    "+faststart", draft.path,
  ]
  let encoder = Process()
  encoder.executableURL = URL(fileURLWithPath: CommandLine.arguments[0]).deletingLastPathComponent()
    .appendingPathComponent("bin/ffmpeg")
  encoder.arguments = args
  try encoder.run()
  encoder.waitUntilExit()
  guard encoder.terminationStatus == 0 else { throw CocoaError(.fileWriteUnknown) }
  let out = AVURLAsset(url: draft)
  guard abs(out.duration.seconds - length) < 0.2, !out.tracks(withMediaType: .video).isEmpty,
    src.tracks(withMediaType: .audio).isEmpty || !out.tracks(withMediaType: .audio).isEmpty
  else { throw CocoaError(.fileReadCorruptFile) }
  try FileManager.default.moveItem(at: draft, to: url)
  print(url.path)
}
do { try render() } catch {
  fail("Could not export this video. Check the format, timing and free disk space.")
}
