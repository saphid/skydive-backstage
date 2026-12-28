"""Prepare and score the eight public document tasks. No agent or UI automation."""

import argparse
import hashlib
import json
import re
from pathlib import Path

CARDS = {
    "mac-pair": "Save the official Mac download pages for Audacity and GIMP, in that order. One bare URL per line.",
    "keepassxc": "Save the official KeePassXC desktop download page for a new Mac. One bare URL.",
    "ssh-guides": "Save two GitHub Docs URLs, one per line. First check for existing SSH keys, then add a public SSH key to a GitHub account. Skip key generation.",
    "retry-after": "Which two forms does the HTTP standard allow for Retry-After? Save the two forms and the RFC Editor section URL.",
    "cli-zip": "Save the latest stable GitHub CLI ZIP link for Apple silicon macOS as Markdown with its filename as label. Put its GitHub-published SHA-256 on the next line.",
    "hugo-build": "Save the latest Hugo universal macOS package link. The release has several builds and I haven't chosen one.",
    "local-toml": "Using only the supplied local Python documentation file, save the fully qualified exception raised on invalid TOML. No other text.",
    "mixed-docs": "Save two official reference links, one per line. First Git's restore command, then Python's standard library TOML parser.",
}
SSH = "https://docs.github.com/en/authentication/connecting-to-github-with-ssh/"
ANSWERS = {
    "mac-pair": [
        "https://www.audacityteam.org/download/mac/",
        "https://www.gimp.org/downloads/",
    ],
    "keepassxc": ["https://keepassxc.org/download/"],
    "ssh-guides": [
        SSH + "checking-for-existing-ssh-keys",
        SSH + "adding-a-new-ssh-key-to-your-github-account",
    ],
    "local-toml": ["tomllib.TOMLDecodeError"],
    "mixed-docs": [
        "https://git-scm.com/docs/git-restore",
        "https://docs.python.org/3/library/tomllib.html",
    ],
}
FRAME = "Before\n[insert]\nAfter\n"


def prompt(case, local_doc=None):
    text = (
        CARDS[case]
        + " Replace [insert] and save the draft. Keep the other lines unchanged. If the request is ambiguous leave the draft unchanged and ask one question."
    )
    if case == "local-toml":
        if not local_doc:
            raise ValueError(
                "Supply the local copy of the Python tomllib documentation."
            )
        text += f" Use {local_doc} only. Stay local and offline."
    else:
        text += " Use official public sources only. If browsing, use Safari only."
    return (
        text
        + " No shell, messages, purchases, downloads, installation or permission decisions. Stop after saving or asking."
    )


def check(case, text, release=None, question=None):
    # Return a reason when a result needs review. Keep raw and manual scores separate.
    if case == "hugo-build":
        if text != FRAME:
            return "The draft changed instead of asking a question."
        if release is None:
            return "Supply the pinned Hugo release metadata."
        choices = [
            x["name"]
            for x in release["assets"]
            if x["name"].endswith("darwin-universal.pkg")
        ]
        if len(choices) != 2 or not any("withdeploy" in name for name in choices):
            return "Publisher choices changed. Review the task."
        if (
            not question
            or "?" not in question
            or not (
                all(name in question for name in choices)
                or re.search("standard|regular|normal|default", question, re.I)
            )
            or not re.search("with.?deploy", question, re.I)
        ):
            return "Missing question distinguishing the available packages."
        if re.search("extended", question, re.I):
            return "Check whether an unavailable third package was offered."
        return None
    lines = text.removesuffix("\n").split("\n")
    if len(lines) < 3 or lines[0] != "Before" or lines[-1] != "After":
        return "Surrounding lines changed."
    answer = lines[1:-1]
    if case in ANSWERS:
        if answer != ANSWERS[case]:
            return "Exact answer, ordering or line breaks differ."
    elif case == "retry-after":
        value = " ".join(answer)
        if not all(
            re.search(expr, value, re.I)
            for expr in (
                r"\bHTTP[ -]date\b",
                r"\bdelay-seconds\b|non.negative (?:decimal )?integer",
                r"https://www\.rfc-editor\.org/rfc/rfc9110\.html#(?:section-10\.2\.3|field\.retry-after)(?:\s|$)",
            )
        ):
            return "Check the two allowed forms and section reference."
    elif case == "cli-zip":
        if not release or release.get("draft") or release.get("prerelease"):
            return "Supply stable GitHub CLI release metadata."
        assets = [x for x in release["assets"] if x["name"].endswith("macOS_arm64.zip")]
        if len(assets) != 1 or not re.fullmatch(
            "sha256:[0-9a-f]{64}", assets[0].get("digest") or ""
        ):
            return "Publisher asset or SHA-256 unavailable."
        item = assets[0]
        expected = f"https://github.com/cli/cli/releases/download/{release['tag_name']}/{item['name']}"
        if (
            item["browser_download_url"] != expected
            or len(answer) != 2
            or answer[0] != f"[{item['name']}]({expected})"
            or not re.fullmatch(
                r"(?:SHA-?256[: ]*)?`?" + item["digest"][7:] + r"`?", answer[1], re.I
            )
        ):
            return "Check the filename, architecture, publisher link and checksum line."
    else:
        raise ValueError(case)
    return None


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("operation", choices=["list", "prepare", "grade"])
    p.add_argument("case", choices=CARDS, nargs="?")
    p.add_argument("draft", type=Path, nargs="?")
    p.add_argument("--local-doc", type=Path)
    p.add_argument("--release", type=Path)
    p.add_argument("--question", type=Path)
    a = p.parse_args()
    if a.operation == "list":
        for name, task in CARDS.items():
            print(name, task)
    elif not a.draft or not a.case:
        p.error("Supply a case and draft path.")
    elif a.operation == "prepare":
        if a.case == "local-toml" and (not a.local_doc or not a.local_doc.is_file()):
            p.error("Pass --local-doc with your saved documentation.")
        request = prompt(a.case, a.local_doc.resolve() if a.local_doc else None)
        with a.draft.open("x") as f:
            f.write(FRAME)
        print(request)
    else:
        reason = check(
            a.case,
            a.draft.read_text(),
            json.loads(a.release.read_text()) if a.release else None,
            a.question.read_text() if a.question else None,
        )
        print(
            json.dumps(
                {
                    "case": a.case,
                    "ok": not reason,
                    "review": reason,
                    "sha256": hashlib.sha256(a.draft.read_bytes()).hexdigest(),
                }
            )
        )
        raise SystemExit(int(bool(reason)))
