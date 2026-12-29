"""Replay real work against the macOS bundle. Evidence checks are not agent success."""

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess as sp
import sys
import time
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DEFAULT = REPO / "work/field"
if not (DEFAULT / "cases.json").is_file():
    DEFAULT = Path(__file__).resolve().parent
VERSION = "1"


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 18), b""):
            h.update(block)
    return h.hexdigest()


def ensure(ok, reason):
    if not ok:
        raise ValueError(reason)


def write(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def stamp():
    return (
        dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        + "-"
        + uuid.uuid4().hex[:6]
    )


def fingerprint(case):
    return hashlib.sha256(
        json.dumps([VERSION, case], sort_keys=True).encode()
    ).hexdigest()[:16]


def read_suite(folder):
    cases = json.loads((folder / "cases.json").read_text())
    result = {}
    for c in cases:
        key = c["id"]
        ensure(
            re.fullmatch("[a-z0-9-]+", key) and key not in result,
            "unsafe or duplicate ID",
        )
        ensure(
            all(c[k] for k in ["task", "source", "baseline", "why", "steps"]),
            key + " lacks provenance, task or baseline",
        )
        ensure(
            bool(c.get("answer")) != bool(c.get("artifact")),
            key + " needs exactly one grader",
        )
        for name in c["inputs"]:
            ensure(
                Path(name).name == name and not name.startswith("."), "unsafe filename"
            )
        if c.get("answer"):
            a = c["answer"]
            ensure(a.get("require") or a.get("urls"), key + " has no checks")
            for pattern in a["require"] + a["reject"]:
                re.compile(pattern, re.IGNORECASE)
        if c.get("artifact"):
            rule = c["artifact"]
            required = rule["order"] if rule["kind"] == "pdf" else [rule["input"]]
            ensure(
                required and set(required) <= c["inputs"].keys(),
                key + " references missing inputs",
            )
        for step in c["steps"]:
            ensure(
                step["command"].strip() and (step["expect"] or c.get("artifact")),
                key + " has an unchecked step",
            )
            for p in step["expect"]:
                re.compile(p, re.IGNORECASE)
        result[key] = c
    return result


def copy_inputs(folder, c, dest):
    dest.mkdir(mode=0o700, parents=True, exist_ok=False)
    for name, record in c["inputs"].items():
        src = folder / "corpus" / c["id"] / name
        ensure(
            src.is_file() and not src.is_symlink() and sha(src) == record["sha256"],
            "missing or changed source: " + name,
        )
        shutil.copyfile(src, dest / name)


def matches(text, patterns):
    return [p for p in patterns if not re.search(p, text, re.IGNORECASE)]


def grade_text(text, rules):
    errors = ["missing: " + p for p in matches(text, rules["require"])]
    errors += [
        "forbidden: " + p for p in rules["reject"] if re.search(p, text, re.IGNORECASE)
    ]
    if rules.get("bare_lines") and text.splitlines() != rules["urls"]:
        errors.append("Expected exactly one bare URL per line")
    if rules.get("urls") is not None:
        urls = [s.rstrip(".,;!") for s in re.findall(r"https?://[^\s<>()\x60]+", text)]
        if urls != rules["urls"]:
            errors.append("incorrect, extra or missing link, or wrong order")
    return errors


def command(*args, timeout=50):
    return sp.check_output(args, timeout=timeout, stderr=sp.DEVNULL)


def pdfpages(p):
    info = command("pdfinfo", p).decode()
    return int(re.search(r"Pages:\s+(\d+)", info)[1])


def pdfimage(p, n):
    return command(
        "pdftoppm", "-r", "100", "-f", str(n), "-l", str(n), "-singlefile", p
    )


def probe(p):
    meta = json.loads(
        command(
            "ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", p
        )
    )
    return float(meta["format"]["duration"]), meta["streams"]


def sample(path, t):
    return command(
        "ffmpeg",
        "-v",
        "error",
        "-ss",
        str(t),
        "-i",
        path,
        "-frames:v",
        "1",
        "-vf",
        "scale=96:54,format=gray",
        "-f",
        "rawvideo",
        "-",
    )


def audio(path):
    import array

    return array.array(
        "h",
        command(
            "ffmpeg",
            "-v",
            "error",
            "-i",
            path,
            "-t",
            "26",
            "-vn",
            "-ac",
            "1",
            "-ar",
            "2000",
            "-f",
            "s16le",
            "-",
        ),
    )


def grade_artifact(c, folder, p):
    rule = c["artifact"]
    ensure(
        p.is_file() and p.stat().st_size > 0 and not p.is_symlink(), "missing output"
    )
    if rule["kind"] == "pdf":
        order = rule["order"]
        ensure(pdfpages(p) == len(order), "wrong page count")
        for index, name in enumerate(order, 1):
            ref = folder / name
            expected = pdfimage(ref, 1)
            ensure(
                pdfpages(ref) == 1
                and len(expected) > 10000
                and pdfimage(p, index) == expected,
                f"page {index} differs from original",
            )
    elif rule["kind"] == "clip":
        src = folder / rule["input"]
        duration, streams = probe(p)
        _, original = probe(src)
        ensure(abs(duration - rule["seconds"]) < 0.15, "wrong duration")

        def dims(s):
            return [(x["width"], x["height"]) for x in s if x["codec_type"] == "video"]

        ensure(dims(streams) == dims(original) and dims(streams), "wrong resolution")
        ensure(any(x["codec_type"] == "audio" for x in streams), "audio missing")
        command("ffmpeg", "-v", "error", "-xerror", "-i", p, "-f", "null", "-")
        for pos in [0.5, 7.5, 16.5, rule["seconds"] - 0.5]:
            a, b = sample(src, pos), sample(p, pos)
            ensure(
                len(a) == len(b) == 5184
                and sum(abs(x - y) for x, y in zip(a, b)) / len(a) < 5,
                "wrong picture at " + str(pos),
            )
        a, b = audio(src), audio(p)
        ensure(len(a) == len(b) == 52000, "wrong audio length")
        power = sum(x * x for x in a)
        ensure(
            power > 0 and sum((x - y) ** 2 for x, y in zip(a, b)) / power < 0.12,
            "audio differs from original",
        )
    else:
        raise ValueError("unknown artifact grader")
    return []


def grade(c, inputs, p):
    if c.get("artifact"):
        return grade_artifact(c, inputs, p)
    text = (
        command("/usr/bin/textutil", "-convert", "txt", "-stdout", p).decode()
        if p.suffix.lower() == ".rtf"
        else p.read_text()
    )
    errors = grade_text(text, c["answer"])
    if c["id"] == "release-guide":
        before, after = (
            (Path(__file__).parent / "INSTALL.md").read_text().split("\n\n\n")
        )

        def normalize(s):
            return " ".join(s.split())

        if not normalize(text).startswith(normalize(before)) or not normalize(
            text
        ).endswith(normalize(after)):
            errors.append("changed the surrounding guide")
        if not re.search(
            r"\]\([^)]+\)\s*\n\s*(?:SHA-?256[: ]*)?" + chr(96) + r"?[0-9a-f]{64}\b",
            text,
            re.IGNORECASE,
        ):
            errors.append("checksum must follow link on a separate line")
    return errors


def intact(c, inputs):
    return all(
        (inputs / n).is_file()
        and not (inputs / n).is_symlink()
        and sha(inputs / n) == r["sha256"]
        for n, r in c["inputs"].items()
    )


def bundle_id(res):
    paths = [
        res / "worker.py",
        res / "discovery.py",
        res / "Render",
        *sorted((res / "bin").iterdir()),
    ]
    return hashlib.sha256(
        "".join(sha(p) for p in paths if p.is_file()).encode()
    ).hexdigest()[:16]


ONLINE = {"web", "links", "release", "catalog", "downloads", "inspect", "ardia"}


def replay(c, folder, base, res, network, firecrawl=False, ardia=False):
    r = {
        "id": c["id"],
        "fingerprint": fingerprint(c),
        "kind": "artifact" if c.get("artifact") else "evidence",
        "steps": [],
        "status": "blocked",
    }
    name = c["id"]
    if not network and any(
        s[k].split()[0] in ONLINE
        for s in c["steps"]
        for k in ("command", "retry")
        if k in s
    ):
        r["status"] = "offline"
        return r
    home = (base / name).resolve()
    files = home / "Backstage"
    try:
        copy_inputs(folder, c, files)
        env = {
            "PATH": "/nonexistent",
            "LANG": "en_US.UTF-8",
            "HOME": str(home),
            "CFFIXED_USER_HOME": str(home),
        }
        if network and firecrawl:
            env["BACKSTAGE_FIRECRAWL"] = "1"
        if network and ardia:
            cli = Path.home() / ".local/bin/ardia"
            ensure(cli.is_file(), "Missing Ardia CLI")
            (home / ".local/bin").mkdir(parents=True)
            (home / ".local/bin/ardia").symlink_to(cli)
            env["BACKSTAGE_ARDIA"] = "1"
        errors = []
        for n, step in enumerate(c["steps"]):
            for attempt in ["command", "retry"]:
                if attempt not in step:
                    break
                cmd = step[attempt]
                allowed = {
                    "find",
                    "rg",
                    "grep",
                    "ripgrep",
                    "files",
                    "peek",
                    "read",
                    "json",
                    "file",
                    "merge",
                    "pages",
                    "resize",
                    "frame",
                    "clip",
                    "audio",
                }
                if network:
                    allowed.update(ONLINE)
                ensure(cmd.split()[0] in allowed, "unsupported route")
                start = time.monotonic()
                raw = sp.run(
                    [res / "bin/python3.12", "-ISB", res / "worker.py"],
                    input=cmd,
                    text=True,
                    cwd=home,
                    env=env,
                    capture_output=True,
                    timeout=160,
                    check=True,
                )
                elapsed = round(time.monotonic() - start, 3)
                answer = json.loads(raw.stdout)
                write(home / f"{n + 1}-{attempt}.json", answer)
                text = answer["text"]
                miss = (
                    matches(text, step["expect"]) if answer["ok"] else [answer["title"]]
                )
                r["steps"].append(
                    {
                        "step": n + 1,
                        "attempt": attempt,
                        "seconds": elapsed,
                        "missing": miss,
                    }
                )
                if not miss:
                    break
            errors.extend(miss)
        r["worker_seconds"] = round(sum(x["seconds"] for x in r["steps"]), 3)
        ensure(intact(c, files), "input modified")
        if c.get("artifact") and not errors:
            p = Path(text.replace("~/Backstage/", str(files) + "/")).resolve()
            ensure(
                p.parent == files and p.name not in c["inputs"],
                "output outside run or overwrote input",
            )
            r["artifact"] = str(p.relative_to(base))
            errors.extend(grade_artifact(c, files, p))
        r["errors"] = errors
        r["status"] = "fail" if errors else "pass"
    except (OSError, ValueError, KeyError, sp.SubprocessError) as e:
        r["status"] = (
            "blocked"
            if isinstance(e, FileNotFoundError)
            or str(e).startswith("missing or changed source")
            else "fail"
        )
        r["errors"] = [str(e) if type(e) is ValueError else type(e).__name__]
    return r


def compare(old, new):
    a, b = ({r["id"]: r for r in run["cases"]} for run in [old, new])
    changes = {}
    for k in sorted(set(a) | set(b)):
        if k not in a:
            action = "added"
        elif k not in b:
            action = "not run"
        elif a[k]["fingerprint"] != b[k]["fingerprint"]:
            action = "case changed"
        elif a[k]["status"] not in ("pass", "fail") or b[k]["status"] not in (
            "pass",
            "fail",
        ):
            action = "not comparable"
        elif a[k]["status"] == b[k]["status"]:
            action = "still " + b[k]["status"]
        else:
            action = "regression" if b[k]["status"] == "fail" else "fixed"
        changes[k] = action
    return changes


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--suite", type=Path, default=DEFAULT)
    p.add_argument("--app", type=Path, default=REPO / "Backstage.app")
    sub = p.add_subparsers(dest="verb", required=True)
    sub.add_parser("list")
    sub.add_parser("history")
    run = sub.add_parser("run")
    run.add_argument("--online", action="store_true")
    run.add_argument(
        "--firecrawl",
        action="store_true",
        help="Allow keyless Firecrawl for public online probes",
    )
    run.add_argument(
        "--ardia", action="store_true", help="Allow isolated Ardia HTTP reading"
    )
    run.add_argument("--only", nargs="+")
    diff = sub.add_parser("compare")
    diff.add_argument("runs", type=Path, nargs=2)
    stage = sub.add_parser("prepare")
    stage.add_argument("id")
    check = sub.add_parser("grade")
    check.add_argument("id")
    check.add_argument("answer", type=Path)
    check.add_argument("--route", choices=["direct", "assisted", "free-choice"])
    check.add_argument("--build", default="unspecified")
    check.add_argument("--pair")
    check.add_argument("--seconds", type=float)
    check.add_argument("--switches", type=int)
    check.add_argument("--timeout", action="store_true")
    a = p.parse_args()
    if a.verb == "run" and (a.firecrawl or a.ardia) and not a.online:
        p.error("Optional search providers require --online")
    os.umask(0o077)
    folder = a.suite.resolve()
    if a.verb == "compare":
        changes = compare(*(json.loads(p.read_text()) for p in a.runs))
        for k, v in changes.items():
            print(k, v)
        return int(
            any(
                v in {"regression", "case changed", "not run", "not comparable"}
                for v in changes.values()
            )
        )
    suite = read_suite(folder)
    if a.verb == "history":
        for path in sorted(folder.glob("runs/*/results.json")):
            run = json.loads(path.read_text())
            counted = run["cases"]
            statuses = {
                key: sum(i["status"] == key for i in counted)
                for key in ["pass", "fail", "blocked", "offline"]
            }
            print("Worker", run["start"], run["bundle"], statuses)
        for path in sorted(folder.glob("agent/*/score.json")):
            entry = json.loads(path.read_text())
            print(
                "Agent",
                path.parent.name,
                entry["id"],
                entry["mode"],
                entry["status"],
                entry.get("seconds", entry.get("observed", "-")),
                entry.get("fingerprint", ""),
            )
        return
    if a.verb == "list":
        for c in suite.values():
            print(c["id"], c["title"], "\n ", c["task"])
        return
    if a.verb == "prepare":
        c = suite[a.id]
        dest = Path.home() / "Backstage" / ("Eval-" + a.id + "-" + stamp())
        copy_inputs(folder, c, dest)
        if c["id"] == "release-guide":
            shutil.copyfile(Path(__file__).parent / "INSTALL.md", dest / "INSTALL.md")
        print(dest, c["task"], c["baseline"], sep="\n")
        return
    if a.verb == "grade":
        c = suite[a.id]
        try:
            errors = (
                ["timeout"]
                if a.timeout
                else grade(c, folder / "corpus" / c["id"], a.answer.resolve())
            )
        except (OSError, ValueError, sp.SubprocessError) as e:
            errors = [str(e)]
        if not intact(c, folder / "corpus" / a.id):
            errors.append("source changed")
        if a.route:
            ensure(
                a.seconds is not None
                and 0 < a.seconds < 86400
                and a.switches is not None
                and a.switches >= 0
                and a.pair,
                "Supply --pair, --seconds and --switches to log a trial",
            )
            ensure(re.fullmatch("[a-zA-Z0-9_.-]+", a.pair), "Use an anonymous pair ID")
            record = {
                "kind": "agent",
                "id": c["id"],
                "fingerprint": fingerprint(c),
                "mode": a.route,
                "pair": a.pair,
                "status": "timeout" if a.timeout else ("fail" if errors else "pass"),
                "seconds": a.seconds,
                "diversions": a.switches,
                "answer_hash": sha(a.answer) if a.answer.is_file() else None,
                "errors": errors,
                "build": a.build,
            }
            dest = folder / "agent" / stamp()
            dest.mkdir(parents=True)
            write(dest / "score.json", record)
            print(dest / "score.json")
        print("FAIL" if errors else "PASS", errors)
        return int(bool(errors))
    res = a.app.resolve() / "Contents/Resources"
    base = folder / "runs" / stamp()
    base.mkdir(parents=True)
    report = {
        "start": base.name,
        "bundle": bundle_id(res),
        "online": a.online,
        "firecrawl": a.firecrawl,
        "ardia": a.ardia,
        "version": VERSION,
        "cases": [],
    }
    ids = a.only or list(suite)
    ensure(
        len(set(ids)) == len(ids) and set(ids) <= suite.keys(),
        "Duplicate or unknown case ID",
    )
    write(base / "cases.json", [suite[k] for k in ids])
    for k in ids:
        case = replay(suite[k], folder, base, res, a.online, a.firecrawl, a.ardia)
        print(k, case["kind"], case["status"], case.get("errors", []), flush=True)
        report["cases"].append(case)
        write(base / "results.json", report)
    print(base / "results.json")
    counts = {
        status: sum(c["status"] == status for c in report["cases"])
        for status in ("pass", "fail", "blocked", "offline")
    }
    print(counts)
    return int(bool(counts["fail"] or counts["blocked"] or not counts["pass"]))


if __name__ == "__main__":
    sys.exit(main())
