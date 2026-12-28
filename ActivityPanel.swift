import Cocoa

private final class ActivityWindow: NSPanel {
  override var canBecomeKey: Bool { false }
  override var canBecomeMain: Bool { false }
}

private final class ActivityButton: NSButton {
  override func acceptsFirstMouse(for event: NSEvent?) -> Bool { true }
  override var acceptsFirstResponder: Bool { false }
}

@MainActor
final class ActivityPanel: NSObject {
  private enum Mode { case compact, latest, history }
  private let window = ActivityWindow(
    contentRect: .zero, styleMask: [.nonactivatingPanel, .borderless],
    backing: .buffered, defer: false)
  private var mode = Mode.latest
  private var log = ActivityLog()
  private var collapse: DispatchWorkItem?
  private var screen: NSScreen?
  private let time: DateFormatter = {
    let format = DateFormatter()
    format.dateFormat = "HH:mm"
    return format
  }()

  var hasEntries: Bool { !log.entries.isEmpty }
  var enabled: Bool { !UserDefaults.standard.bool(forKey: "HideActivity") }

  override init() {
    super.init()
    window.title = "Backstage activity"
    window.isReleasedWhenClosed = false
    window.level = .floating
    window.isFloatingPanel = true
    window.backgroundColor = .clear
    window.isOpaque = false
    window.hasShadow = true
    window.hidesOnDeactivate = false
    window.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .ignoresCycle]
    window.appearance = NSAppearance(named: .darkAqua)
    NotificationCenter.default.addObserver(
      self, selector: #selector(screenChanged),
      name: NSApplication.didChangeScreenParametersNotification,
      object: nil)
  }

  @objc func toggleEnabled() {
    UserDefaults.standard.set(enabled, forKey: "HideActivity")
    if !enabled { clear() }
  }

  func start(_ summary: ActivitySummary, on display: NSScreen?) -> UUID? {
    guard enabled else { return nil }
    let id = log.start(summary)
    screen = display
    collapse?.cancel()
    if mode != .history { mode = .latest }
    render()
    return id
  }

  func finish(_ id: UUID?, status: ActivityLog.Status) {
    guard let id, log.finish(id, status: status), window.isVisible else { return }
    render()
    scheduleCompact()
  }

  private func scheduleCompact() {
    collapse?.cancel()
    guard mode == .latest, log.entries.first?.status != .running else { return }
    let item = DispatchWorkItem { [weak self] in
      guard let self, self.window.isVisible, self.mode == .latest else { return }
      self.mode = .compact
      self.render()
    }
    collapse = item
    DispatchQueue.main.asyncAfter(deadline: .now() + 12, execute: item)
  }

  @objc func showHistory() {
    guard enabled, hasEntries else { return }
    collapse?.cancel()
    mode = .history
    render()
  }

  @objc private func toggleHistory() {
    if mode == .history {
      mode = .latest
      render()
      scheduleCompact()
    } else {
      showHistory()
    }
  }

  @objc private func dismiss() {
    collapse?.cancel()
    window.orderOut(nil)
    mode = .latest
  }

  @objc func clear() {
    dismiss()
    log.clear()
  }

  @objc private func screenChanged() {
    if window.isVisible { render() }
  }

  private func render() {
    guard let first = log.entries.first else {
      dismiss()
      return
    }
    let history = mode == .history
    let compact = mode == .compact
    let items = history ? log.entries : [first]
    let width: CGFloat = compact ? 196 : 292
    let rowHeight: CGFloat = compact ? 30 : 48
    let header: CGFloat = history ? 36 : 0
    let height = header + rowHeight * CGFloat(items.count)
    let visible = (NSScreen.screens.first { $0 == screen } ?? NSScreen.main)?.visibleFrame
    guard let visible else { return }
    let frame = NSRect(
      x: visible.maxX - width - 16, y: visible.minY + 16,
      width: width, height: height)
    window.setFrame(frame, display: false)
    let root = NSView(frame: NSRect(origin: .zero, size: frame.size))
    root.wantsLayer = true
    root.layer?.backgroundColor = ink.withAlphaComponent(0.97).cgColor
    root.layer?.cornerRadius = compact ? 16 : 13
    root.layer?.borderColor = NSColor.white.withAlphaComponent(0.18).cgColor
    root.layer?.borderWidth = 1

    func label(
      _ text: String, x: CGFloat, top: CGFloat, w: CGFloat,
      size: CGFloat = 11, weight: NSFont.Weight = .regular,
      color: NSColor = .white, right: Bool = false
    ) {
      let field = NSTextField(labelWithString: text)
      field.frame = NSRect(x: x, y: height - top - 17, width: w, height: 17)
      field.lineBreakMode = .byTruncatingTail
      field.maximumNumberOfLines = 1
      field.font =
        right
        ? .monospacedDigitSystemFont(ofSize: size, weight: weight)
        : .systemFont(ofSize: size, weight: weight)
      field.textColor = color
      if right { field.alignment = .right }
      field.toolTip = text
      root.addSubview(field)
    }
    func control(
      _ title: String, _ icon: String, _ x: CGFloat, _ top: CGFloat,
      _ action: Selector, tint: NSColor = fog
    ) {
      let button = ActivityButton(frame: NSRect(x: x, y: height - top - 24, width: 24, height: 24))
      button.isBordered = false
      button.imagePosition = .imageOnly
      button.image = NSImage(systemSymbolName: icon, accessibilityDescription: title)
      button.symbolConfiguration = .init(pointSize: 11, weight: .semibold)
      button.contentTintColor = tint
      button.toolTip = title
      button.setAccessibilityLabel(title)
      button.target = self
      button.action = action
      root.addSubview(button)
    }
    func rule(_ top: CGFloat) {
      let line = NSView(frame: NSRect(x: 12, y: height - top, width: width - 24, height: 1))
      line.wantsLayer = true
      line.layer?.backgroundColor = NSColor.white.withAlphaComponent(0.10).cgColor
      root.addSubview(line)
    }
    if history {
      label("Recent activity", x: 14, top: 10, w: 165, size: 13, weight: .semibold)
      control("Clear activity", "trash", width - 82, 6, #selector(clear))
      rule(header)
    }
    for (index, item) in items.enumerated() {
      let top = header + CGFloat(index) * rowHeight
      if index > 0 { rule(top) }
      let status: (String, String, NSColor)
      switch item.status {
      case .running: status = ("Running", "clock", .systemCyan)
      case .done: status = ("Completed", "checkmark.circle.fill", mint)
      case .attention: status = ("Needs a choice", "questionmark.circle.fill", .systemOrange)
      case .failed: status = ("Not completed", "exclamationmark.circle.fill", .systemOrange)
      }
      let icon = NSImageView(
        frame: NSRect(x: 12, y: height - top - (compact ? 24 : 25), width: 16, height: 16))
      icon.image = NSImage(systemSymbolName: status.1, accessibilityDescription: status.0)
      icon.contentTintColor = status.2
      icon.toolTip = status.0
      root.addSubview(icon)
      let stamp =
        history
        ? time.string(from: item.started)
        : item.duration.map {
          $0 < 0.1 ? "<0.1s" : String(format: "%.1fs", $0)
        } ?? "Running"
      let titleWidth: CGFloat = compact ? 104 : (history ? 176 : 133)
      label(
        item.summary.tool, x: 34, top: top + 8, w: titleWidth, size: compact ? 11 : 12,
        weight: .semibold)
      if !compact {
        label(
          stamp, x: width - (history ? 78 : 122), top: top + 8, w: 61, size: 10, color: fog,
          right: true)
        label(item.summary.purpose, x: 34, top: top + 25, w: width - 46, color: fog)
      }
    }
    control(
      history ? "Collapse activity" : "Show recent activity",
      history ? "chevron.down" : "chevron.up", width - 56, compact ? 3 : 6, #selector(toggleHistory)
    )
    control("Hide until next command", "xmark", width - 30, compact ? 3 : 6, #selector(dismiss))
    window.contentView = root
    window.invalidateShadow()
    window.orderFrontRegardless()
  }
}
