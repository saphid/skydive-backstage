# Backstage for Skydive

Skydive can look something up without covering your work with a browser or Finder window. Press **Control + Option + B** and a small panel appears over the app you’re using. Skydive can search the web, check a local file and put both answers straight into your document. You can use the panel yourself, too.

[**Download for Apple silicon**](https://github.com/saphid/skydive-backstage/releases/latest) · [Skydive instructions](Skydive.txt) · [Try the tests](TESTING.md)

Download **Backstage-Apple-Silicon.zip** from the latest release and unzip it. Quit any older copy, then move **Backstage.app** into Applications. You can also [build from source](#build-from-source).

## See recent activity

When upgrading to 1.5, replace the previous Backstage section of your Skydive instructions with [the new version](Skydive.txt). It tells Skydive how to queue work and label each action.

Each command shows its tool and purpose in the lower-right corner of the screen. The status icon indicates running, completed, needs a choice or failed. After 12 seconds the panel shrinks to one line. Use the chevron to see the last five actions and their start times. The close button hides it until the next command. Right-click the menu bar icon to reopen the list, clear it, or turn off **Show activity on screen**. Turning it off clears the list.

To explain the goal, put a short label before a command. For example, `[Check the installer] release cli/cli | macOS_arm64.zip`. Skydive can supply this label too. The panel removes it before the worker runs. Without a label Backstage shows a description of the tool. It only sees commands run in Backstage, so it cannot describe what Skydive did in other apps.

Use a public-safe label up to 52 characters long. It is visible to anyone who can see your screen. The list stays in memory until cleared or the app quits. It contains the tool, purpose, timing and status. File paths, raw arguments and results are excluded. A help lookup can show recognised publisher names. The separate public article catalogue has its own retention settings.

## Send independent commands together

Press **Return** after each command. The field clears immediately, so you can start the next request. Backstage runs up to three at once and queues the rest. Submit dependent steps only after the input they need has finished. To run a single worker, quit Backstage and launch it with `open -a Backstage --args --serial`. This keeps the queue and runs one command at a time. A normal relaunch restores three workers. Lookups inside a single command can still run together.

~~~text
[Find installers] downloads HandBrake | VLC | GIMP
[Check account help] links Reddit change username
[Verify the release] release cli/cli | macOS_arm64.zip
~~~

The panel keeps replies in submission order even when they finish out of order. Scroll through the previews or open the **Results** menu. Commands below use the numbers displayed next to each request.

| Command | What it does |
|---|---|
| `#2` | Show the full second result. Use `pick` or `retry` here to resolve a help-link batch. |
| `all` | Return to the overview. |
| `copy 2` | Copy only the successful second result and hide the panel. Pending, failed and incomplete results cannot be copied this way. |
| `cancel waiting` | Remove requests that have not started. Running jobs continue. |
| `clear` | Discard finished replies, including unresolved choices. Does not delete exported files. |

**Escape** and app switching hide the panel. Results are still available when you reopen it. They stay in memory until you clear them or quit. Clear sensitive results before sharing your screen. The small activity log is separate and never displays the result text.

## Try it in TextEdit

1. Launch Backstage on an Apple silicon Mac with macOS 14 or newer. The build is ad hoc signed and has not been notarized by Apple. macOS may ask you to approve it.
2. Add [Skydive.txt](Skydive.txt) to your Skydive custom instructions in ChatGPT settings. Replace any previous Backstage instructions. Keep the app running.
3. Save a blank TextEdit document as **Support links.txt**. Leave the source pages closed. Give Skydive this request.

> Find the official help pages for the YouTube Shorts feed limit and Reddit autoplay. Save both canonical links in the open document, one per line.

To try it yourself, press **Control + Option + B**, type `links YouTube Shorts feed limit | Reddit autoplay` and press Return. Check the domains in the result. Press **Shift + Command + C** to copy the links and return to your document, then paste. Backstage only offers Copy & hide for a successful result. If articles tie, Backstage shows choices. Type `pick 1 2` to select article 2 for the first topic, or `retry 1 YouTube more specific terms` to refine just that topic. Use the same publisher. Ready links stay in order. The full batch can be copied once every item is resolved. If several requests are visible, select the relevant result number before refining it.

For local work, try `peek ~/Movies/Project` on a small project folder. It shows the visible filenames and sizes, text previews, text from images or the first PDF page, and video dimensions and durations. Use `rg invoice | ~/Movies/Project` to search text before opening files. `rg`, `grep`, `ripgrep` and `find` all use the bundled ripgrep for case-insensitive literal matches, with relative filenames and line numbers. These commands do not accept shell options or regular expressions. To locate files by name only, use `files invoice | ~/Movies/Project` on a specific subfolder. This returns up to twelve relative paths without reading contents. Both folder searches skip hidden entries and symlinks. When the preview contains a single complete TXT or Markdown file, **Shift + Command + L** copies the lines containing HTTP or HTTPS links and hides the panel. Check the lines before pasting. OCR and truncated previews do not offer this shortcut.

![Backstage showing a value looked up in a sample JSON file](assets/panel.png)

**Command + Return** sends a request and hides the panel while work continues. Reopen it to check the results. If the shortcut is in use, use the menu bar icon. Right-click it to quit.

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
| Search filenames | `files invoice \| ~/Documents/Notes` |
| Find literal text or count lines | `rg exact phrase \| ~/Documents/Notes` · `file 2 lines,unique \| ~/Downloads/events.txt` |
| Inspect JSON | `json keys \| ~/Downloads/orders.json` · `json orders.0.total \| ~/Downloads/orders.json` |
| Make prefixed copies of four files | `prefix trip- \| 4 \| ~/Backstage/Picks` |
| Preview a file or project folder | `peek ~/Movies/Project` |
| Search the public web | `web Sydney Opera House` · `web Gmail help filters` |
| Get up to four official help links in order | `links YouTube Shorts feed limit \| Reddit autoplay` |
| Find official Mac download pages | `downloads OBS Studio \| HandBrake \| VLC` |
| Read approved public pages in the panel | `inspect https://www.videolan.org/vlc/` |
| Collect public help titles on this Mac | `catalog youtube settings` |
| Read directly with the optional Ardia CLI | `ardia https://www.videolan.org/vlc/` |
| Get a Markdown link and SHA-256 from the latest public GitHub release | `release owner/repo \| .zip` |

The help search recognises YouTube, Gmail, Chrome, Android, Drive, Reddit, Apple, Microsoft, GitHub and Firefox. Give each topic one publisher. Search results vary by provider and availability. The app checks the publisher domain, ranks article titles and strips tracking parameters. It does not fetch the articles or guarantee their contents. A public release lookup needs a unique filename suffix and a SHA-256 published by GitHub. Verify downloads independently.

Try [orders.json](examples/orders.json) or the [original sample clip](examples/Start.mp4). The number before a field list, file list or bubble list is an independent check. If you request two fields and supply only one, the app stops. It can't tell if you omitted a field from both the count and the list.

## Search options in 1.4

Right-click the Backstage menu bar icon to switch on **Firecrawl Cloud** or **Ardia HTTP** separately. Both start off. Neither is required for local commands. The panel runs one command at a time and batches up to four lookups.

- **Local catalogue.** Help queries check an on-device SQLite index first. First-party directories, Reddit and GitHub Docs can populate it. To refresh a portion of a Google help directory, run `catalog` followed by youtube, gmail, chrome, android or drive and an optional topic. It follows at most twelve directory pages and stops on a provider error. Coverage depends on the publisher. The index stores up to 5,000 titles, canonical URLs, publishers and timestamps. Entries older than seven days are excluded. Quit Backstage and remove `~/Library/Caches/Backstage/public.sqlite` to clear it.
- **Mac software.** Backstage gets cask metadata from Homebrew and checks download links on supported publisher sites. It does not install Homebrew or download installers. Unverified matches need manual review. Check product and architecture before downloading.
- **Firecrawl.** When enabled, the app can send public terms to the [keyless cloud search API](https://docs.firecrawl.dev/rate-limits) after a local miss. For publishers without a direct search API it may be the first remote provider. This uses the shared IP quota. It sends neither API keys nor scraped content. Backstage does not store Firecrawl responses in the catalogue.
- **Reading pages.** `inspect` extracts text from up to four approved HTTPS links, separated by pipes. The built-in reader refuses redirects and query strings. A fragment can select a section. With [Ardia](https://github.com/ardia-browser/plugins) installed at `~/.local/bin/ardia`, enabling its option allows HTTP-only retries on unreadable pages. Use `ardia URL` to request it directly. It runs with temporary home and data directories, without a browser profile or tabs. Ardia may make additional requests to read a site. Redirected results are discarded. See [the publisher list](discovery.py) and [supported help sites](worker.py) for coverage.

## Privacy and limitations

- Local tools work offline. Backstage has no analytics, persistent command history or shell prompt. Outputs are new files in `~/Backstage`. Originals stay in place. Exports may retain source metadata. Check it before sharing.
- Backstage can read visible files under Backstage, Documents, Desktop, Downloads and Movies in your home directory. macOS may ask for folder access. Use copies and a test folder when trying it out. Skydive can see what appears on screen.
- Use public terms only. General `web` queries use Bing RSS. Download queries may also use Homebrew and publisher websites. A poor download search can retry with just the product name. `links` and recognised `web` help queries use Reddit Help or GitHub Docs directly for those publishers and DuckDuckGo Lite with a publisher restriction for others. Google products can also check the official help directory and up to two linked topics. A miss can fall back to Bing or the optional providers described above. `release` sends the repository name to api.github.com. These lookups use no Executor credentials. Treat results as untrusted text.
- `peek` works offline on one file or up to six visible files directly inside a project folder. It skips nested folders and symbolic links in listings. Large text is truncated. Inspect the original before relying on a preview. Copy & hide writes to the system clipboard only when requested.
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
