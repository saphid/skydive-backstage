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
| Run `demo` with Command + Return and switch to another app. | The completion icon changes without stealing focus. Reopening shows the result. Escape clears it. |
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

## Automated checks

Run the three commands under [Build from source](README.md#build-from-source). The unit suite uses temporary files and mocked services. The packaged suite runs with a disposable home and no developer tools on PATH. It exercises the demo, verifies the caption text in three decoded frames with Vision, checks the audio and video streams, checks PDF order and checks output collisions. The tests use no personal accounts. The first OCR call can take a while as macOS prepares its models.

## Useful feedback

Include your macOS and Backstage versions, the exact request using a made-up filename, the tool Skydive picked, expected and observed results, and whether the same command works by hand. Flag any time Backstage interrupts your typing or a task comes back incomplete.

Keep private files, account settings, tokens, device identifiers, full paths and raw logs out of public issues. Crop screenshots to just the panel. Do not attach personal mail or documents.
