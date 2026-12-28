# Try to break the workflow

Use the bundled demo or copies of the [sample files](examples). Test one thing at a time. An issue with the command and the result you expected is useful even without a recording.

## Things to try on a Mac

| Try | Look for |
|---|---|
| Follow the [two-search example](README.md#try-a-web-search-and-a-file-search) while editing a note. | The editor stays visible. Check the website and booking time, and record any unexpected window that takes focus. |
| Change the booking in a copy of Weekend.txt to 2:15 pm and repeat. | The answer should change to 2:15 pm. Check that the web query contains only the public venue, never your note contents. |
| Open a fresh copy and run `tools`, then `demo` with Wi-Fi off. | The six-second MP4 has Ready?, Set! and Go! in order, two seconds each. |
| Run `demo` with Command + Return and switch to another app. | The completion icon changes without stealing focus. Reopening shows the result. Escape clears it. |
| Copy orders.json into Downloads. Ask Skydive for the first order total without naming a tool. | It opens Backstage, submits one JSON lookup and gets 127.55. Record if it chose a different route. |
| Ask for two values, then type `file 2 lines` followed by a pipe and a text file path. | The missing field is reported, not silently accepted. |
| Export two versions of the same clip. | Both outputs still exist and the original is unchanged. Try portrait footage and a clip without audio. |
| Request overlapping captions, a missing page or an unreadable file. | A clear failure, no silent success and no partial export. |
| Use a second screen, full screen, a non-US keyboard or an existing shortcut binding. | Can you summon, type into and dismiss the panel? Check whether focus returns to the right app. |
| Try a photo of a receipt and a scanned PDF in another language. | Check dates, decimals and text order against the original. Use invented details. |

## Automated checks

Run the three commands under [Build from source](README.md#build-from-source). The unit suite uses temporary files and mocked services. The packaged suite runs with a disposable home and no developer tools on PATH. It exercises the demo, verifies the caption text in three decoded frames with Vision, checks the audio and video streams, checks PDF order and checks output collisions. The tests use no personal accounts. The first OCR call can take a while as macOS prepares its models.

## Useful feedback

Include your macOS and Backstage versions, the exact request using a made-up filename, the tool Skydive picked, expected and observed results, and whether the same command works by hand. Flag any time Backstage interrupts your typing or a task comes back incomplete.

Keep private files, account settings, tokens, device identifiers, full paths and raw logs out of public issues. Crop screenshots to just the panel. Do not attach personal mail or documents.
