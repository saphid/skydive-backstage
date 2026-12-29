import Carbon.HIToolbox
import Cocoa

let mint = NSColor(srgbRed: 0.41, green: 0.90, blue: 0.78, alpha: 1)
let fog = NSColor(srgbRed: 0.70, green: 0.76, blue: 0.83, alpha: 1)
let ink = NSColor(srgbRed: 0.055, green: 0.09, blue: 0.14, alpha: 1)
let commands = """
  QUEUE    /    press Return for each independent command
  #2    ·    view the full second result, then pick or retry if needed
  all    ·    see every request     copy 2    ·    copy result 2 and hide
  clear    ·    discard finished results     cancel waiting    ·    stop queued work

  ACTIVITY    /    optional public purpose, up to 52 characters
  [Check support references] links Gmail schedule emails
  Right-click the menu bar icon for recent activity.

  TRY IT    /    type demo for a six-second video, tools to check the install
  read 1 | ~/Downloads/scan.pdf    ·    or use a photo
  resize 1200 jpeg | ~/Downloads/image.png
  pages 1-3,5 | ~/Downloads/full.pdf
  merge 2 | ~/Downloads/a.pdf | ~/Downloads/b.pdf
  rg exact phrase | ~/Documents/Notes    ·    ripgrep in files
  files invoice | ~/Documents/Notes    ·    filenames only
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
@MainActor
final class Controller: NSObject, NSApplicationDelegate, NSTextFieldDelegate, NSWindowDelegate {
  let panel = Palette(
    contentRect: NSRect(x: 0, y: 0, width: 490, height: 114), styleMask: [.borderless],
    backing: .buffered, defer: false)
  let root = NSView()
  let activity = ActivityPanel()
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
  let resultsButton = NSButton()
  var tray: NSStatusItem!
  var keyRef: EventHotKeyRef?
  var queue = RequestQueue(parallel: !CommandLine.arguments.contains("--serial"))
  var busy: Bool { queue.outstanding > 0 }
  var latest: Result? { queue.selected?.result }
  var notice: String?
  var lastView = ""
  var lastCount = 0
  var helping = false
  var unread = false
  let optionalTools = [
    ("Firecrawl", "Use Firecrawl Cloud for public search misses"),
    ("Ardia", "Use Ardia HTTP to retry unreadable public pages"),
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
  // Reopening the app via Finder can activate it before show() runs.
  // Keep only the last foreground application for returning keyboard focus.
  @objc private func rememberForeground(_ notification: Notification) {
    guard
      let application = notification.userInfo?[NSWorkspace.applicationUserInfoKey]
        as? NSRunningApplication,
      application.processIdentifier != ProcessInfo.processInfo.processIdentifier
    else { return }
    oldApp = application
  }

  func applicationDidFinishLaunching(_ n: Notification) {
    oldApp = NSWorkspace.shared.frontmostApplication
    NSWorkspace.shared.notificationCenter.addObserver(
      self, selector: #selector(rememberForeground(_:)),
      name: NSWorkspace.didActivateApplicationNotification, object: nil)
    tray = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
    tray.button?.target = self
    for (key, _) in optionalTools
    where CommandLine.arguments.contains("--enable-" + key.lowercased()) {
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
    root.layer!.cornerRadius = 16
    root.layer!.backgroundColor = ink.cgColor
    root.layer!.borderWidth = 1
    root.layer!.borderColor = NSColor.white.withAlphaComponent(0.19).cgColor
    let logo = NSImageView()
    logo.image = NSImage(systemSymbolName: "rectangle.stack.fill", accessibilityDescription: nil)
    logo.symbolConfiguration = NSImage.SymbolConfiguration(pointSize: 17, weight: .semibold)
    logo.contentTintColor = mint
    place(logo, 12, 7, 21, 21)
    place(label("Backstage", .systemFont(ofSize: 16, weight: .semibold), .white), 39, 8, 92, 23)
    button(resultsButton, "Results", #selector(resultsMenu))
    resultsButton.contentTintColor = mint
    place(resultsButton, 224, 4, 126, 28)
    button(help, "Commands", #selector(toggleHelp))
    place(help, 354, 4, 91, 28)
    let close = NSButton()
    button(close, "Hide", #selector(hide), "xmark")
    place(close, 454, 5, 26, 26)
    let field = NSView()
    field.wantsLayer = true
    field.layer!.cornerRadius = 11
    field.layer!.backgroundColor = NSColor.white.withAlphaComponent(0.075).cgColor
    field.layer!.borderColor = mint.withAlphaComponent(0.52).cgColor
    field.layer!.borderWidth = 1
    place(field, 11, 36, 468, 40)
    input.focusRingType = .none
    input.isBordered = false
    input.drawsBackground = false
    input.font = .systemFont(ofSize: 14)
    input.textColor = .white
    input.delegate = self
    input.usesSingleLineMode = true
    input.lineBreakMode = .byClipping
    input.cell?.isScrollable = true
    input.placeholderString = "Send a command, then type the next one"
    input.target = self
    input.action = #selector(run)
    input.setAccessibilityLabel("Command")
    place(input, 22, 46, 402, 23)
    button(arrow, "Run", #selector(run), "return")
    arrow.contentTintColor = ink
    arrow.wantsLayer = true
    arrow.layer!.backgroundColor = mint.cgColor
    arrow.layer!.cornerRadius = 7
    place(arrow, 437, 42, 35, 28)
    hint.font = .systemFont(ofSize: 12.5)
    hint.textColor = fog
    place(hint, 13, 86, 317, 22)
    button(hideRun, "Run & hide   ⌘↩", #selector(background))
    hideRun.contentTintColor = mint
    place(hideRun, 343, 80, 137, 28)
    button(copyResult, "Copy & hide   ⇧⌘C", #selector(copyAndHide))
    copyResult.contentTintColor = mint
    place(copyResult, 331, 80, 149, 28)
    button(copyLines, "Copy link lines   ⇧⌘L", #selector(copyLinkLines))
    copyLines.contentTintColor = mint
    place(copyLines, 317, 111, 162, 26)
    title.font = .systemFont(ofSize: 14, weight: .semibold)
    place(title, 13, 115, 454, 22)
    result.isEditable = false
    result.isSelectable = true
    result.drawsBackground = false
    result.textContainerInset = NSSize(width: 0, height: 1)
    result.textContainer?.lineFragmentPadding = 0
    result.textContainer?.widthTracksTextView = true
    result.isVerticallyResizable = true
    result.autoresizingMask = [.width]
    result.font = .systemFont(ofSize: 12)
    result.textColor = .white
    result.setAccessibilityLabel("Result")
    scroll.hasVerticalScroller = true
    scroll.drawsBackground = false
    scroll.documentView = result
    place(scroll, 13, 142, 464, 160)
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
        && e.modifierFlags.intersection([.command, .shift, .control, .option]) == [
          .command, .shift,
        ]
        && !self.copyLines.isHidden
      {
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
        DispatchQueue.main.async { BackstageApp.controller.toggle() }
        return noErr
      }, 1, &type, nil, nil)
    registered =
      RegisterEventHotKey(
        UInt32(kVK_ANSI_B), UInt32(controlKey | optionKey),
        EventHotKeyID(signature: 0x426b_5374, id: 1), GetApplicationEventTarget(), 0, &keyRef)
      == noErr
    place(
      label(registered ? "⌃ ⌥ B" : "Menu bar only", .systemFont(ofSize: 12, weight: .medium), fog),
      133, 11, 87, 19)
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
      m.autoenablesItems = false
      m.addItem(withTitle: "Show Backstage", action: #selector(show), keyEquivalent: "").target =
        self
      m.addItem(withTitle: "Clear finished results", action: #selector(clear), keyEquivalent: "")
        .target = self
      m.addItem(
        withTitle: "Cancel waiting requests", action: #selector(cancelWaiting), keyEquivalent: ""
      ).target = self
      m.addItem(.separator())
      let history = m.addItem(
        withTitle: "Recent activity", action: #selector(ActivityPanel.showHistory),
        keyEquivalent: "")
      history.target = activity
      history.isEnabled = activity.hasEntries
      let clearHistory = m.addItem(
        withTitle: "Clear activity", action: #selector(ActivityPanel.clear), keyEquivalent: "")
      clearHistory.target = activity
      clearHistory.isEnabled = activity.hasEntries
      let activityToggle = m.addItem(
        withTitle: "Show activity on screen", action: #selector(ActivityPanel.toggleEnabled),
        keyEquivalent: "")
      activityToggle.target = activity
      activityToggle.state = activity.enabled ? .on : .off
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
    if let current = NSWorkspace.shared.frontmostApplication,
      current.processIdentifier != ProcessInfo.processInfo.processIdentifier
    {
      oldApp = current
    }
    unread = false
    render()
    let screen =
      (NSScreen.screens.first { $0.frame.contains(NSEvent.mouseLocation) } ?? NSScreen.main!)
      .visibleFrame
    panel.setFrameTopLeftPoint(
      NSPoint(x: screen.maxX - panel.frame.width - 16, y: screen.maxY - 16))
    NSApp.activate(ignoringOtherApps: true)
    panel.makeKeyAndOrderFront(nil)
    panel.makeFirstResponder(input)
    input.selectText(nil)
  }
  @objc func hide() {
    panel.orderOut(nil)
    if NSApp.isActive, let previous = oldApp,
      previous.processIdentifier != ProcessInfo.processInfo.processIdentifier
    {
      previous.activate(options: [])
    }
  }
  func windowDidResignKey(_ n: Notification) {
    panel.orderOut(nil)
  }
  @objc func clear() {
    queue.clearFinished()
    input.stringValue = ""
    helping = false
    unread = false
    notice = nil
    render()
  }
  @objc func cancelWaiting() {
    queue.cancelWaiting()
    render()
  }
  @objc func resultsMenu() {
    let menu = NSMenu()
    func add(_ title: String, _ target: Selector, id: Int = 0) {
      let item = menu.addItem(withTitle: title, action: target, keyEquivalent: "")
      item.target = self
      item.tag = id
    }
    add("All results", #selector(selectResult(_:)))
    for job in queue.jobs {
      add(
        "#\(job.id)   \(job.summary.tool)   ·   \(job.status)", #selector(selectResult(_:)),
        id: job.id)
    }
    menu.addItem(.separator())
    add("Clear finished results", #selector(clear))
    if busy { add("Cancel waiting requests", #selector(cancelWaiting)) }
    menu.popUp(positioning: nil, at: NSPoint(x: 0, y: 0), in: resultsButton)
  }
  @objc func selectResult(_ item: NSMenuItem) {
    select(item.tag == 0 ? nil : item.tag)
    panel.makeFirstResponder(input)
  }
  func select(_ id: Int?) {
    notice = queue.select(id) ? nil : "Unknown request. Choose a number from Results."
    helping = false
    render()
  }
  @objc func toggleHelp() {
    helping.toggle()
    render()
    panel.makeFirstResponder(input)
  }
  func controlTextDidChange(_ notification: Notification) {
    notice = nil
    if helping {
      helping = false
      render()
    } else {
      renderHint()
    }
  }
  func renderHint() {
    let op =
      ActivitySummary.parse(input.stringValue).command.lowercased()
      .split(separator: " ").first.map(String.init) ?? ""
    let hints = [
      "downloads": "Mac download pages    ·    downloads OBS Studio | HandBrake",
      "inspect": "Read a public publisher page    ·    inspect https://…",
      "catalog": "Index public help titles locally    ·    catalog youtube",
      "pick": "pick row number then choice    ·    pick 1 2",
      "retry": "retry row publisher topic    ·    retry 1 Gmail filters",
      "files": "Find filenames   ·   files name | folder",
      "find": "Ripgrep   ·   rg exact phrase | file or folder",
      "grep": "Ripgrep   ·   grep exact phrase | file or folder",
      "ripgrep": "Ripgrep   ·   ripgrep exact phrase | file or folder",
      "rg": "Ripgrep   ·   rg exact phrase | file or folder",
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
    let message: String
    if let notice {
      message = notice
    } else if !op.isEmpty {
      message = hints[op] ?? "Return sends    ·    Esc hides"
    } else if helping {
      message = "Type a command to get started"
    } else if let r = latest, !r.ok && r.slots != nil {
      message = "Choose with pick or refine one row with retry"
    } else if queue.jobs.count > 1 {
      message = "Use #2 for details, copy 2 to copy, or all"
    } else if busy {
      message = "Keep typing    ·    Return sends the next request"
    } else if latest != nil {
      message = "Enter another request    ·    Esc hides"
    } else {
      message = "Return sends   ·   Esc hides   ·   Type help"
    }
    hint.stringValue = message
    hint.textColor = notice == nil ? fog : NSColor.systemOrange
    let canCopy = notice == nil && input.stringValue.isEmpty && !helping && latest?.ok == true
    hideRun.isHidden = canCopy
    copyResult.isHidden = !canCopy
    copyLines.isHidden = !canCopy || latest?.linkLines == nil
    title.frame.size.width = copyLines.isHidden ? 464 : 290
  }
  func render() {
    let count = queue.jobs.count
    let active = queue.outstanding
    tray.button?.image = NSImage(
      systemSymbolName:
        active > 0 ? "hourglass" : unread ? "checkmark.circle.fill" : "rectangle.stack.fill",
      accessibilityDescription: "Backstage")
    resultsButton.isHidden = count == 0
    resultsButton.title = "Results  \(count)  ▾"
    resultsButton.setAccessibilityLabel("Results")
    renderHint()
    let view: String
    let heading: String
    let text: String
    var ok = true
    if helping {
      view = "help"
      heading = "Commands"
      text = commands
    } else if let job = queue.selected {
      view = "#\(job.id)"
      if let r = job.result {
        heading = "\(view)   \(r.title)"
        text = r.text
        ok = r.ok
      } else {
        heading = "\(view)   \(job.summary.tool)   ·   \(job.status)"
        text = job.summary.purpose
      }
    } else {
      view = "all"
      heading =
        active == 0 ? "Results  ·  \(count) finished" : "Results  ·  \(active) pending of \(count)"
      text = queue.overview
    }
    let changed = lastView != view || result.string != text
    title.stringValue = heading
    title.textColor = ok ? mint : NSColor.systemOrange
    title.toolTip = heading
    let top = panel.frame.maxY
    let lines = text.components(separatedBy: "\n").map { 1 + $0.count / 58 }.reduce(0, +)
    let content = min(224, 15 + lines * 17)
    let height: CGFloat = text.isEmpty ? 114 : CGFloat(154 + content)
    let offset = scroll.contentView.bounds.origin
    panel.setFrame(
      NSRect(x: panel.frame.minX, y: top - height, width: 490, height: height), display: true)
    title.isHidden = text.isEmpty
    scroll.isHidden = text.isEmpty
    scroll.frame = NSRect(x: 13, y: 12, width: 464, height: content)
    result.frame.size.width = scroll.contentSize.width
    if changed {
      if view == "all" {
        let output = NSMutableAttributedString()
        for (i, job) in queue.jobs.enumerated() {
          let color: NSColor = job.result.map { $0.ok ? mint : .systemOrange } ?? .systemCyan
          let heading = (i == 0 ? "" : "\n\n") + job.heading + "\n"
          output.append(
            NSAttributedString(
              string: heading,
              attributes: [
                .foregroundColor: color, .font: NSFont.systemFont(ofSize: 12, weight: .semibold),
              ]))
          output.append(
            NSAttributedString(
              string: job.preview,
              attributes: [
                .foregroundColor: NSColor.white, .font: NSFont.systemFont(ofSize: 12),
              ]))
        }
        result.textStorage?.setAttributedString(output)
      } else {
        result.textStorage?.setAttributedString(
          NSAttributedString(
            string: text,
            attributes: [
              .foregroundColor: NSColor.white, .font: NSFont.systemFont(ofSize: 12),
            ]))
      }
      if view == "all" && count > lastCount {
        result.scrollToEndOfDocument(nil)
      } else if view != lastView {
        result.scrollToBeginningOfDocument(nil)
      } else {
        scroll.contentView.scroll(to: offset)
        scroll.reflectScrolledClipView(scroll.contentView)
      }
    }
    lastView = view
    lastCount = count
    help.title = helping ? "Done" : "Commands"
  }
  @objc func copyAndHide() {
    guard !copyResult.isHidden, let value = latest, value.ok else { return }
    copyAndReturn(value.text)
  }
  @objc func copyLinkLines() {
    guard !copyLines.isHidden, let value = latest, value.ok, let lines = value.linkLines else {
      return
    }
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
  var providers: Set<String> {
    Set(optionalTools.compactMap { key, _ in UserDefaults.standard.bool(forKey: key) ? key : nil })
  }
  func submit(_ dismiss: Bool) {
    let request = ActivitySummary.parse(
      input.stringValue.trimmingCharacters(in: .whitespacesAndNewlines))
    let line = request.command
    notice = nil
    helping = false
    if line == "help" || line.isEmpty {
      helping = true
      render()
      input.selectText(nil)
      return
    }
    input.stringValue = ""
    panel.makeFirstResponder(input)
    if line == "clear" {
      clear()
      return
    }
    if line == "cancel waiting" {
      cancelWaiting()
      return
    }
    if line == "all" {
      select(nil)
      return
    }
    if line.hasPrefix("#") || line.hasPrefix("copy ") {
      let copy = line.hasPrefix("copy ")
      let number = line.dropFirst(copy ? 5 : 1)
      guard let id = Int(number), queue.select(id) else {
        notice = "Unknown request. Choose a number from Results."
        render()
        return
      }
      if copy && latest?.ok != true { notice = "No completed answer to copy yet." }
      render()
      if copy && latest?.ok == true { copyAndHide() }
      return
    }
    guard queue.submit(command: line, summary: request.summary, providers: providers) != nil else {
      notice = "Select the unresolved batch with # and its number."
      render()
      return
    }
    if dismiss { hide() }
    drain()
  }

  func drain() {
    while let (id, summary, work) = queue.takeNext() {
      let activityID = activity.start(summary, on: panel.screen)
      let allowed = providers
      let resources = Bundle.main.resourceURL!
      DispatchQueue.global(qos: .userInitiated).async {
        let response = Worker.run(work, allowed: allowed, resources: resources)
        DispatchQueue.main.async {
          var answer = response
          if !answer.ok && answer.slots == nil { answer.slots = work.slots }
          self.queue.finish(id, answer)
          self.activity.finish(
            activityID, status: answer.ok ? .done : (answer.slots != nil ? .attention : .failed))
          self.unread = !self.panel.isVisible
          self.drain()
        }
      }
    }
    render()
  }

}
@main
enum BackstageApp {
  @MainActor static let controller = Controller()

  @MainActor static func main() {
    let app = NSApplication.shared
    app.delegate = controller
    app.setActivationPolicy(.accessory)
    app.run()
  }
}
