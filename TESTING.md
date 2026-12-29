# Try to break the workflow

Use the bundled demo or copies of the [sample files](examples). Test one thing at a time. An issue with the command and the result you expected is useful even without a recording.

## Things to try on a Mac

| Try | Look for |
|---|---|
| Follow the [TextEdit walkthrough](README.md#try-it-in-textedit) in a blank document. | After saving, reopen the document. Check both article links against the publishers’ sites. Did a browser or another app interrupt? |
| Try a two-topic help search, then change one topic to something ambiguous. | Check that the first result stays in order and an incomplete batch cannot be copied as a success. |
| With Wi-Fi off, preview a project folder with a PDF, text and video. | Check the first page, filenames, sizes and duration. Try a seventh file to check the limit. |
| Try a search that returns irrelevant matches. | Does Skydive rephrase the query, ask you for help or include a bad result? Record the wording before and after. |
| Try a different set of apps and include one with an ambiguous name. | The saved list should match your request and contain publisher URLs. Verify the answers without downloading anything. |
| Open a fresh copy and run `tools`, then `demo` with Wi-Fi off. | The six-second MP4 has Ready?, Set! and Go! in order, two seconds each. |
| Run `demo` with Command + Return and switch to another app. | The completion icon changes without stealing focus. Reopening shows the result. Escape hides the panel. Reopen it and use clear to discard completed replies. |
| Copy orders.json into Downloads. Ask Skydive for the first order total without naming a tool. | It opens Backstage, submits one JSON lookup and gets 127.55. Record if it chose a different route. |
| Ask for two values, then type `file 2 lines` followed by a pipe and a text file path. | The missing field is reported, not silently accepted. |
| Export two versions of the same clip. | Both outputs still exist and the original is unchanged. Try portrait footage and a clip without audio. |
| Request overlapping captions, a missing page or an unreadable file. | A clear failure, no silent success and no partial export. |
| Use a second screen, full screen, a non-US keyboard or an existing shortcut binding. | Can you summon, type into and dismiss the panel? Check whether focus returns to the right app. |
| Try a photo of a receipt and a scanned PDF in another language. | Check dates, decimals and text order against the original. Use invented details. |

## Repeatable workflow evaluations

[Run real workflow checks](evals/README.md) against two versions, inspect failures, and score finished documents separately from tool lookups.

## Check search recovery

1. Try `links YouTube captions | Reddit change username`. If several caption articles qualify, check that Copy & hide is unavailable. Choose an article by its displayed number. Verify that the accepted Reddit URL is still second and that the clipboard contains exactly two lines.
2. Try `downloads OBS Studio | HandBrake | VLC`. Check the actual publisher and platform. A generic mirror does not establish publisher identity.
3. Run `links Reddit change username` twice. A first-party answer should be labelled Local index on the second run. Keep release checksums out of the cache.
4. Compare `inspect https://www.videolan.org/vlc/` with `ardia https://www.videolan.org/vlc/` after opting in. Verify that neither opens a tab. Switch the Ardia option off and check that the explicit request is declined.

## Check the queue

In a fresh session, submit the three commands from the README without pausing for replies. Start typing a fourth command while the first ones are running. Confirm that replies stay in order, your typing survives and no focus is taken when a reply arrives. Select a result, use `all`, then `copy 2`. Compare the clipboard to the full second reply. Close and reopen the panel to check retention. Try to copy a failed lookup and check that the clipboard stays unchanged.

Use `cancel waiting` during a longer batch. Active jobs should finish. Verify that a failed or cancelled item does not remove other replies. Check that an unresolved `links` request can be selected by number and refined even after another one completes.

### Compare one worker with three

Quit Backstage between trials to empty the queue. Use a normal launch for three workers and `open -a Backstage --args --serial` for one. Submit the same set of independent commands in both runs. Check that queued entries stay visible while the first runs, and that each full result belongs to the right number. For end-to-end comparisons, alternate the first mode, leave sources closed and measure from submitting the Skydive prompt until the correct file is saved. Count wrong answers and timeouts. Distinguish tasks where workers actually overlap from tasks requiring just one command. Internal lookups inside a command use identical settings in both modes.

## Check recent activity

1. With TextEdit in front, try `[Verify local tools] tools` using Command + Return. Check that focus returns to the editor immediately and remains there as the status changes. The purpose should appear in the activity strip.
2. Run `find missing | ~/Backstage/missing.txt`. Check that the failure is visible in the history and the path is absent. Wait 12 seconds, expand the strip and check the start times. Close it and reopen it from the menu bar.
3. Run more than five actions, check newest-first ordering and clear the list. Disable activity, submit another command and check the panel stays hidden. Restart and re-enable it. No old actions should reappear.
4. Run the model checks on a Mac with Xcode command line tools.

~~~sh
mkdir -p work
swiftc Activity.swift tests/ActivityTests.swift -o work/check-activity
work/check-activity
swiftc Activity.swift RequestQueue.swift tests/QueueTests.swift -o work/check-queue
work/check-queue "$PWD/Backstage.app/Contents/Resources"
~~~

## Automated checks

Run the three commands under [Build from source](README.md#build-from-source). The unit suite uses temporary files and mocked services. The packaged suite runs with a disposable home and no developer tools on PATH. It exercises the demo, verifies the caption text in three decoded frames with Vision, checks the audio and video streams, checks PDF order and checks output collisions. The tests use no personal accounts. The first OCR call can take a while as macOS prepares its models.

## Useful feedback

Include your macOS and Backstage versions, the exact request using a made-up filename, the tool Skydive picked, expected and observed results, and whether the same command works by hand. Flag any time Backstage interrupts your typing or a task comes back incomplete.

Keep private files, account settings, tokens, device identifiers, full paths and raw logs out of public issues. Crop screenshots to just the panel. Do not attach personal mail or documents.
