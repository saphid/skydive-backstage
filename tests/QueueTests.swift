import Foundation

@main
struct QueueTests {
  static func main() {
    var serial = RequestQueue(parallel: false)
    for line in ["tools", "peek ~/Movies/demo.txt", "web public query"] {
      let request = ActivitySummary.parse(line)
      serial.submit(command: request.command, summary: request.summary, providers: [])
    }
    for index in 1...3 {
      precondition(serial.takeNext()?.0 == index)
      precondition(serial.takeNext() == nil)
      serial.finish(index, Result(title: "Result", text: "Answer", ok: index != 2))
    }
    precondition(serial.outstanding == 0 && serial.jobs.map { $0.id } == [1, 2, 3])
    precondition(serial.jobs[1].result?.ok == false)

    var queue = RequestQueue()
    func add(_ line: String) -> Int? {
      let request = ActivitySummary.parse(line)
      return queue.submit(command: request.command, summary: request.summary, providers: ["Ardia"])
    }
    let ok = Result(title: "Example", text: "Answer", ok: true)
    let failure = Result(title: "Missing", text: "Try again", ok: false)
    for index in 1...8 {
      precondition(add("[Check a fact] web sample \(index)") == index)
    }
    precondition(queue.outstanding == 8)
    for index in 1...3 {
      let job = queue.takeNext()!
      precondition(job.0 == index && job.2.command == "web sample \(index)")
    }
    precondition(queue.takeNext() == nil)
    queue.finish(2, ok)
    precondition(
      queue.overview.contains("#1   Web search   ·   Running")
        && queue.overview.contains("#2   Web search   ·   Done"))
    precondition(queue.takeNext()?.0 == 4)
    precondition(queue.select(2))
    queue.finish(3, failure)
    precondition(queue.selected?.id == 2 && queue.selected?.result?.text == "Answer")
    queue.finish(1, ok)
    queue.cancelWaiting()
    precondition(queue.jobs.count == 8 && queue.outstanding == 1)
    precondition(queue.jobs[4].result?.title == "Cancelled" && queue.jobs[4].result?.ok == false)
    precondition(queue.jobs.map { $0.id } == Array(1...8))
    queue.clearFinished()
    precondition(queue.jobs.count == 1 && queue.jobs[0].id == 4)
    precondition(!queue.select(9))
    queue.finish(4, ok)
    let next = add("links Reddit change username")
    precondition(next == 9 && queue.selected == nil)
    precondition(queue.takeNext()?.0 == 9)
    let choice = LinkChoice(title: "Docs", url: "https://docs.github.com/en/repositories/archive")
    let slot = LinkSlot(
      publisher: "github", topic: "archive", status: "choose article", selected: nil, source: nil,
      trace: [], choices: [choice])
    queue.finish(9, Result(title: "Review", text: "Pick a link", ok: false, slots: [slot]))
    precondition(add("pick 1 1") == nil)
    precondition(queue.select(9))
    precondition(add("pick 1 1") == 9)
    precondition(add("retry 1 github archive") == nil)
    let followup = queue.takeNext()!
    precondition(followup.0 == 9 && followup.2.slots?.count == 1)
    queue.finish(9, ok)
    precondition(queue.selected?.result?.ok == true)
    precondition(queue.jobs.first?.result?.text == "Answer")
    queue.clearFinished()
    precondition(queue.jobs.isEmpty && queue.selected == nil)
    let bulk = 128
    for _ in 0..<bulk { precondition(add("tools") != nil) }
    var done = 0
    while let job = queue.takeNext() {
      queue.finish(job.0, ok)
      done += 1
    }
    precondition(queue.outstanding == 0 && done == bulk)
    precondition(queue.jobs.allSatisfy { $0.result?.ok == true })
    if let resourcePath = CommandLine.arguments.dropFirst().first {
      let resources = URL(fileURLWithPath: resourcePath)
      let picked = Worker.run(followup.2, allowed: [], resources: resources)
      precondition(picked.ok && picked.text == choice.url)
      let sample = RequestQueue.Work(command: "tools", slots: nil, providers: [])
      let result = Worker.run(sample, allowed: [], resources: resources)
      precondition(result.ok && result.text.contains("pdfcpu"))
    }
    print(
      "Queue checks passed: scheduling, ordering, selection, failures, cancellation, batch continuation and 128 submissions"
    )
  }
}
