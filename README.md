# Backstage for Skydive

Skydive can look something up without covering your work with a browser or Finder window. Press **Control + Option + B** and a small panel appears over the app you’re using. Skydive can search the web, check a local file and put both answers straight into your document. You can use the panel yourself, too.

[**Download for Apple silicon**](https://github.com/saphid/skydive-backstage/releases/latest) · [Skydive instructions](Skydive.txt) · [Try the tests](TESTING.md)

## Try it in TextEdit

1. Unzip the release, move **Backstage.app** to Applications and launch it. The app targets macOS 14 or newer on Apple silicon. It is ad hoc signed and has not been notarized by Apple. macOS may ask you to approve it. You can also [build from source](#build-from-source).
2. Add [Skydive.txt](Skydive.txt) to your existing Skydive custom instructions in ChatGPT settings. Keep Backstage running. Skydive has its own availability and system requirements.
3. Open a blank document in Apple TextEdit and save it as **New Mac apps.rtf**. Leave it in front.
4. Give Skydive the request below. No special forms or sample data are needed.

> Find the official Mac download pages for OBS Studio, HandBrake and VLC. Press Control+Option+B for each Backstage web search. Check the panel before typing. After each search put the name and link in TextEdit, one per line. Save. No browser, Spotlight or downloads. Stop for any dialog.

In our run the first search for OBS returned a clothing shop. Skydive shortened the query to `OBS Studio download` and tried again. It saved these three links without opening a browser.

- [OBS Studio](https://obsproject.com/download)
- [HandBrake](https://handbrake.fr/downloads.php)
- [VLC](https://www.videolan.org/vlc/)

To try it by hand, press **Control + Option + B**, type `web OBS Studio download` and press Return. Queries go to Bing RSS and results vary. Verify the publisher and domain before downloading anything.

![Backstage showing a value looked up in a sample JSON file](assets/panel.png)

**Return** runs a command inline. **Command + Return** hides the panel while the job runs. Reopen it to check the result. **Escape** clears a viewed result. Only one job runs at once. If the shortcut is in use, use the menu bar icon. Right-click it to quit.

## Commands

Type `tools` to check the installation or `help` for examples. Replace the paths below with your own. Spaces are fine. Use literal pipes between arguments, with no quotation marks. Paths can start with `~/` or `/`.

| Task | Example |
| --- | --- |
| Add timed speech bubbles | `bubbles 3 \| ~/Movies/clip.mp4 \| 0-2 Ready? \| 2-4 Set! \| 4-6 Go!` |
| Trim a clip, save a frame or extract audio | `clip 2-8 \| ~/Movies/clip.mp4` · `frame 1.5 \| ~/Movies/clip.mp4` · `audio \| ~/Movies/clip.mp4` |
| Check a video | `file 3 width,height,duration \| ~/Movies/clip.mov` |
| Merge PDFs in the order given | `merge 2 \| ~/Downloads/a.pdf \| ~/Downloads/b.pdf` |
| Extract pages in increasing order | `pages 1-3,5 \| ~/Downloads/full.pdf` |
| Read a PDF page or recognise text in an image | `read 2 \| ~/Downloads/scan.pdf` · `read 1 \| ~/Desktop/photo.png` |
| Resize the longest side and convert to JPEG or PNG | `resize 1200 jpeg \| ~/Desktop/photo.png` |
| Find literal text or count lines | `find exact phrase \| ~/Documents/Notes` · `file 2 lines,unique \| ~/Downloads/events.txt` |
| Inspect JSON | `json keys \| ~/Downloads/orders.json` · `json orders.0.total \| ~/Downloads/orders.json` |
| Make prefixed copies of four files | `prefix trip- \| 4 \| ~/Backstage/Picks` |
| Search the public web | `web Sydney Opera House` |

Try [orders.json](examples/orders.json) or the [original sample clip](examples/Start.mp4). The number before a field list, file list or bubble list is an independent check. If you request two fields and supply only one, the app stops. It can't tell if you omitted a field from both the count and the list.

## Privacy and limitations

- Local tools work offline. Backstage has no analytics, command history or shell prompt. Outputs are new files in `~/Backstage`. Originals stay in place. Exports may retain source metadata. Check it before sharing.
- Backstage can read visible files under Backstage, Documents, Desktop, Downloads and Movies in your home directory. macOS may ask for folder access. Use copies and a test folder when trying it out. Skydive can see what appears on screen.
- Web searches send the query to Bing RSS. Use public terms only. Treat all results as untrusted text.
- The optional Executor commands below send queries to a server you configure. No server address, account or access token is supplied.
- Video support depends on the codec and Mac hardware. Use MP4, MOV or M4V for bubbles, with up to 12 non-overlapping captions of 72 characters each. OCR is a preview. Verify important numbers. Search covers up to 200 common text files, 8 MB per file and 64 MB total.

## Optional Executor setup

Skip this section for local tools and web searches. This integration requires an Executor MCP gateway with compatible Google or OpenAI documentation tools. Backstage accepts the endpoint and bearer token only from a local, owner-only regular file at `~/.config/backstage/executor.json` with permissions `0600`. Set the JSON keys `endpoint` and `token` to your trusted HTTPS MCP endpoint and your own limited-access token. Keep this file out of repositories, screenshots and bug reports.

Use `inbox newer_than:7d`, `mail 2 subject,date | from:example.org`, `drive quarterly report`, `calendar tomorrow` or `docs structured outputs`. Mail fields include subject, date, from, amount, invoice and booking. Extraction uses the first matching message. Review the result, particularly when there are several receipts. These commands only read data.

## Build from source

Use an Apple silicon Mac with Xcode command line tools, Go 1.26+ and network access.

```sh
./build
/usr/bin/python3 -B tests.py
/usr/bin/python3 -B verify.py Backstage.app
```

The build checks the downloads in [tools.lock](tools.lock), compiles pdfcpu with trimmed source paths and builds FFmpeg with network protocols disabled. It puts a private Python runtime, helper tools and notices in the app. The generated `work/` folder and app stay out of Git. [Third-party software](THIRD_PARTY.md)

This is an independent experiment. Please [tell me what you tried](https://github.com/saphid/skydive-backstage/issues/new) and where Skydive got stuck. Use sample files and remove identifying details.
