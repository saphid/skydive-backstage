# Tools included with Backstage

The download includes separate executables and third-party notices under Backstage.app/Contents/Resources/Notices. Upstream software retains its own licence terms. [tools.lock](tools.lock) records download URLs and checksums.

- [FFmpeg and FFprobe 8.1.4](https://ffmpeg.org/releases/ffmpeg-8.1.4.tar.xz), LGPL 2.1 or later. The release uses unmodified source and the configuration in [prepare-tools](prepare-tools). The source archive is also attached to the release. No GPL or nonfree options are enabled. These are standalone programs.
- [pdfcpu v0.16.4](https://github.com/pdfcpu/pdfcpu/tree/v0.16.4), Apache 2.0. Compiled from the Go module with source paths removed.
- [jq 1.8.2](https://github.com/jqlang/jq/releases/tag/jq-1.8.2) and [ripgrep 16.0.0](https://github.com/BurntSushi/ripgrep/releases/tag/16.0.0). See the bundled COPYING and MIT notices.
- [CPython 3.12.13](https://github.com/astral-sh/python-build-standalone/releases/tag/20260610) from Python Build Standalone. Only the interpreter and a subset of its standard library are included. See the CPython licence in Notices.

The app also uses Apple frameworks and system utilities supplied with macOS.
