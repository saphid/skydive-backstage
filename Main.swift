import Carbon.HIToolbox
import Cocoa

let mint = NSColor(srgbRed: 0.41, green: 0.90, blue: 0.78, alpha: 1)
let fog = NSColor(srgbRed: 0.70, green: 0.76, blue: 0.83, alpha: 1)
let ink = NSColor(srgbRed: 0.055, green: 0.09, blue: 0.14, alpha: 1)
let commands = """
  TRY IT    /    type demo for a six-second video, tools to check the install
  read 1 | ~/Downloads/scan.pdf    ·    or use a photo
  resize 1200 jpeg | ~/Downloads/image.png
  pages 1-3,5 | ~/Downloads/full.pdf
  merge 2 | ~/Downloads/a.pdf | ~/Downloads/b.pdf
  find exact phrase | ~/Documents/Notes
  json orders.0.total | ~/Downloads/data.json
  clip 2-8 | ~/Movies/clip.mp4
  frame 1.5 | ~/Movies/clip.mp4
  audio | ~/Movies/clip.mp4

  SEARCH     /     public queries only
  downloads OBS Studio | HandBrake
  inspect https://www.videolan.org/vlc/
  catalog youtube settings    ·    index public help titles
  ardia https://www.videolan.org/vlc/    ·    optional HTTP reader
  pick 1 2    ·    select row 1, article 2
  retry 1 Gmail schedule email    ·    refine just row 1
  Right-click the menu icon to opt into Firecrawl or Ardia.
  links Gmail schedule emails | Reddit change username
  web search terms   ·   web Gmail help filters
  peek ~/Movies/Project    ·    one file or up to six
  release owner/repo | .zip    ·    public GitHub release

  OPTIONAL EXECUTOR    /    requires your own connection
  docs OpenAI topic
  inbox Gmail query     ·     drive search terms
  calendar today     ·     calendar 2026-12-30

  LATEST MATCH    /    count fields before submitting
  mail 2 subject,date | from:example.org
  Fields   subject, date, from, booking, invoice, amount

  LOCAL FILE    /    full path, no quotation marks
  file 2 lines,unique | ~/Downloads/events.txt
  Fields   lines, words, unique, bytes, width, height, duration

  NEW COPIES    /    prefix, file count, folder
  prefix trip- | 4 | ~/Backstage/Picks

  VIDEO    /    bubble count, clip, timed captions
  bubbles 2 | ~/Movies/clip.mp4 | 0-2 Hi | 2-5 Go!
  Exports and copied files go to ~/Backstage.
  """
class Palette: NSPanel {
  override var canBecomeKey: Bool { true }
  override func cancelOperation(_ sender: Any?) { orderOut(nil) }
}
struct LinkChoice: Codable {
  let title: String
  let url: String
}
struct LinkSlot: Codable {
  let publisher, topic, status: String
  let selected, source: String?
  let trace: [String]
  let choices: [LinkChoice]
}
struct Followup: Encodable {
  let command: String
  let slots: [LinkSlot]
}
struct Result: Decodable {
  var title: String
  var text: String
  var ok: Bool
  var slots: [LinkSlot]?
  var linkLines: String?
}
final class Controller: NSObject, NSApplicationDelegate, NSTextFieldDelegate, NSWindowDelegate {
  let panel = Palette(
    contentRect: NSRect(x: 0, y: 0, width: 610, height: 166), styleMask: [.borderless],
    backing: .buffered, defer: false)
  let root = NSView()
  let input = NSTextField()
  let title = NSTextField(labelWithString: "")
  let hint = NSTextField(labelWithString: "")
  let result = NSTextView()
  let scroll = NSScrollView()
  let arrow = NSButton()
  let hideRun = NSButton()
  let copyResult = NSButton()
  let copyLines = NSButton()
  let help = NSButton()
  var tray: NSStatusItem!
  var keyRef: EventHotKeyRef?
  var busy = false
  var helping = false
  var unread = false
  var latest: Result?
  var pending: [LinkSlot]?
  let optionalTools = [
    ("Firecrawl", "Use Firecrawl Cloud for public search misses"),
    ("Ardia", "Use Ardia HTTP to retry unreadable public pages")
  ]

  @objc func changeTool(_ sender: NSMenuItem) {
    guard let key = sender.representedObject as? String else { return }
    UserDefaults.standard.set(sender.state != .on, forKey: key)
  }
  var oldApp: NSRunningApplication?
  var registered = false
  func label(_ text: String, _ font: NSFont, _ color: NSColor) -> NSTextField {
    let l = NSTextField(labelWithString: text)
    l.font = font
    l.textColor = color
    return l
  }
  func button(_ b: NSButton, _ caption: String, _ action: Selector, _ icon: String? = nil) {
    b.title = caption
    b.target = self
    b.action = action
    b.isBordered = false
    b.font = .systemFont(ofSize: 13, weight: .medium)
    b.contentTintColor = fog
    if let icon = icon {
      b.image = NSImage(systemSymbolName: icon, accessibilityDescription: caption)
      b.imagePosition = .imageOnly
    }
    b.setAccessibilityLabel(caption)
    b.toolTip = caption
  }
  func place(_ v: NSView, _ x: Int, _ y: Int, _ w: Int, _ h: Int) {
    v.frame = NSRect(x: x, y: Int(root.frame.height) - y - h, width: w, height: h)
    v.autoresizingMask = [.minYMargin]
    root.addSubview(v)
  }
  func applicationDidFinishLaunching(_ n: Notification) {
    tray = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
    tray.button?.target = self
    for (key, _) in optionalTools where CommandLine.arguments.contains("--enable-" + key.lowercased()) {
      UserDefaults.standard.register(defaults: [key: true])
    }
    tray.button?.action = #selector(trayClick)
    tray.button?.sendAction(on: [.leftMouseUp, .rightMouseUp])
    tray.button?.toolTip = "Backstage   ⌃⌥B"
    panel.title = "Backstage"
    panel.isOpaque = false
    panel.backgroundColor = .clear
    panel.hasShadow = true
    panel.level = .floating
    panel.hidesOnDeactivate = false
    panel.isMovableByWindowBackground = true
    panel.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .ignoresCycle]
    panel.isReleasedWhenClosed = false
    panel.delegate = self
    panel.appearance = NSAppearance(named: .darkAqua)
    root.frame = panel.contentView!.bounds
    panel.contentView = root
    root.wantsLayer = true
    root.layer!.cornerRadius = 20
    root.layer!.backgroundColor = ink.cgColor
    root.layer!.borderWidth = 1
    root.layer!.borderColor = NSColor.white.withAlphaComponent(0.19).cgColor
    let logo = NSImageView()
    logo.image = NSImage(systemSymbolName: "rectangle.stack.fill", accessibilityDescription: nil)
    logo.symbolConfiguration = NSImage.SymbolConfiguration(pointSize: 17, weight: .semibold)
    logo.contentTintColor = mint
    place(logo, 20, 17, 24, 24)
    place(label("Backstage", .systemFont(ofSize: 16, weight: .semibold), .white), 51, 18, 106, 24)
    button(help, "Commands", #selector(toggleHelp))
    place(help, 462, 14, 91, 28)
    let close = NSButton()
    button(close, "Hide", #selector(hide), "xmark")
    place(close, 562, 15, 26, 26)
    let field = NSView()
    field.wantsLayer = true
    field.layer!.cornerRadius = 11
    field.layer!.backgroundColor = NSColor.white.withAlphaComponent(0.075).cgColor
    field.layer!.borderColor = mint.withAlphaComponent(0.52).cgColor
    field.layer!.borderWidth = 1
    place(field, 18, 54, 574, 50)
    input.focusRingType = .none
    input.isBordered = false
    input.drawsBackground = false
    input.font = .systemFont(ofSize: 17)
    input.textColor = .white
    input.delegate = self
    input.usesSingleLineMode = true
    input.lineBreakMode = .byClipping
    input.cell?.isScrollable = true
    input.placeholderString = "Try links Reddit change username, or type help"
    input.target = self
    input.action = #selector(run)
    input.setAccessibilityLabel("Command")
    place(input, 31, 68, 501, 26)
    button(arrow, "Run", #selector(run), "return")
    arrow.contentTintColor = ink
    arrow.wantsLayer = true
    arrow.layer!.backgroundColor = mint.cgColor
    arrow.layer!.cornerRadius = 7
    place(arrow, 542, 63, 40, 32)
    hint.font = .systemFont(ofSize: 12.5)
    hint.textColor = fog
    place(hint, 20, 121, 419, 27)
    button(hideRun, "Run & hide   ⌘↩", #selector(background))
    hideRun.contentTintColor = mint
    place(hideRun, 450, 117, 140, 30)
    button(copyResult, "Copy & hide   ⇧⌘C", #selector(copyAndHide))
    copyResult.contentTintColor = mint
    place(copyResult, 430, 117, 160, 30)
    button(copyLines, "Copy link lines   ⇧⌘L", #selector(copyLinkLines))
    copyLines.contentTintColor = mint
    place(copyLines, 421, 160, 168, 28)
    title.font = .systemFont(ofSize: 14, weight: .semibold)
    place(title, 20, 164, 490, 23)
    result.isEditable = false
    result.isSelectable = true
    result.drawsBackground = false
    result.textContainerInset = NSSize(width: 0, height: 1)
    result.textContainer?.lineFragmentPadding = 0
    result.textContainer?.widthTracksTextView = true
    result.isVerticallyResizable = true
    result.autoresizingMask = [.width]
    result.font = .systemFont(ofSize: 14)
    result.textColor = .white
    result.setAccessibilityLabel("Result")
    scroll.hasVerticalScroller = true
    scroll.drawsBackground = false
    scroll.documentView = result
    place(scroll, 20, 194, 570, 180)
    let menu = NSMenu()
    let appItem = NSMenuItem()
    menu.addItem(appItem)
    appItem.submenu = NSMenu()
    appItem.submenu?.addItem(
      withTitle: "Quit Backstage", action: #selector(NSApplication.terminate(_:)),
      keyEquivalent: "q")
    let edit = NSMenuItem()
    menu.addItem(edit)
    let editMenu = NSMenu(title: "Edit")
    edit.submenu = editMenu
    for (label, action, key) in [
      ("Cut", "cut:", "x"), ("Copy", "copy:", "c"), ("Paste", "paste:", "v"),
      ("Select All", "selectAll:", "a"), ("Undo", "undo:", "z"),
    ] {
      editMenu.addItem(withTitle: label, action: NSSelectorFromString(action), keyEquivalent: key)
    }
    NSApp.mainMenu = menu
    NSEvent.addLocalMonitorForEvents(matching: .keyDown) { [weak self] e in
      guard let self = self, self.panel.isKeyWindow else { return e }
      if e.keyCode == UInt16(kVK_ANSI_L)
        && e.modifierFlags.intersection([.command, .shift, .control, .option]) == [.command, .shift]
        && !self.copyLines.isHidden {
        self.copyLinkLines()
        return nil
      }
      if e.keyCode == 8
        && e.modifierFlags.intersection([.command, .shift, .control, .option]) == [
          .command, .shift,
        ] && !self.copyResult.isHidden
      {
        self.copyAndHide()
        return nil
      }
      if e.keyCode == 53 {
        self.hide()
        return nil
      }
      if e.keyCode == 36 && e.modifierFlags.contains(.command) {
        self.background()
        return nil
      }
      return e
    }
    var type = EventTypeSpec(
      eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyPressed))
    InstallEventHandler(
      GetApplicationEventTarget(),
      { _, _, _ in
        DispatchQueue.main.async { controller.toggle() }
        return noErr
      }, 1, &type, nil, nil)
    registered =
      RegisterEventHotKey(
        UInt32(kVK_ANSI_B), UInt32(controlKey | optionKey),
        EventHotKeyID(signature: 0x426b_5374, id: 1), GetApplicationEventTarget(), 0, &keyRef)
      == noErr
    place(
      label(registered ? "⌃ ⌥ B" : "Menu bar only", .systemFont(ofSize: 12, weight: .medium), fog),
      150, 21, 110, 19)
    render()
    if !CommandLine.arguments.contains("--quiet") { show() }
  }
  func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool
  {
    show()
    return true
  }
  @objc func trayClick() {
    if NSApp.currentEvent?.type == .rightMouseUp {
      let m = NSMenu()
      m.addItem(withTitle: "Show Backstage", action: #selector(show), keyEquivalent: "").target =
        self
      m.addItem(withTitle: "Clear result", action: #selector(clear), keyEquivalent: "").target =
        self
      m.addItem(.separator())
      for (key, label) in optionalTools {
        let item = m.addItem(withTitle: label, action: #selector(changeTool(_:)), keyEquivalent: "")
        item.target = self
        item.representedObject = key
        item.state = UserDefaults.standard.bool(forKey: key) ? .on : .off
      }
      m.addItem(.separator())
      m.addItem(
        withTitle: "Quit Backstage", action: #selector(NSApplication.terminate(_:)),
        keyEquivalent: "q")
      tray.menu = m
      tray.button?.performClick(nil)
      tray.menu = nil
    } else {
      toggle()
    }
  }
  func toggle() { if panel.isVisible && panel.isKeyWindow { hide() } else { show() } }
  @objc func show() {
    if !NSApp.isActive { oldApp = NSWorkspace.shared.frontmostApplication }
    unread = false
    render()
    let screen =
      (NSScreen.screens.first { $0.frame.contains(NSEvent.mouseLocation) } ?? NSScreen.main!)
      .visibleFrame
    panel.setFrameTopLeftPoint(NSPoint(x: screen.maxX - 632, y: screen.maxY - 22))
    NSApp.activate(ignoringOtherApps: true)
    panel.makeKeyAndOrderFront(nil)
    panel.makeFirstResponder(input)
    input.selectText(nil)
  }
  @objc func hide() {
    panel.orderOut(nil)
    if !busy && !unread { clear() }
    if NSApp.isActive, let previous = oldApp,
      previous.processIdentifier != ProcessInfo.processInfo.processIdentifier
    {
      previous.activate(options: [])
    }
  }
  func windowDidResignKey(_ n: Notification) {
    panel.orderOut(nil)
    if !busy && !unread { clear() }
  }
  @objc func clear() {
    latest = nil
    pending = nil
    input.stringValue = ""
    helping = false
    unread = false
    render()
  }
  @objc func toggleHelp() {
    helping.toggle()
    render()
    panel.makeFirstResponder(input)
  }
  func controlTextDidChange(_ notification: Notification) {
    if !busy {
      let draft = input.stringValue.lowercased()
      if !draft.isEmpty && !["pick ", "retry "].contains(where: {
        $0.hasPrefix(draft) || draft.hasPrefix($0)
      }) { pending = nil }
      if pending == nil { latest = nil }
    }
    helping = false
    render()
  }
  func render() {
    let icon =
      busy
      ? "hourglass"
      : unread
        ? (latest?.ok == true ? "checkmark.circle.fill" : "exclamationmark.circle.fill")
        : "rectangle.stack.fill"
    tray.button?.image = NSImage(systemSymbolName: icon, accessibilityDescription: "Backstage")
    arrow.isEnabled = !busy
    hideRun.isEnabled = !busy
    input.isEditable = !busy
    let op = input.stringValue.lowercased().split(separator: " ").first.map(String.init) ?? ""
    let hints = [
      "downloads": "Mac download pages    ·    downloads OBS Studio | HandBrake",
      "inspect": "Read a public publisher page    ·    inspect https://…",
      "catalog": "Index public help titles locally    ·    catalog youtube",
      "pick": "pick row number then choice    ·    pick 1 2",
      "retry": "retry row publisher topic    ·    retry 1 Gmail filters",
      "find": "find exact phrase | file or folder",
      "json": "json orders.0.total | file.json    ·    or json keys",
      "read": "read 1 | image or PDF path",
      "pages": "pages 1-3,5 | full path to PDF",
      "merge": "merge 2 | first PDF path | second PDF path",
      "resize": "resize 1200 jpeg | image path    ·    jpeg or png",
      "clip": "clip 0-5 | video path    ·    seconds",
      "frame": "frame 1.5 | video path    ·    seconds",
      "audio": "audio | video path    ·    save audio as M4A",
      "mail": "mail 2 subject,date | Gmail query",
      "file": "file 2 lines,unique | ~/Downloads/events.txt",
      "bubbles": "bubbles 2 | ~/Movies/clip.mp4 | 0-2 Hello | 2-4 Go!",
      "prefix": "prefix trip- | 4 | ~/Backstage/Picks",
      "inbox": "inbox from:example.org    ·    Up to five results",
      "calendar": "calendar today, tomorrow or YYYY-MM-DD", "drive": "drive search terms",
      "docs": "docs OpenAI topic",
      "release": "release owner/repo | filename ending   ·   GitHub",
      "web": "Public search    ·    add publisher + help for official articles",
      "links": "Public help links    ·    links Gmail schedule emails | Reddit change username",
      "peek": "Local text, OCR or video details    ·    peek ~/Movies/Project",
    ]
    hint.stringValue =
      busy
      ? "Working…   Esc hides this window."
      : latest != nil
        ? (pending == nil ? "Esc clears this result    ·    Type to start another request" : "Choose an article with pick or refine one row with retry")
        : hints[op] ?? "Return runs here    ·    Esc hides    ·    Type help for examples"
    let extra = helping ? Result(title: "Commands", text: commands, ok: true) : latest
    var lines = 0
    if let r = extra {
      title.stringValue = r.title
      title.textColor = r.ok ? mint : NSColor.systemOrange
      result.string = r.text
      result.scrollToBeginningOfDocument(nil)
      lines = r.text.components(separatedBy: "\n").map { 1 + $0.count / 65 }.reduce(0, +)
    } else {
      result.string = ""
    }
    let content = min(268, 24 + lines * 20)
    let height: CGFloat = extra == nil ? 162 : CGFloat(208 + content)
    let top = panel.frame.maxY
    panel.setFrame(
      NSRect(x: panel.frame.minX, y: top - height, width: 610, height: height), display: true)
    let canCopy = !helping && !busy && latest?.ok == true
    hideRun.isHidden = canCopy
    copyResult.isHidden = !canCopy
    copyLines.isHidden = !canCopy || latest?.linkLines == nil
    title.frame.size.width = copyLines.isHidden ? 550 : 397
    title.isHidden = extra == nil
    scroll.isHidden = extra == nil
    scroll.frame = NSRect(x: 20, y: 16, width: 570, height: content)
    result.frame.size.width = scroll.contentSize.width
    help.title = helping ? "Done" : "Commands"
  }
  @objc func copyAndHide() {
    guard !busy, !helping, let value = latest, value.ok else { return }
    copyAndReturn(value.text)
  }
  @objc func copyLinkLines() {
    guard !busy, !helping, let value = latest, value.ok, let lines = value.linkLines else { return }
    copyAndReturn(lines)
  }
  func copyAndReturn(_ text: String) {
    let board = NSPasteboard.general
    board.clearContents()
    if board.setString(text, forType: .string) {
      hide()
    } else {
      hint.stringValue = "Could not copy. Select the result to copy it manually."
    }
  }
  @objc func background() { submit(true) }
  @objc func run() { submit(false) }
  func submit(_ dismiss: Bool) {
    guard !busy else { return }
    let line = input.stringValue.trimmingCharacters(in: .whitespacesAndNewlines)
    if line == "help" || line.isEmpty {
      helping = true
      render()
      input.selectText(nil)
      return
    }
    if line == "clear" {
      clear()
      return
    }
    let isFollowup = line.hasPrefix("pick ") || line.hasPrefix("retry ")
    let retained = isFollowup ? pending : nil
    if isFollowup && retained == nil {
      latest = Result(title: "No pending links", text: "Start a links lookup first.", ok: false)
      render()
      return
    }
    if !isFollowup { pending = nil }
    let options = optionalTools.map { key, _ in
      (key, UserDefaults.standard.bool(forKey: key))
    }
    helping = false
    busy = true
    latest = nil
    render()
    if dismiss { hide() }
    DispatchQueue.global(qos: .userInitiated).async {
      let worker = Process()
      let data = Pipe()
      let reply = Pipe()
      worker.executableURL = Bundle.main.resourceURL!.appendingPathComponent("bin/python3.12")
      worker.arguments = ["-ISB", Bundle.main.path(forResource: "worker", ofType: "py")!]
      var environment = ProcessInfo.processInfo.environment
      for (key, enabled) in options {
        environment["BACKSTAGE_" + key.uppercased()] = enabled ? "1" : "0"
      }
      worker.environment = environment
      if retained != nil { worker.arguments = (worker.arguments ?? []) + ["--resume"] }
      worker.standardInput = data
      worker.standardOutput = reply
      worker.standardError = FileHandle.nullDevice
      var r = Result(title: "Could not run", text: "Check the Backstage installation.", ok: false)
      do {
        let body: Data
        if let slots = retained {
          body = try JSONEncoder().encode(Followup(command: line, slots: slots))
        } else {
          body = Data(line.utf8)
        }
        try worker.run()
        try data.fileHandleForWriting.write(contentsOf: body)
        try data.fileHandleForWriting.close()
        let bytes = reply.fileHandleForReading.readDataToEndOfFile()
        worker.waitUntilExit()
        r = try JSONDecoder().decode(Result.self, from: bytes)
      } catch {}
      let finished = r
      DispatchQueue.main.async {
        self.pending = finished.ok ? nil : (finished.slots ?? retained)
        self.latest = finished
        self.busy = false
        self.unread = !self.panel.isVisible
        self.helping = false
        self.render()
        if self.panel.isKeyWindow {
          self.panel.makeFirstResponder(self.input)
          self.input.selectText(nil)
        }
      }
    }
  }
}
let app = NSApplication.shared
let controller = Controller()
app.delegate = controller
app.setActivationPolicy(.accessory)
app.run()
