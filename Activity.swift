import Foundation

/// Only the bounded display fields are retained. The command itself goes to the worker.
struct ActivitySummary: Equatable {
  let tool: String
  let purpose: String

  private static let labels: [String: (String, String)] = [
    "web": ("Web search", "Find public sources"),
    "links": ("Help links", "Find official help pages"),
    "downloads": ("Mac downloads", "Verify publisher download pages"),
    "inspect": ("Page reader", "Read a public page without opening it"),
    "ardia": ("Ardia HTTP", "Read a public page in isolation"),
    "catalog": ("Help catalogue", "Refresh the local search index"),
    "release": ("GitHub release", "Check the asset link and checksum"),
    "pick": ("Article selection", "Resolve a choice in the link list"),
    "retry": ("Help search", "Refine an unresolved topic"),
    "peek": ("Local preview", "Check files without opening them"),
    "files": ("Filename search", "Locate files by name"),
    "find": ("Ripgrep", "Find matching lines in local files"),
    "json": ("JSON lookup", "Read a field from a local file"),
    "read": ("Text recognition", "Read text from an image or PDF"),
    "file": ("File details", "Check size, duration or contents"),
    "merge": ("Merge PDFs", "Combine pages into a new PDF"),
    "pages": ("Extract pages", "Save selected pages as a PDF"),
    "resize": ("Resize image", "Save a resized copy"),
    "clip": ("Trim video", "Export the selected time range"),
    "frame": ("Video frame", "Save a still image"),
    "audio": ("Extract audio", "Save the soundtrack separately"),
    "bubbles": ("Video captions", "Add timed speech bubbles"),
    "prefix": ("File copies", "Add a prefix to new copies"),
    "demo": ("Sample export", "Check video rendering"),
    "tools": ("Tool check", "Verify the bundled tools"),
    "docs": ("OpenAI docs", "Look up developer documentation"),
    "drive": ("Drive search", "Locate matching documents"),
    "mail": ("Mail lookup", "Read selected message fields"),
    "inbox": ("Inbox search", "Find matching messages"),
    "calendar": ("Calendar", "Check the schedule"),
  ]
  private static let publishers = [
    "youtube": "YouTube", "reddit": "Reddit", "gmail": "Gmail", "chrome": "Chrome",
    "android": "Android", "drive": "Drive", "apple": "Apple", "microsoft": "Microsoft",
    "github": "GitHub", "firefox": "Firefox",
  ]

  /// The optional bracketed purpose is display-only. Never show an argument or result
  /// as an explanation, including when the command is malformed.
  static func parse(_ input: String) -> (command: String, summary: ActivitySummary) {
    var command = input
    var label: String?
    if input.first == "[", let end = input.firstIndex(of: "]") {
      let tail = input[input.index(after: end)...]
      if tail.first == " " {
        let value = input.dropFirst()[..<end].trimmingCharacters(in: .whitespaces)
        if (1...52).contains(value.count),
          value.range(of: #"^[\p{L}\p{M}0-9 ’',&()–-]+$"#, options: .regularExpression) != nil
        {
          label = value
        }
        command = tail.trimmingCharacters(in: .whitespaces)
      }
    }
    let op = command.split(separator: " ", maxSplits: 1).first?.lowercased() ?? ""
    let key = ["rg", "grep", "ripgrep"].contains(op) ? "find" : op
    guard let (name, fallback) = labels[key] else {
      return (
        command, ActivitySummary(tool: "Unknown command", purpose: "Check the command format")
      )
    }
    var purpose = fallback
    if op == "links" {
      let names = command.dropFirst(op.count).split(separator: "|").compactMap { part in
        publishers[part.split(separator: " ").first?.lowercased() ?? ""]
      }
      if !names.isEmpty && names.count <= 4 {
        purpose = "Check " + names.joined(separator: " + ") + " help"
      }
    }
    return (command, ActivitySummary(tool: name, purpose: label ?? purpose))
  }
}

struct ActivityLog {
  enum Status { case running, done, attention, failed }

  struct Entry {
    let id: UUID
    let summary: ActivitySummary
    let started: Date
    var status: Status = .running
    var duration: TimeInterval?
  }

  private(set) var entries: [Entry] = []

  mutating func start(_ summary: ActivitySummary, now: Date = Date()) -> UUID {
    let entry = Entry(id: UUID(), summary: summary, started: now)
    entries.insert(entry, at: 0)
    entries = Array(entries.prefix(5))
    return entry.id
  }

  @discardableResult
  mutating func finish(_ id: UUID, status: Status, now: Date = Date()) -> Bool {
    guard let i = entries.firstIndex(where: { $0.id == id }), entries[i].status == .running else {
      return false
    }
    entries[i].status = status
    entries[i].duration = max(0, now.timeIntervalSince(entries[i].started))
    return true
  }

  mutating func clear() { entries.removeAll() }
}
