"""Mac integration checks. Run the packaged worker in a disposable home with no PATH tools."""

import json
import shutil
import subprocess as sp
import sys
import tempfile
import time
from pathlib import Path

root = Path(__file__).resolve().parent
installed = Path(sys.argv[1]).resolve()
res = installed / "Contents/Resources"
bin = res / "bin"


def make_pdf(path, label):
    data = bytearray(b"%PDF-1.4\n")
    content = f"BT /F1 24 Tf 50 620 Td ({label}) Tj ET"
    objects = [
        "<</Type /Catalog /Pages 2 0 R>>",
        "<</Type /Pages /Count 1 /Kids [3 0 R]>>",
        "<</Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources <</Font <</F1 4 0 R>>>> /Contents 5 0 R>>",
        "<</Type /Font /Subtype /Type1 /BaseFont /Helvetica>>",
        f"<</Length {len(content)}>>\nstream\n{content}\nendstream",
    ]
    offsets = []
    for i, obj in enumerate(objects, 1):
        offsets.append(len(data))
        data.extend(f"{i} 0 obj\n{obj}\nendobj\n".encode())
    pos = len(data)
    data.extend(b"xref\n0 6\n0000000000 65535 f \n")
    for off in offsets:
        data.extend(f"{off:010} 00000 n \n".encode())
    data.extend(f"trailer\n<</Size 6 /Root 1 0 R>>\nstartxref\n{pos}\n%%EOF\n".encode())
    path.write_bytes(data)


def exercise(home):
    env = {
        "PATH": "/nonexistent",
        "HOME": str(home),
        "CFFIXED_USER_HOME": str(home),
        "LANG": "en_US.UTF-8",
    }

    def run(q, match="", success=True):
        start = time.monotonic()
        raw = sp.check_output(
            [bin / "python3.12", "-ISB", res / "worker.py"],
            input=q,
            text=True,
            env=env,
            cwd=home,
            timeout=150,
        )
        r = json.loads(raw)
        print(
            f"{time.monotonic() - start:.2f}s",
            q.replace(str(home), "~"),
            "=>",
            r["title"],
            flush=True,
        )
        assert str(home) not in raw, "Full home path exposed in response"
        assert r["ok"] == success and match in r["text"], r
        text = r["text"]
        if text.startswith("~/Backstage/"):
            return str(home / text[2:])
        return text

    versions = run("tools", "pdfcpu")
    print(versions)
    folder = home / "Backstage"
    data = folder / "data set"
    data.mkdir()
    (data / "orders.json").write_text('{"orders":[{"total":127.55}]}')
    (data / "notes.txt").write_text("North\nRed Kite 42\nWest\n")
    assert run("json orders.0.total | ~/Backstage/data set/orders.json") == "127.55"
    (data / "rates.json").write_text('{"rates":[{"512000":12.5}]}')
    run("json rates.0.512000 | ~/Backstage/data set/rates.json", "12.5")
    preview = run("peek ~/Backstage/data set", "Red Kite 42")
    assert "orders.json" in preview and "127.55" in preview
    run("json keys | ~/Backstage/data set/orders.json", "orders")
    run("json .|system | ~/Backstage/data set/orders.json", success=False)
    for op in ("find", "rg", "grep", "ripgrep"):
        run(f"{op} red kite | ~/Backstage/data set", "notes.txt:2:Red Kite 42")
    run("files NOTES | ~/Backstage/data set", "notes.txt")
    run("find other | ~/Backstage/data set", success=False)
    run("file 2 lines,unique | ~/Backstage/data set/notes.txt", "unique    3")
    run("file 2 lines | ~/Backstage/data set/notes.txt", success=False)
    for letter in "AB":
        make_pdf(folder / (letter + ".pdf"), "Report " + letter)
    combo = run("merge 2 | ~/Backstage/B.pdf | ~/Backstage/A.pdf")
    run("peek " + combo, "Report B")
    run("read 1 | " + combo, "Report B")
    run("read 2 | " + combo, "Report A")
    single = run("pages 2 | " + combo)
    run("read 1 | " + single, "Report A")
    run("pages 3 | " + combo, success=False)
    run("merge 2 | ~/Backstage/A.pdf", success=False)
    run("inbox example", "Optional connection required", success=False)
    run("calendar today", "Optional connection required", success=False)
    run("exec echo hello", "Unknown command", success=False)
    run("json orders.1.total | ~/Backstage/data set/orders.json", success=False)
    run("json orders.0.total | ~/Backstage/data set/orders.json", "127.55")
    (data / "empty.txt").write_text("")
    run("file 2 lines,words | " + str(data / "empty.txt"), "words    0")
    special = data / "Crème brûlée & chips (1).txt"
    special.write_text("Blue kite")
    run("find blue kite | " + str(special), "Blue kite")
    run("find blue kite | " + str(data), "Crème brûlée")
    run("find blue kite | " + str(data / "empty.txt"), success=False)
    image = folder / "Panel.png"
    shutil.copy(root / "assets/panel.png", image)
    run("read 1 | " + str(image), "Backstage")
    sized = run("resize 610 jpeg | " + str(image))
    dimensions = sp.check_output(
        ["/usr/bin/sips", "-g", "pixelWidth", "-g", "format", sized], text=True
    )
    assert "pixelWidth: 610" in dimensions and "format: jpeg" in dimensions
    second = run("resize 610 jpeg | " + str(image))
    assert second != sized and Path(sized).is_file(), (
        "Export replaced an existing result"
    )
    source = folder / "Source.mp4"
    shutil.copy(root / "examples/Start.mp4", source)
    run("file 3 width,height,duration | " + str(source), "960")
    summary = run("peek ~/Backstage/Source.mp4", "960")
    assert "duration" in summary and "540" in summary
    photo = run("frame 1.5 | " + str(source))
    assert Path(photo).read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    musicless = run("audio | " + str(source))
    cut = run("clip 1-3 | " + str(source))
    run("clip 3-12 | " + str(source), success=False)
    run("bubbles 2 | " + str(source) + " | 0-2 One | 1-3 Two", success=False)
    run("bubbles 1 | " + str(source) + " | 6-7 Late", success=False)
    demo = run("demo")
    assert Path(demo).is_file()
    dest = run("bubbles 3 | " + str(source) + " | 0-2 Ready? | 2-4 Set! | 4-6 Go!")
    for f, expected, kinds in [
        (musicless, 6, {"audio"}),
        (cut, 2, {"video", "audio"}),
        (dest, 6, {"video", "audio"}),
    ]:
        assert Path(f).parent.resolve() == folder, (f, folder)
        probe = json.loads(
            sp.check_output(
                [
                    bin / "ffprobe",
                    "-v",
                    "error",
                    "-show_streams",
                    "-show_format",
                    "-of",
                    "json",
                    f,
                ],
                env=env,
            )
        )
        assert {s["codec_type"] for s in probe["streams"]} == kinds
        assert abs(float(probe["format"]["duration"]) - expected) < 0.12
        sp.check_call(
            [bin / "ffmpeg", "-v", "error", "-xerror", "-i", f, "-f", "null", "-"],
            env=env,
        )
    assert demo != dest

    def frame(f, sec):
        return (
            sp.check_output(
                [
                    bin / "ffmpeg",
                    "-v",
                    "error",
                    "-ss",
                    str(sec),
                    "-i",
                    f,
                    "-frames:v",
                    "1",
                    "-c:v",
                    "png",
                    "-f",
                    "image2",
                    "-update",
                    "1",
                    str(home / "capture.png"),
                    "-y",
                ],
                env=env,
            )
            or (home / "capture.png").read_bytes()
        )

    snapshots = [frame(demo, sec) for sec in (1, 3, 5)]
    assert len(set(snapshots)) == 3, "Bubble text did not change"
    for i, word in enumerate(["Ready", "Set", "Go"]):
        (home / "capture.png").write_bytes(snapshots[i])
        read = sp.check_output(
            [bin / "readtext", home / "capture.png", "1"],
            text=True,
            env=env,
            timeout=150,
        )
        assert word.lower() in read.lower(), (i, word, read)
    assert source.read_bytes() == (root / "examples/Start.mp4").read_bytes()

    print("Passed with a fresh home, empty tool path and no Executor configuration.")


if __name__ == "__main__":
    sp.check_call(["codesign", "--verify", "--strict", "--deep", installed])
    with tempfile.TemporaryDirectory(prefix="Backstage proof ") as tmp:
        exercise(Path(tmp).resolve())
