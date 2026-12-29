import Foundation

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

struct RequestQueue {
  struct Work {
    let command: String
    let slots: [LinkSlot]?
    let providers: Set<String>
  }

  struct Job {
    enum State {
      case waiting(Work)
      case running
      case finished(Result)
    }
    let id: Int
    let summary: ActivitySummary
    var state: State
    var result: Result? {
      if case .finished(let answer) = state { return answer }
      return nil
    }
    var heading: String {
      "#\(id)   \(summary.tool)   ·   \(status)"
    }

    var preview: String {
      guard let result else { return summary.purpose }
      let text = result.text
      let preview = text.split(separator: "\n", omittingEmptySubsequences: false)
        .prefix(3).joined(separator: "\n").prefix(210)
      return String(preview) + (preview.count < text.count ? " …  (#\(id) for full result)" : "")
    }

    var status: String {
      switch state {
      case .waiting: return "Queued"
      case .running: return "Running"
      case .finished(let answer):
        if answer.ok { return "Done" }
        return answer.slots == nil ? "Failed" : "Needs a choice"
      }
    }
  }

  private(set) var jobs: [Job] = []
  private(set) var selectedID: Int?
  private var nextID = 1
  let concurrency: Int

  init(parallel: Bool = true) {
    concurrency = parallel ? 3 : 1
  }

  var outstanding: Int { jobs.filter { $0.result == nil }.count }
  var selected: Job? {
    if let selectedID { return jobs.first { $0.id == selectedID } }
    return jobs.count == 1 ? jobs.first : nil
  }

  @discardableResult
  mutating func select(_ id: Int?) -> Bool {
    guard id == nil || jobs.contains(where: { $0.id == id }) else { return false }
    selectedID = id
    return true
  }

  @discardableResult
  mutating func submit(command: String, summary: ActivitySummary, providers: Set<String>) -> Int? {
    if command.hasPrefix("pick ") || command.hasPrefix("retry ") {
      guard let active = selected, let result = active.result, !result.ok,
        let slots = result.slots, let i = jobs.firstIndex(where: { $0.id == active.id })
      else { return nil }
      jobs[i].state = .waiting(Work(command: command, slots: slots, providers: providers))
      return active.id
    }
    let id = nextID
    nextID += 1
    let work = Work(command: command, slots: nil, providers: providers)
    jobs.append(Job(id: id, summary: summary, state: .waiting(work)))
    selectedID = nil
    return id
  }

  mutating func takeNext() -> (Int, ActivitySummary, Work)? {
    var running = 0
    var waiting: Int?
    for i in jobs.indices {
      switch jobs[i].state {
      case .running: running += 1
      case .waiting: if waiting == nil { waiting = i }
      case .finished: break
      }
    }
    guard running < concurrency, let i = waiting, case .waiting(let work) = jobs[i].state
    else { return nil }
    jobs[i].state = .running
    return (jobs[i].id, jobs[i].summary, work)
  }

  mutating func finish(_ id: Int, _ answer: Result) {
    guard let i = jobs.firstIndex(where: { $0.id == id }), case .running = jobs[i].state else {
      return
    }
    jobs[i].state = .finished(answer)
  }

  mutating func clearFinished() {
    jobs.removeAll { $0.result != nil }
    selectedID = nil
  }

  mutating func cancelWaiting() {
    for i in jobs.indices {
      if case .waiting = jobs[i].state {
        jobs[i].state = .finished(
          Result(title: "Cancelled", text: "Removed before starting.", ok: false))
      }
    }
  }

  var overview: String {
    jobs.map { $0.heading + "\n" + $0.preview }.joined(separator: "\n\n")
  }
}

enum Worker {
  static func run(_ work: RequestQueue.Work, allowed: Set<String>, resources: URL) -> Result {
    let worker = Process()
    let data = Pipe()
    let reply = Pipe()
    worker.executableURL = resources.appendingPathComponent("bin/python3.12")
    worker.arguments = ["-ISB", resources.appendingPathComponent("worker.py").path]
    var environment = ProcessInfo.processInfo.environment
    for name in ["Firecrawl", "Ardia"] {
      environment["BACKSTAGE_" + name.uppercased()] =
        allowed.contains(name) && work.providers.contains(name) ? "1" : "0"
    }
    worker.environment = environment
    worker.standardInput = data
    worker.standardOutput = reply
    worker.standardError = FileHandle.nullDevice
    do {
      let body: Data
      if let slots = work.slots {
        worker.arguments?.append("--resume")
        body = try JSONEncoder().encode(Followup(command: work.command, slots: slots))
      } else {
        body = Data(work.command.utf8)
      }
      try worker.run()
      try data.fileHandleForWriting.write(contentsOf: body)
      try data.fileHandleForWriting.close()
      let bytes = reply.fileHandleForReading.readDataToEndOfFile()
      worker.waitUntilExit()
      return try JSONDecoder().decode(Result.self, from: bytes)
    } catch {
      try? data.fileHandleForWriting.close()
      if worker.isRunning { worker.terminate() }
      return Result(title: "Could not run", text: "Check the Backstage installation.", ok: false)
    }
  }
}
