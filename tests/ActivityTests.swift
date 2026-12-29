import Foundation

@main
struct ActivityTests {
  static func main() {
    let command = "links YouTube captions | Reddit videos"
    let original = ActivitySummary.parse(command)
    precondition(original.command == command)
    precondition(original.summary.purpose == "Check YouTube + Reddit help")
    let tagged = ActivitySummary.parse("[Verify two sources] " + command)
    precondition(tagged.command == command && tagged.summary.tool == "Help links")
    precondition(tagged.summary.purpose == "Verify two sources")
    for line in [
      "mail 2 subject,date | private subject",
      "web private search", "peek ~/private", "bubbles 1 | private | 1-2 private",
      "links private", "unknown private", "calendar private", "release private/project | .zip",
      "[private@example.org] web local", "[~/private] file 1 lines | abc",
      "[https://private.example] read 1 | path", "[private\ntext] find name | xyz",
    ] {
      let result = ActivitySummary.parse(line)
      precondition(!result.summary.purpose.contains("private"))
      precondition(!result.summary.tool.contains("private"))
    }
    for op in ["rg", "grep", "find", "ripgrep"] {
      let request = ActivitySummary.parse("\(op) private phrase | ~/Movies/report")
      precondition(request.summary.tool == "Ripgrep")
      precondition(!request.summary.purpose.contains("private"))
    }
    let long = String(repeating: "a", count: 53)
    precondition(
      ActivitySummary.parse("[\(long)] web test").summary.purpose == "Find public sources")
    precondition(
      ActivitySummary.parse("find [literal] | folder").command == "find [literal] | folder")
    precondition(ActivitySummary.parse("[goal] pick 2 1").command == "pick 2 1")
    precondition(
      ActivitySummary.parse("[] retry 1 Reddit limitations").command == "retry 1 Reddit limitations"
    )
    var log = ActivityLog()
    let start = Date(timeIntervalSince1970: 1250)
    let id = log.start(tagged.summary, now: start)
    precondition(log.entries.first?.status == .running)
    precondition(log.finish(id, status: .attention, now: start.addingTimeInterval(1.5)))
    precondition(log.entries.count == 1 && log.entries.first?.duration == 1.5)
    precondition(!log.finish(id, status: .failed))
    var last = id
    for _ in 0..<6 {
      last = log.start(original.summary)
      precondition(log.finish(last, status: .done))
    }
    precondition(log.entries.count == 5 && log.entries.first?.id == last)
    precondition(!log.entries.contains { $0.id == id })
    let discarded = log.start(original.summary)
    log.clear()
    precondition(!log.finish(discarded, status: .done) && log.entries.isEmpty)
    print("Activity summary, privacy, ordering, completion, capacity and clear checks passed")
  }
}
