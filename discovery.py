"""Public search support. Keep local-file operations and credentials out of this module."""

import json
import re
import sqlite3
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from contextlib import closing
from html.parser import HTMLParser

TTL = 7 * 86400
# Explicit publisher origins. No arbitrary fetches from search results or commands.
PUBLISHERS = {
    "obsproject.com",
    "handbrake.fr",
    "www.videolan.org",
    "www.audacityteam.org",
    "www.gimp.org",
    "keepassxc.org",
    "www.blender.org",
    "www.mozilla.org",
    "www.libreoffice.org",
    "www.inkscape.org",
    "inkscape.org",
    "signal.org",
    "www.rfc-editor.org",
    "git-scm.com",
    "docs.python.org",
    "developer.mozilla.org",
    "www.python.org",
    "code.visualstudio.com",
}


def public_page(url, sites):
    if (
        not isinstance(url, str)
        or len(url) > 500
        or not re.fullmatch(
            r"https://[a-z0-9.-]+/[A-Za-z0-9_./~-]*(?:#[A-Za-z0-9_.:-]+)?", url
        )
    ):
        return False
    parsed = urllib.parse.urlsplit(url)
    if (
        ".." in parsed.path
        or "//" in parsed.path
        or re.search(r"\.(?:dmg|zip|pkg|exe|tar|gz|iso|pdf|mp4)$", parsed.path, re.I)
    ):
        return False
    return parsed.netloc in PUBLISHERS or any(
        url.startswith("https://" + site + "/") for site in sites
    )


def reason(exc):
    if isinstance(exc, urllib.error.HTTPError):
        if exc.code == 429:
            return "rate limited"
        return "HTTP " + str(exc.code)
    if isinstance(exc, (TimeoutError, subprocess.TimeoutExpired)):
        return "timed out"
    if isinstance(exc, ValueError):
        return "invalid response"
    return "unavailable"


def open_catalog(home):
    parent = home / "Library/Caches/Backstage"
    parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    file = parent / "public.sqlite"
    if parent.is_symlink() or file.is_symlink():
        raise OSError("Cache unavailable")
    db = sqlite3.connect(file, timeout=1)
    db.execute("PRAGMA trusted_schema=OFF")
    db.execute(
        "CREATE VIRTUAL TABLE IF NOT EXISTS pages USING fts5(publisher UNINDEXED, title, url UNINDEXED, retrieved UNINDEXED, tokenize='porter unicode61')"
    )
    return db


def remember(home, key, rows):
    # Only canonical metadata from first-party lists. Never persist the query,
    # snippets, Firecrawl results, private file contents or release information.
    now = int(time.time())
    unique = {url: title[:180] for title, url, _ in rows if title and url}
    if not unique:
        return
    try:
        with closing(open_catalog(home)) as db, db:
            db.execute("DELETE FROM pages WHERE retrieved < ?", (now - TTL,))
            # Publisher and URL are unindexed in FTS5. Scan once for the whole batch.
            batch = list(unique.items())[:500]
            urls = [url for url, _ in batch]
            placeholders = ",".join("?" for _ in urls)
            db.execute(
                f"DELETE FROM pages WHERE publisher=? AND url IN ({placeholders})",
                (key, *urls),
            )
            db.executemany(
                "INSERT INTO pages VALUES(?,?,?,?)",
                ((key, title, url, now) for url, title in batch),
            )
            db.execute(
                "DELETE FROM pages WHERE rowid IN (SELECT rowid FROM pages ORDER BY rowid DESC LIMIT -1 OFFSET 5000)"
            )
    except (sqlite3.Error, OSError):
        pass


def cached(home, key, topic):
    parts = re.findall(r"[^\W_]+", topic.lower())
    if not parts:
        return []
    try:
        with closing(open_catalog(home)) as db:
            return db.execute(
                "SELECT title,url,'' FROM pages WHERE publisher=? AND pages MATCH ? AND retrieved>=? ORDER BY rank LIMIT 20",
                (
                    key,
                    " AND ".join('"' + p + '"' for p in parts),
                    int(time.time()) - TTL,
                ),
            ).fetchall()
    except (sqlite3.Error, OSError):
        return []


def firecrawl(fetch, query):
    req = urllib.request.Request(
        "https://api.firecrawl.dev/v2/search",
        data=json.dumps({"query": query, "limit": 5, "sources": ["web"]}).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "Backstage-Mac"},
    )
    data = json.loads(fetch(req, timeout=5))
    if not isinstance(data, dict) or not data.get("success"):
        raise ValueError("Search failed")
    return [
        (x.get("title", ""), x["url"], x.get("description", ""))
        for x in data["data"]["web"][:5]
        if isinstance(x, dict)
        and all(isinstance(x.get(k, ""), str) for k in ("title", "url", "description"))
        and x.get("url")
    ]


class Page(HTMLParser):
    """Extract a bounded text preview, same-host navigation and section headings."""

    def __init__(self, url):
        super().__init__()
        self.url = url
        self.links = []
        self.blocks = []
        self.hidden = 0
        self.anchor = None
        self.section = urllib.parse.urlsplit(url).fragment
        self.found = not self.section

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag in ("style", "script", "noscript", "svg", "template"):
            self.hidden += 1
        if self.hidden:
            return
        if self.section and self.section in (attrs.get("id"), attrs.get("name")):
            self.found = True
        if tag == "a":
            self.anchor = attrs.get("href")
            self.label = []
        if self.found and tag in (
            "h1",
            "h2",
            "h3",
            "p",
            "li",
            "div",
            "br",
            "tr",
            "pre",
        ):
            self.blocks.append("\n")

    def handle_endtag(self, tag):
        if tag in ("style", "script", "noscript", "svg", "template"):
            self.hidden = max(0, self.hidden - 1)
        if tag == "a" and self.anchor:
            try:
                target = urllib.parse.urljoin(self.url, self.anchor)
                src = urllib.parse.urlsplit(self.url)
                dest = urllib.parse.urlsplit(target)
                if (
                    dest.netloc == src.netloc
                    and dest.scheme == "https"
                    and not dest.query
                ):
                    self.links.append(
                        (
                            " ".join("".join(self.label).split())[:160],
                            target.split("#")[0],
                            "",
                        )
                    )
            except ValueError:
                pass
            self.anchor = None

    def handle_data(self, data):
        if not self.hidden:
            if self.anchor:
                self.label.append(data)
            if self.found:
                self.blocks.append(data)

    def text(self):
        lines = [" ".join(s.split()) for s in "".join(self.blocks).splitlines()]
        return "\n".join(s for s in lines if s)


def page(fetch, url, sites):
    if not public_page(url, sites):
        raise ValueError("Unsupported publisher")
    req = urllib.request.Request(
        url.split("#")[0],
        headers={"User-Agent": "Backstage-Mac", "Accept": "text/html,text/plain"},
    )
    html = fetch(req, timeout=5)
    if challenged(html):
        raise OSError("Publisher challenge")
    parsed = Page(url)
    parsed.feed(html)
    return parsed


def challenged(text):
    return any(
        x in text[:150000].lower()
        for x in (
            'id="challenge-form"',
            "cf-chl-",
            "our systems have detected unusual traffic",
            "verify you are human",
        )
    )


def ardia(home, url, sites):
    if not public_page(url, sites) or "#" in url:
        raise ValueError("Unsupported publisher")
    binary = home / ".local/bin/ardia"
    if not binary.is_file():
        raise FileNotFoundError("Ardia CLI unavailable")
    with tempfile.TemporaryDirectory(prefix="Backstage-Read-") as tmp:
        raw = subprocess.run(
            [
                binary,
                "browse",
                "read",
                "--http",
                "--data-dir",
                tmp + "/data",
                "--json",
                "--max-chars",
                "4000",
                "--idle-timeout",
                "8s",
                url,
            ],
            timeout=12,
            check=True,
            capture_output=True,
            cwd=tmp,
            env={"HOME": tmp, "ARDIA_TELEMETRY": "0", "PATH": "/usr/bin:/bin"},
        )
        obj = json.loads(raw.stdout)
        data = obj.get("data") or {}
        if (
            not obj.get("success")
            or data.get("finalUrl") != url
            or data.get("url") != url
        ):
            raise ValueError("Page changed or unavailable")
        text = data["content"]
        if not isinstance(text, str) or not text.strip() or challenged(text):
            raise ValueError("Unreadable content")
        return text[:4000]


def cask(fetch, name):
    # Only request name-derived tokens from Homebrew. A matching prefix
    # on a search-result hostname is never evidence of publisher identity.
    tokens = re.findall(r"[a-z0-9]+", name.casefold())
    if not tokens or len(tokens) > 5:
        return None
    slugs = list(dict.fromkeys(["-".join(tokens), tokens[0], tokens[0] + "-app"]))
    for slug in slugs:
        try:
            url = f"https://formulae.brew.sh/api/cask/{slug}.json"
            meta = json.loads(fetch(urllib.request.Request(url), timeout=4))
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                continue
            raise
        if not isinstance(meta, dict):
            return None
        homepage = meta.get("homepage")
        if (
            meta.get("token") != slug
            or not public_page(homepage, ())
            or meta.get("disabled")
        ):
            continue
        names = [re.findall(r"[a-z0-9]+", s.casefold()) for s in meta["name"]]
        domain = urllib.parse.urlsplit(homepage).netloc.split(".")[-2]
        ignored = {"studio", "player", "media", domain}
        if not any(
            n and n[0] == tokens[0] and not (set(tokens) - set(n) - ignored)
            for n in names
        ):
            continue
        doc = page(fetch, homepage, ())
        picks = []
        for label, link, _ in doc.links:
            path = urllib.parse.urlsplit(link).path.lower()
            if not public_page(link, ()) or not re.search(
                r"/downloads?(?:[./-]|$)", path
            ):
                continue
            if re.search(
                r"windows|android|linux|win32|win64|ios|server|source|portable", path
            ):
                continue
            if re.search(r"/downloads?(?:\.php)?/?$", path):
                picks.append((1, link))
            elif re.search(
                r"/(?:mac|macos|macosx|osx)/?$|download-macosx\.html$", path
            ):
                picks.append((2, link))
        if (
            not picks
            and re.search(r"download", doc.text(), re.I)
            and re.search(r"macOS|Mac OS X|for Mac", doc.text(), re.I)
        ):
            picks.append((0, homepage))
        if picks:
            top = max(n for n, _ in picks)
            choices = {u for n, u in picks if n == top}
            if len({u.rstrip("/") for u in choices}) == 1:
                return meta["name"][0], max(choices, key=len), homepage
    return None
