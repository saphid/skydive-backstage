"""One typed request per process. No shell or user-selected RPC endpoints."""

import datetime as dt
import json
import os
import re
import shutil
import stat
import subprocess as sp
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import discovery as d

HOME = Path.home()
TOOLBIN = Path(__file__).resolve().parent / "bin"
TOOLS = {
    "mail": "tools.google.gmail_messages_search",
    "body": "tools.google.gmail_message_get",
    "drive": "tools.google.drive_search",
    "calendar": "tools.google.calendar_events",
    "docs": 'tools["openai-developer-docs"].search_openai_docs',
}


class Problem(Exception):
    pass


class Challenge(Problem):
    pass


def check(ok, message):
    if not ok:
        raise Problem(message)


class Redirect(Problem):
    def __init__(self, location):
        super().__init__("Service redirected. No data forwarded.")
        self.location = location


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise Redirect(args[-1] if args else None)


def fetch(req, session=None, *, timeout=15):
    with urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect).open(
        req, timeout=timeout
    ) as response:
        if session is not None and response.headers.get("Mcp-Session-Id"):
            session["Mcp-Session-Id"] = response.headers["Mcp-Session-Id"]
        blob = response.read(3_000_001)
    check(len(blob) <= 3_000_000, "Response too large. Narrow your search.")
    return blob.decode("utf-8")


def executor_config():
    file = HOME / ".config/backstage/executor.json"
    check(
        file.is_file() and not file.is_symlink(),
        "Optional connection required. See Executor setup in the guide.",
    )
    mode = file.stat()
    check(
        mode.st_uid == os.getuid() and stat.S_IMODE(mode.st_mode) == 0o600,
        "Use a private configuration file owned by you with mode 0600.",
    )
    try:
        data = json.loads(file.read_text())
        endpoint = data["endpoint"]
        parts = urllib.parse.urlsplit(endpoint)
        token = data["token"]
        check(
            parts.scheme == "https"
            and parts.hostname
            and not parts.username
            and not parts.password
            and not parts.query
            and not parts.fragment
            and all(c.isprintable() and not c.isspace() for c in endpoint),
            "Use an HTTPS endpoint without embedded credentials or a query.",
        )
        check(
            isinstance(token, str) and re.fullmatch(r"[!-~]+", token),
            "Check the Executor token format.",
        )
        return endpoint, token
    except (KeyError, ValueError, TypeError, AttributeError):
        raise Problem("Check the private Executor configuration file.")


def rpc(tool, args):
    endpoint, token = executor_config()
    packet = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {
            "name": "call",
            "arguments": {"calls": {"path": TOOLS[tool], "input": args}},
        },
    }
    headers = {
        "Authorization": "Bearer " + token,
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }

    def post(msg):
        raw = fetch(
            urllib.request.Request(
                endpoint, data=json.dumps(msg).encode(), headers=headers
            ),
            headers,
        )
        if "id" not in msg:
            return
        if not raw.lstrip().startswith("{"):
            raw = next(
                (
                    line[5:]
                    for line in raw.splitlines()
                    if line.startswith("data:") and '"id"' in line
                ),
                "",
            )
        return json.loads(raw)

    try:
        initial = post(
            {
                "jsonrpc": "2.0",
                "method": "initialize",
                "id": 0,
                "params": {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {},
                    "clientInfo": {"name": "Backstage", "version": "1.5.0"},
                },
            }
        )
        headers["MCP-Protocol-Version"] = initial["result"]["protocolVersion"]
        post({"jsonrpc": "2.0", "method": "notifications/initialized"})
        return post(packet)
    finally:
        if "Mcp-Session-Id" in headers:
            try:
                fetch(
                    urllib.request.Request(endpoint, headers=headers, method="DELETE")
                )
            except Exception:
                pass


def remote(tool, **args):
    packet = rpc(tool, args)
    action = packet.get("result", {}).get("structuredContent", {})
    check(
        action.get("status") not in ("approval-required", "input-required"),
        "Executor needs attention. Open Executor to review.",
    )
    result = action.get("execution", {}).get("value") or {}
    check(
        result.get("ok") and result.get("path") == TOOLS[tool],
        "Executor could not complete that lookup. Check the connection.",
    )
    data = result["value"]
    check(
        not data.get("isError"),
        "Lookup declined. Check your query and Executor access.",
    )
    return data.get("structuredContent") or json.loads(data["content"][0]["text"])


def clean(value, limit=180):
    value = " ".join(str(value or "").split())
    return value if len(value) <= limit else value[: limit - 1] + "…"


def output(title, text, ok=True):
    return {"title": title, "text": text, "ok": ok}


def listings(title, rows):
    if not rows:
        return output("No matches", "Try a broader search.", False)
    return output(title + "  ·  " + str(len(rows)) + " shown", "\n\n".join(rows))


# These are publisher boundaries, never article IDs or answers. Only the fixed
# search providers are contacted. A search result is data, never a request.
HELP_SITES = {
    "youtube": "support.google.com/youtube",
    "gmail": "support.google.com/mail",
    "chrome": "support.google.com/chrome",
    "android": "support.google.com/android",
    "drive": "support.google.com/drive",
    "reddit": "support.reddithelp.com",
    "apple": "support.apple.com",
    "microsoft": "support.microsoft.com",
    "github": "docs.github.com",
    "firefox": "support.mozilla.org",
}
STOP_WORDS = set(
    "a an and the to for on of in is how i do my with or official help support page pages guide guides".split()
)


def words(text):
    tokens = set(re.findall(r"[^\W_]+", text.casefold())) - STOP_WORDS
    tokens = {
        {
            "merging": "merge",
            "closing": "close",
            "adding": "add",
            "checking": "check",
            "creating": "create",
            "deleting": "delete",
            "opening": "open",
            "reverting": "revert",
            "videos": "video",
        }.get(t, t)
        for t in tokens
    }
    return {
        t[:-1]
        if len(t) >= 5 and t.endswith("s") and not t.endswith(("ss", "os"))
        else t
        for t in tokens
    }


def check_public(q):
    check(
        not re.search(
            r"(?:^|\s)(?:~/|/|file:|(?:https?://)?(?:localhost|127\.0\.0\.1)\b)|\S+@\S+|(?:token|password|api[_-]?key)\s*[:=]",
            q,
            re.I,
        ),
        "Use public search terms only. For local files, use peek or find.",
    )


def help_query(q):
    check_public(q)
    tokens = re.findall(r"[^\W_]+", q)
    publishers = {k.casefold() for k in tokens} & HELP_SITES.keys()
    check(
        len(publishers) == 1,
        "Start each topic with one publisher: " + ", ".join(HELP_SITES),
    )
    key = publishers.pop()
    topic = " ".join(k for k in tokens if k.casefold() not in STOP_WORDS | {key})
    check(topic, "Include a help topic after the publisher.")
    return key, topic


class SearchLinks(HTMLParser):
    def __init__(self, source="duckduckgo"):
        super().__init__()
        self.source = source
        self.rows = []
        self.target = None

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            a = dict(attrs)
            href = a.get("href") or ""
            classes = (a.get("class") or "").split()
            self.target = None
            if self.source == "google" and re.match(
                r"^/[a-z]+/(?:answer|topic)/[0-9]+", href
            ):
                self.target = "https://support.google.com" + href
            elif (
                self.source == "github"
                and "search-result-link" in classes
                and href.startswith("/en/")
            ):
                self.target = "https://docs.github.com" + href
            elif self.source == "duckduckgo" and "result-link" in classes:
                self.target = href
            self.label = []

    def handle_data(self, data):
        if self.target:
            self.label.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self.target:
            url = self.target
            if url.startswith(("//duckduckgo.com/l/?", "https://duckduckgo.com/l/?")):
                url = urllib.parse.parse_qs(url.partition("?")[2]).get("uddg", [""])[0]
            self.rows.append(("".join(self.label), url, ""))
            self.target = None


def web_fetch(base, params):
    req = urllib.request.Request(
        base + "?" + urllib.parse.urlencode(params),
        headers={"User-Agent": "Backstage-Mac"},
    )
    body = fetch(req, timeout=4)
    if d.challenged(body):
        raise Challenge("Publisher verification required.")
    return body


def bing(q):
    feed = ET.fromstring(
        web_fetch(
            "https://www.bing.com/search",
            {"q": q, "format": "rss", "setlang": "en", "cc": "AU"},
        )
    )
    return [
        (
            x.findtext("title") or "",
            x.findtext("link") or "",
            x.findtext("description") or "",
        )
        for x in feed.findall("./channel/item")[:20]
    ]


def index_publisher(key, focus):
    site = HELP_SITES[key]
    root = "https://" + site
    todo = [root + "/"]
    related = set()
    done = set()
    count = set()
    start = time.monotonic()
    failed = False
    while todo and len(done) < 12 and time.monotonic() - start < 20:
        url = todo.pop(0)
        if url in done:
            continue
        done.add(url)
        parser = SearchLinks("google")
        try:
            parser.feed(web_fetch(url, {"hl": "en"}))
        except (OSError, Problem, ValueError):
            failed = True
            break
        articles = trusted_rows(key, parser.rows)
        d.remember(HOME, key, articles)
        count.update(a[1] for a in articles)
        for label, link, _ in parser.rows:
            path = link.split("?")[0]
            if (
                re.fullmatch(re.escape(root) + r"/topic/[0-9]+", path)
                and path not in done
                and path not in todo
            ):
                if focus and (url in related or words(label) & words(focus)):
                    related.add(path)
                    todo.insert(0, path)
                else:
                    todo.append(path)
    return output(
        "Public catalogue  ·  " + key,
        f"{len(count)} article links seen across {len(done)} pages. Local entries expire after seven days."
        + (" Publisher unavailable." if failed else ""),
        bool(count),
    )


def google_directory(site, topic):
    """Read public Help navigation only. Never visit an arbitrary result URL."""
    product = site.split("/")[1]
    wanted = words(topic)
    root = f"https://support.google.com/{product}/"

    def page(section):
        parser = SearchLinks("google")
        parser.feed(web_fetch(root + section, {"hl": "en"}))
        return parser.rows

    rows = page("")
    topics = {}
    for title, url, _ in rows:
        match = re.fullmatch(
            rf"https://support\.google\.com/{product}/topic/([0-9]+)(?:\?.*)?", url
        )
        if match:
            label = words(title)
            hits = len(label & wanted)
            if hits:
                topics["topic/" + match[1]] = hits / len(label)
    if not any(
        wanted <= words(title) and article_url(url, site) for title, url, _ in rows
    ):
        for section in sorted(topics, key=topics.get, reverse=True)[:2]:
            rows.extend(page(section))
            if any(
                wanted <= words(title) and article_url(url, site)
                for title, url, _ in rows
            ):
                break
    return rows


def publisher_rows(key, topic):
    if key == "github":
        parser = SearchLinks("github")
        parser.feed(web_fetch("https://docs.github.com/en/search", {"query": topic}))
        return parser.rows
    if key == "reddit":
        data = json.loads(
            web_fetch(
                "https://support.reddithelp.com/api/v2/help_center/articles/search.json",
                {"query": topic, "locale": "en-us"},
            )
        )
        return [(x["title"], x["html_url"], "") for x in data["results"][:20]]
    parser = SearchLinks()
    parser.feed(
        web_fetch(
            "https://lite.duckduckgo.com/lite/",
            {"q": f"site:{HELP_SITES[key]} {topic}"},
        )
    )
    return parser.rows


def article_url(url, site):
    # Rebuild from a known host and a plain article path. Drop language,
    # tracking and redirect parameters. Never accept community threads.
    host, _, product = site.partition("/")
    if (
        not isinstance(url, str)
        or not url.startswith("https://" + host + "/")
        or not url.isprintable()
    ):
        return None
    path = urllib.parse.urlsplit(url).path
    if (
        not re.fullmatch(r"/[a-zA-Z0-9_./~-]{1,350}", path)
        or ".." in path
        or "//" in path
    ):
        return None
    if product and not re.fullmatch(f"/{product}/answer/[0-9]+", path):
        return None
    if host == "support.reddithelp.com" and not re.fullmatch(
        r"/hc/en-us/articles/[0-9]+(?:-[\w-]+)?", path
    ):
        return None
    if host == "docs.github.com" and (
        not path.startswith("/en/") or len(path.split("/")) < 4
    ):
        return None
    if len(path.strip("/")) < 4:
        return None
    return "https://" + host + path


def rank_results(rows, query, site=None):
    wanted = words(query)
    best = {}
    for title, url, description in rows:
        if site:
            url = article_url(url, site)
        if (
            not url
            or not re.fullmatch(r"https://[a-zA-Z0-9.-]+/[^\s<>]*", url)
            or len(url) > 500
        ):
            continue
        primary = (
            words(title) if site else words(title + " " + urllib.parse.unquote(url))
        )
        hits = len(wanted & primary)
        coverage = len(wanted & (primary | words(description)))
        product = wanted - {"download", "mac", "macos", "windows", "linux"}
        if "download" in wanted and product and not (product & primary):
            continue
        if site and hits * 3 < len(wanted) * 2:
            continue
        if wanted and (not hits or coverage * 2 < len(wanted)):
            continue
        score = hits * 3 + coverage
        if site:
            if primary == wanted:
                score += 1
            if (primary - wanted) & {
                "queue",
                "automatically",
                "automatic",
                "viewer",
                "troubleshoot",
            }:
                score -= 2
        if url not in best or score > best[url][0]:
            best[url] = (score, clean(title, 100), url, clean(description, 140))
    return sorted(best.values(), key=lambda row: -row[0])


def trusted_rows(key, rows):
    site = HELP_SITES[key]
    return [
        (clean(t, 160), url, "")
        for t, u, _ in rows
        if t and (url := article_url(u, site))
    ]


def full_match(rows, topic):
    return bool(rows and rows[0][0] >= 4 * len(words(topic)))


def official(spec):
    key, topic = spec
    site = HELP_SITES[key]
    statuses = []
    candidates = []
    started = time.monotonic()
    providers = [
        ("Local index", lambda: d.cached(HOME, key, topic)),
        (
            "Publisher" if key in ("github", "reddit") else "DuckDuckGo",
            lambda: publisher_rows(key, topic),
        ),
    ]
    rewrite = key == "github" and topic.split()[0].lower() in {
        "merge",
        "close",
        "add",
        "check",
        "create",
        "delete",
        "open",
        "revert",
    }
    if rewrite:
        first, *tail = topic.split()
        rewritten = " ".join([first.removesuffix("e") + "ing", "a", *tail])
        providers.append(("GitHub Docs", lambda: publisher_rows(key, rewritten)))
    if enabled("firecrawl"):
        # A cloud fallback needs no extra third-party request before it when
        # this publisher has no direct article API.
        pos = len(providers) if key in ("github", "reddit") else 1
        providers.insert(
            pos, ("Firecrawl", lambda: d.firecrawl(fetch, f"site:{site} {topic}"))
        )
    if site.startswith("support.google.com/"):
        providers.append(("Directory", lambda: google_directory(site, topic)))
    providers.append(("Bing", lambda: bing(f"site:{site} {topic}")))
    source = None
    best = []
    blocked = set()
    for name, get in providers:
        host_group = (
            "github"
            if key == "github" and name in ("Publisher", "GitHub Docs")
            else name
        )
        if host_group in blocked:
            continue
        if time.monotonic() - started > 14:
            statuses.append("time limit")
            break
        try:
            fresh = trusted_rows(key, get())
            if name in ("Publisher", "GitHub Docs", "Directory"):
                d.remember(HOME, key, fresh)
            candidates.extend(fresh)
            rows = rank_results(candidates, topic, site)
            statuses.append(name + (" empty" if not fresh else " checked"))
            if rows and (not best or rows[0][0] > best[0][0]):
                source = name
            best = rows
            if full_match(rows, topic):
                if (
                    rewrite
                    and name in ("Local index", "Publisher")
                    and rows[0][0] <= 4 * len(words(topic))
                ):
                    continue
                break
        except (OSError, ValueError, KeyError, TypeError, ET.ParseError, Problem) as e:
            blocked.add(host_group)
            statuses.append(
                name + " " + ("challenge" if isinstance(e, Challenge) else d.reason(e))
            )
    return best, source, statuses


def enabled(name):
    return os.environ.get("BACKSTAGE_" + name.upper()) == "1"


def help_slot(spec):
    key, topic = spec
    rows, source, trace = official(spec)
    top = rows[0][0] if rows else 0
    tied = [r for r in rows if r[0] == top]
    choices = [dict(title=r[1], url=r[2]) for r in rows[:4]]
    if not full_match(rows, topic):
        status = "weak match" if rows else "no match"
        if not rows and any(
            s.endswith(
                (
                    "timed out",
                    "unavailable",
                    "limited",
                    "challenge",
                    "limit",
                    "response",
                )
            )
            or "HTTP " in s
            for s in trace
        ):
            status = "incomplete search"
    elif len(tied) > 1 or (
        key != "reddit" and len(words(topic)) == 1 and len(words(rows[0][1])) > 1
    ):
        status = "choose article"
    else:
        status = "ready"
    return dict(
        publisher=key,
        topic=topic,
        status=status,
        source=source,
        trace=trace,
        choices=choices,
        selected=choices[0]["url"] if status == "ready" else None,
    )


def render_batch(slots):
    complete = all(s["selected"] for s in slots)
    if complete:
        sources = ", ".join(dict.fromkeys(s["source"] or "selected" for s in slots))
        return {
            **output(
                "Official help  ·  " + sources, "\n".join(s["selected"] for s in slots)
            ),
            "slots": slots,
        }
    lines = []
    for i, s in enumerate(slots, 1):
        label = f"{i}. {s['publisher']} {s['topic']}"
        if s["selected"]:
            lines.append(label + "  ✓\n" + s["selected"])
        else:
            lines.append(label + "  ·  " + s["status"])
            for j, item in enumerate(s["choices"], 1):
                lines.append(f"   pick {i} {j}   {item['title']}\n   {item['url']}")
            if not s["choices"]:
                lines.append("   " + " · ".join(s["trace"]))
            lines.append(f"   retry {i} {s['publisher']} more specific terms")
    count = sum(bool(s["selected"]) for s in slots)
    return {
        **output(
            f"{count} of {len(slots)} ready  ·  Resolve before copying",
            "\n".join(lines),
            False,
        ),
        "slots": slots,
    }


def resume(request, slots):
    # Swift's JSONEncoder omits nil fields when an unfinished batch returns.
    for slot in slots:
        slot.setdefault("selected", None)
        slot.setdefault("source", None)
    check(
        slots and not all(s["selected"] for s in slots), "Start a links request first."
    )
    m = re.fullmatch(r"(pick|retry) ([1-4]) (.{1,160})", request)
    check(
        m and int(m[2]) <= len(slots),
        "Use pick row choice or retry row publisher topic.",
    )
    idx = int(m[2]) - 1
    target = slots[idx]
    check(not target["selected"], "This item is already resolved.")
    if m[1] == "pick":
        check(
            m[3] in [str(i + 1) for i in range(len(target["choices"]))],
            "Choose a listed article.",
        )
        chosen = target["choices"][int(m[3]) - 1]["url"]
        check(
            article_url(chosen, HELP_SITES[target["publisher"]]) == chosen,
            "Invalid publisher.",
        )
        slots[idx] = dict(target, status="chosen", selected=chosen)
    else:
        spec = help_query(m[3])
        check(
            spec[0] == target["publisher"],
            "Keep the same publisher or start a new search.",
        )
        slots[idx] = help_slot(spec)
    return render_batch(slots)


def links(parts):
    check(
        1 <= len(parts) <= 4 and all(0 < len(p) <= 160 for p in parts),
        "Use links publisher topic | publisher topic (up to four).",
    )
    specs = [help_query(p) for p in parts]
    with ThreadPoolExecutor(max_workers=len(specs)) as pool:
        return render_batch(list(pool.map(help_slot, specs)))


def download(name):
    try:
        hit = d.cask(fetch, name)
        if hit and re.search(r"/[a-zA-Z0-9_-]+$", hit[1]):
            # Accept a publisher's exact trailing-slash correction only.
            # No request ever follows the redirect.
            title, url, home = hit
            try:
                fetch(
                    urllib.request.Request(
                        url, method="HEAD", headers={"User-Agent": "Backstage-Mac"}
                    ),
                    timeout=3,
                )
            except Redirect as redirect:
                if redirect.location == url + "/":
                    return title, url + "/", home
                return None
            except OSError:
                # Many sites decline HEAD. Retain the original same-site link.
                pass
        return hit
    except (Problem, OSError, ValueError, KeyError, TypeError):
        return None


def downloads(parts):
    check(
        1 <= len(parts) <= 4
        and all(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 .+-]{0,64}", p) for p in parts),
        "Use downloads app name | another app (up to four).",
    )
    for p in parts:
        check_public(p)
    with ThreadPoolExecutor(max_workers=len(parts)) as pool:
        rows = list(pool.map(download, parts))
    text = "\n".join(
        row[1] if row else f"{p} — publisher unverified" for p, row in zip(parts, rows)
    )
    return output(
        "Mac downloads  ·  Homebrew + publisher" if all(rows) else "Check publishers",
        text,
        all(rows),
    )


def inspect_page(url, force_ardia=False):
    sites = HELP_SITES.values()
    check(
        d.public_page(url, sites),
        "Use an approved public publisher URL without query parameters.",
    )
    notes = []
    if force_ardia:
        check(enabled("ardia"), "Enable Ardia in the Backstage menu first.")
        check("#" not in url, "Use inspect for section links.")
    try:
        text = "" if force_ardia else d.page(fetch, url, sites).text()
        if len(text) >= 100:
            return output(
                "HTTP  ·  " + urllib.parse.urlsplit(url).hostname,
                url + "\n" + text[:3200],
            )
        if not force_ardia:
            notes.append("HTTP returned too little text")
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 429):
            return output(
                "Page unavailable",
                "Publisher declined the request. " + d.reason(e),
                False,
            )
        notes.append(d.reason(e))
    except (Problem, ValueError, OSError) as e:
        notes.append("HTTP " + d.reason(e))
    if enabled("ardia") and "#" not in url:
        try:
            text = d.ardia(HOME, url, sites)
            return output(
                "Ardia HTTP  ·  " + urllib.parse.urlsplit(url).hostname,
                url + "\n" + text[:3200],
            )
        except (ValueError, OSError, KeyError, TypeError, sp.SubprocessError) as e:
            notes.append("Ardia " + d.reason(e))
    return output("Could not read page", " · ".join(notes), False)


def web_search(q):
    check_public(q)
    if q.startswith("https://"):
        return inspect_page(q)
    tokens = set(re.findall(r"[^\W_]+", q.casefold()))
    if tokens & {"help", "support"} and len(tokens & HELP_SITES.keys()) == 1:
        spec = help_query(q)
        rows, source, trace = official(spec)
        if not rows:
            return output("No verified article", " · ".join(trace), False)
        result = listings(
            HELP_SITES[spec[0]] + " · " + source,
            [title + "\n" + url for _, title, url, _ in rows[:4]],
        )
        if not full_match(rows, spec[1]) or (
            len(rows) > 1 and rows[0][0] == rows[1][0]
        ):
            result.update(ok=False, title="Check these candidates")
        return result
    is_download = "download" in words(q)
    product = " ".join(
        t
        for t in q.split()
        if t.lower()
        not in STOP_WORDS
        | {"download", "downloads", "mac", "macos", "windows", "linux", "for"}
    )
    if is_download and product and not tokens & {"windows", "linux", "android", "ios"}:
        hit = download(product)
        if hit:
            name, url, home = hit
            return output(
                "Homebrew + publisher  ·  " + name,
                url + ("\n" + home if url != home else ""),
            )
    providers = [("Bing RSS", lambda: bing(q))]
    if is_download and product and product != q:
        providers.append(("Bing retry", lambda: bing(product)))
    if enabled("firecrawl"):
        providers.append(("Firecrawl", lambda: d.firecrawl(fetch, q)))
    diagnostics = []
    retry = True
    for name, get in providers:
        if name == "Bing retry" and not retry:
            continue
        try:
            rows = rank_results(get(), q)
        except (OSError, ValueError, Problem, ET.ParseError, TypeError, KeyError) as e:
            diagnostics.append(name + " " + d.reason(e))
            if name == "Bing RSS":
                retry = False
            continue
        if rows:
            result = listings(
                name, [f"{title}\n{desc}\n{url}" for _, title, url, desc in rows[:4]]
            )
            if is_download:
                result.update(
                    ok=False, title="Publisher unverified  ·  Search results only"
                )
            return result
        diagnostics.append(name + " no relevant results")
    return output("No matches", " · ".join(diagnostics), False)


def search(op, q):
    check(0 < len(q) <= 400, "Include a short search query.")
    if op == "web":
        return web_search(q)
    if op == "docs":
        rows = remote("docs", query=q, limit=4)["hits"]
        return listings(
            "OpenAI Docs",
            [
                clean(" › ".join(v for v in x["hierarchy"].values() if v), 120)
                + "\n"
                + clean(x["url"], 360)
                for x in rows
            ],
        )
    if op == "drive":
        rows = remote(op, query=q, max=5)["files"]
        return listings(
            "Drive",
            [
                clean(x.get("name"))
                + "\n"
                + clean(x.get("webViewLink") or x.get("id"), 320)
                for x in rows
            ],
        )
    if op == "calendar":
        try:
            day = (
                dt.date.today()
                if q == "today"
                else dt.date.today() + dt.timedelta(days=1)
                if q == "tomorrow"
                else dt.date.fromisoformat(q)
            )
        except ValueError:
            raise Problem("Use calendar today, tomorrow or YYYY-MM-DD.")
        rows = remote(
            op, **{"from": str(day), "to": str(day + dt.timedelta(days=1)), "max": 12}
        )["events"]

        def when(x):
            s = x.get("start", {})
            return (
                (s.get("dateTime", "")[11:16] or "All day")
                if isinstance(s, dict)
                else clean(s)
            )

        return listings(
            str(day),
            [when(x) + "   " + clean(x.get("summary") or "Busy", 100) for x in rows],
        )
    raise Problem("Unknown search.")


def fields(header, allowed):
    parts = header.lower().split(None, 2)
    check(
        len(parts) == 3 and re.fullmatch("[1-9]", parts[1]),
        "Include a field count and list. Example: mail 2 subject,date | invoices",
    )
    n = int(parts[1])
    keys = [k.strip() for k in parts[2].split(",")]
    check(
        len(set(keys) - {""}) == len(keys) == n,
        f"Expected {n} distinct fields. Check the list before sending.",
    )
    check(set(keys) <= set(allowed), "Choose fields from " + ", ".join(allowed) + ".")
    return keys


def checked(keys, values, source):
    missing = [k for k in keys if not values.get(k)]
    text = "\n".join(k + "    " + clean(values.get(k) or "Missing", 260) for k in keys)
    return output(
        ("Missing " + ", ".join(missing))
        if missing
        else f"{source}  ·  {len(keys)} of {len(keys)} fields",
        text,
        not missing,
    )


PATTERNS = {
    "amount": r"\b(?:grand total|total|amount paid|amount due)\s*[:=]?\s*((?:A?\$|AUD|USD|£|€)\s*[0-9,]+(?:\.\d{2})?)",
    "booking": r"\bbooking\s*(?:reference|ref|number|id|code|#)\s*[:#-]?\s*([a-z0-9-]{4,28})\b",
    "invoice": r"\binvoice\s*(?:number|no\.?|id|#)\s*[:#-]?\s*([a-z0-9-]{3,28})\b",
}


def mail(keys, q):
    check(0 < len(q) <= 500, "Include a Gmail search.")
    rows = remote("mail", query=q, max=5)["messages"]
    if not rows:
        return output("No matches", "No matching Gmail messages.", False)
    if keys is None:
        return listings(
            "Gmail",
            [
                clean(x.get("subject"), 120)
                + "\n"
                + clean(x.get("from"), 80)
                + "   "
                + clean(x.get("date"), 40)
                for x in rows
            ],
        )
    row = rows[0]
    values = {k: row.get(k) for k in keys}
    if set(keys) & PATTERNS.keys():
        body = remote("body", messageId=row["id"], sanitize=True)["body"]
        for k in set(keys) & PATTERNS.keys():
            matches = set(re.findall(PATTERNS[k], body, re.I))
            values[k] = next(iter(matches)) if len(matches) == 1 else None
    return checked(keys, values, "Latest match")


def local_path(raw):
    p = Path(raw).expanduser()
    check(p.is_absolute(), "Use a full path or ~/Backstage/filename.")
    p = p.resolve()
    check(
        any(
            not (HOME / d).is_symlink() and p.is_relative_to(HOME / d)
            for d in ("Backstage", "Documents", "Downloads", "Movies", "Desktop")
        )
        and not any(t.startswith(".") for t in p.parts),
        "Choose a visible path in Backstage, Documents, Downloads, Movies or Desktop.",
    )
    return p


def local_file(raw):
    p = local_path(raw)
    check(p.is_file(), "Choose a readable file.")
    return p


def file_info(keys, p):
    values = {}
    if "bytes" in keys:
        values["bytes"] = str(p.stat().st_size)
    if set(keys) & {"lines", "words", "unique"}:
        check(
            p.stat().st_size <= 32_000_000,
            "Use a text file under 32 MB for line counts.",
        )
        data = p.read_bytes()
        check(b"\0" not in data, "Line counts need a text file.")
        for k in keys:
            if k in ("words", "lines"):
                values[k] = (
                    sp.check_output(
                        ["/usr/bin/wc", "-w" if k == "words" else "-l"],
                        input=data,
                        timeout=8,
                    )
                    .decode()
                    .strip()
                )
            if k == "unique":
                sorted_data = sp.check_output(
                    ["/usr/bin/sort", "-u"], input=data, timeout=10
                )
                values[k] = str(len(sorted_data.splitlines()))
    if set(keys) & {"width", "height", "duration"}:
        m = json.loads(
            sp.check_output(
                [
                    TOOLBIN / "ffprobe",
                    "-v",
                    "error",
                    "-protocol_whitelist",
                    "file",
                    "-format_whitelist",
                    "mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,avi",
                    "-select_streams",
                    "v:0",
                    "-show_entries",
                    "stream=width,height:format=duration",
                    "-of",
                    "json",
                    p,
                ],
                timeout=12,
                stderr=sp.DEVNULL,
            )
        )
        if m["streams"]:
            values.update(m["streams"][0])
        if "duration" in m["format"]:
            values["duration"] = str(round(float(m["format"]["duration"]), 3)) + " s"
    return checked(keys, values, p.name)


def tool_check():
    tests = {
        "ffmpeg": ["-version"],
        "ffprobe": ["-version"],
        "rg": ["--version"],
        "jq": ["--version"],
        "pdfcpu": ["version", "--conf", "disable", "--offline"],
        "readtext": ["--version"],
        "/usr/bin/sips": ["--version"],
    }
    rows = []
    missing = []
    for name, options in tests.items():
        try:
            version = sp.check_output(
                [TOOLBIN / name, *options], timeout=6, stderr=sp.DEVNULL, text=True
            ).splitlines()[0]
            if name == "pdfcpu":
                version = "pdfcpu " + version.split()[-1]
            rows.append(clean(version.split(" Copyright")[0], 55))
        except (OSError, sp.SubprocessError, IndexError):
            missing.append(name)
    if missing:
        return output("Missing tools", ", ".join(missing), False)
    return output(
        "Local tools ready", "\n".join(rows) + "\nType help for command examples."
    )


def invoke(tool, *args, timeout=30, data=None):
    result = sp.run(
        [TOOLBIN / tool, *args],
        input=data,
        stdout=sp.PIPE,
        stderr=sp.DEVNULL,
        timeout=timeout,
        env={"PATH": "/usr/bin:/bin", "LC_ALL": "en_US.UTF-8"},
    )
    if tool == "rg" and result.returncode == 1:
        return ""
    if result.returncode:
        reason = (
            clean(result.stdout.decode("utf-8", "replace"))
            if tool == "readtext"
            else ""
        )
        raise Problem(
            reason
            or f"{Path(tool).name} failed. Check the file, format and requested range."
        )
    return result.stdout.decode("utf-8", "replace").strip()


def publish(label, suffix, generate):
    directory = HOME / "Backstage"
    directory.mkdir(mode=0o700, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=directory) as scratch:
        draft = Path(scratch) / ("export." + suffix)
        generate(draft)
        check(draft.is_file() and draft.stat().st_size > 0, "No output was produced.")
        final = directory / (label + "-" + os.urandom(6).hex() + "." + suffix)
        os.link(draft, final)
    return output(label + " saved", str(final))


def one(args):
    check(len(args) == 1 and args[0], "Use | followed by one file path.")
    return local_file(args[0])


TEXT_TYPES = {
    ".txt",
    ".md",
    ".csv",
    ".log",
    ".json",
    ".tsv",
    ".html",
    ".xml",
    ".py",
    ".swift",
    ".js",
    ".ts",
    ".yaml",
    ".yml",
    ".rtf",
}
IMAGES = {".png", ".jpg", ".jpeg", ".heic", ".tiff", ".tif", ".webp"}
VIDEOS = {".mp4", ".m4v", ".mov", ".mkv", ".webm", ".avi"}


def preview_file(p, limit):
    kind = p.suffix.lower()
    if kind in TEXT_TYPES:
        with p.open("rb") as f:
            data = f.read(4 * limit + 1)
        check(b"\0" not in data, "Binary text file.")
        text = data.decode("utf-8-sig", "replace")
        if kind == ".json" and len(data) <= 4 * limit:
            try:
                text = json.dumps(
                    json.loads(text), ensure_ascii=False, separators=(", ", ": ")
                )
            except (ValueError, RecursionError):
                pass
    elif kind in VIDEOS:
        text = file_info(["width", "height", "duration"], p)["text"]
    elif kind in IMAGES or kind == ".pdf":
        text = image_job("read", "1", p)["text"]
        if kind == ".pdf":
            text = "Page 1\n" + text
    else:
        raise Problem("Unsupported preview type.")
    return text.strip() if len(text) <= limit else text[:limit] + "… [preview]"


def peek(raw):
    source = local_path(raw)
    check(source.parent != HOME, "Choose a specific project subfolder or a file.")
    if source.is_dir():
        files = []
        for p in source.iterdir():
            if p.name.startswith(".") or p.is_symlink() or not p.is_file():
                continue
            files.append(p)
            check(
                len(files) <= 6,
                "More than six files. Use peek on a file, or find phrase | folder.",
            )
        files.sort(key=lambda p: p.name.casefold())
    else:
        files = [local_file(raw)]
    check(files, "No visible files here.")
    rows = []
    errors = 0
    exact_lines = []
    for p in files:
        try:
            body = preview_file(p, min(2800, 4800 // len(files)))
            # Only copy complete, visible lines from a single plain-text source.
            if (
                len(files) == 1
                and p.suffix.lower() in (".txt", ".md")
                and "… [preview]" not in body
                and "�" not in body
            ):
                exact_lines = [
                    line
                    for line in body.splitlines()
                    if re.search(r"https?://[^\s]+", line)
                ]
        except (Problem, OSError, sp.SubprocessError, ValueError, KeyError):
            errors += 1
            body = "[No preview available]"
        rows.append(f"{p.name}  ·  {p.stat().st_size:,} bytes\n{body}")
    result = output(
        f"Local preview  ·  {len(files) - errors} of {len(files)}",
        "\n\n".join(rows),
        errors == 0,
    )
    if exact_lines and not errors:
        result["linkLines"] = "\n".join(exact_lines)
    return result


def file_search(term, args):
    check(
        len(args) == 1 and args[0] and 0 < len(term) <= 200,
        "Use files name | ~/Backstage/folder",
    )
    folder = local_path(args[0])
    check(
        folder.is_dir() and folder.parent != HOME, "Choose a specific project folder."
    )
    needle = term.casefold()
    matches = []
    # Bound traversal, skip hidden and linked entries, and never read file contents.
    visited = 0
    for base, dirs, names in os.walk(folder):
        visited += 1 + len(names)
        check(visited <= 20000, "Choose a smaller folder for filename search.")
        dirs[:] = sorted(
            name
            for name in dirs
            if not name.startswith(".") and not (Path(base) / name).is_symlink()
        )
        for name in sorted(names):
            if name.startswith(".") or needle not in name.casefold():
                continue
            path = Path(base) / name
            if path.is_symlink() or not path.is_file():
                continue
            relative = str(path.relative_to(folder))
            if relative.isprintable():
                matches.append(relative)
            if len(matches) > 12:
                return output(
                    "First 12 filenames  ·  refine to narrow", "\n".join(matches[:12])
                )
    check(matches, "No matching filenames.")
    return output(f"Matching filenames  ·  {len(matches)}", "\n".join(matches))


def text_search(term, args):
    check(
        len(args) == 1 and args[0] and 0 < len(term) <= 200,
        "Use rg exact phrase | ~/Backstage/folder",
    )
    source = local_path(args[0])
    check(source.is_dir() or source.is_file(), "Choose a readable file or folder.")
    flags = [
        "--no-config",
        "--fixed-strings",
        "--ignore-case",
        "--no-heading",
        "--line-number",
        "--with-filename",
        "--color=never",
        "--max-count=8",
        "--max-columns=240",
        "--max-columns-preview",
        "--max-filesize=8M",
        "--threads=1",
        "--no-ignore",
    ]
    if source.is_dir():
        # Explicit inputs bound the preview and keep traversal inside the chosen folder.
        files = []
        for folder, dirs, names in os.walk(source):
            dirs[:] = sorted(
                d
                for d in dirs
                if not d.startswith(".") and not (Path(folder) / d).is_symlink()
            )
            for name in sorted(names):
                p = Path(folder) / name
                if name.startswith(".") or p.is_symlink() or not p.is_file():
                    continue
                if p.suffix.lower() in TEXT_TYPES:
                    files.append(p)
                    check(
                        len(files) <= 200,
                        "Choose a folder with at most 200 text files.",
                    )
        check(files, "No supported text files in this folder.")
    else:
        files = [source]
    check(
        sum(p.stat().st_size for p in files) <= 64_000_000
        and all(p.stat().st_size <= 8_000_000 for p in files),
        "Search at most 64 MB total, 8 MB per file.",
    )
    hits = invoke("rg", *flags, "--", term, *files).splitlines()
    check(hits, "No matching lines.")
    prefix = str(source if source.is_dir() else source.parent) + "/"
    return output(
        "Ripgrep  ·  up to 8 matches",
        "\n".join(clean(x.removeprefix(prefix), 280) for x in hits[:8]),
    )


def json_lookup(selector, p):
    check(
        p.suffix.lower() == ".json" and p.stat().st_size <= 8_000_000,
        "Use a JSON file up to 8 MB.",
    )
    check(
        selector == "keys"
        or re.fullmatch(r"[a-zA-Z0-9_-]+(?:\.[a-zA-Z0-9_-]+)*", selector),
        "Use json keys or a dotted path like json orders.0.total",
    )
    path = selector.split(".")
    # Keep filters constant. Only pass the parsed field names and indices as data.
    # Keys such as a link speed ("512000") are strings in objects, even
    # if they look like array offsets. Let jq inspect the parent container.
    query = (
        "keys"
        if selector == "keys"
        else (
            'reduce $p[] as $key (. ; if type == "array" and ($key|test("^[0-9]+$")) '
            "then .[$key|tonumber] else .[$key] end)"
        )
    )
    raw = invoke("jq", "-c", "--argjson", "p", json.dumps(path), query, p)
    check(raw and raw != "null", "No value at this path.")
    return output("JSON  ·  " + selector, clean(raw, 2000))


def pdf_count(p):
    check(p.suffix.lower() == ".pdf", "Select PDF files.")
    info = invoke("pdfcpu", "info", "--offline", "--conf", "disable", "--json", p)
    return int(json.loads(info)["infos"][0]["pageCount"])


def pdf_job(op, q, args):
    flags = ["--offline", "--conf", "disable", "--quiet"]
    if op == "merge":
        check(
            q.isdecimal() and 2 <= int(q) <= 12 and len(args) == int(q),
            "Use merge COUNT | first.pdf | second.pdf with 2–12 paths.",
        )
        paths = [local_file(x) for x in args]
        expected = sum(pdf_count(p) for p in paths)

        def generate(dst):
            invoke("pdfcpu", "merge", *flags, dst, *paths, timeout=120)
            check(pdf_count(dst) == expected, "Merged page count did not match.")

        return publish("Merged", "pdf", generate)
    p = one(args)
    check(
        re.fullmatch(
            r"[1-9]\d{0,4}(?:-[1-9]\d{0,4})?(?:,[1-9]\d{0,4}(?:-[1-9]\d{0,4})?)*", q
        ),
        "Use pages 1-3,5 | ~/Downloads/report.pdf",
    )
    total = pdf_count(p)
    previous = expected = 0
    for item in q.split(","):
        bounds = list(map(int, item.split("-")))
        check(
            previous < bounds[0] <= bounds[-1] <= total,
            f"Use increasing, non-overlapping pages within 1–{total}.",
        )
        previous = bounds[-1]
        expected += previous - bounds[0] + 1

    def generate(dst):
        invoke("pdfcpu", "trim", *flags, "--pages", q, p, dst, timeout=120)
        check(pdf_count(dst) == expected, "Extracted page count did not match.")

    return publish("Pages", "pdf", generate)


def image_job(op, q, p):
    is_pdf = p.suffix.lower() == ".pdf"
    check(
        (op == "read" and is_pdf) or p.suffix.lower() in IMAGES,
        "Choose a PNG, JPEG, HEIC, TIFF or WebP image, or use read with a PDF.",
    )
    if op == "read":
        check(
            q == "" or re.fullmatch("[1-9][0-9]{0,4}", q), "Use read 1 | image or PDF."
        )
        text = invoke("readtext", p, q or "1", timeout=120)
        check(text, "No readable text found.")
        return output(
            "Page " + (q or "1") + "  ·  " + p.name,
            text if len(text) <= 2800 else text[:2800] + "… [preview]",
        )
    m = re.fullmatch(r"(\d{1,4}) (png|jpeg|jpg)", q.lower())
    check(
        m and 16 <= int(m[1]) <= 8192,
        "Use resize 1200 jpeg | image path. Choose 16–8192 pixels.",
    )
    fmt = "png" if m[2] == "png" else "jpeg"

    def generate(dst):
        invoke("/usr/bin/sips", "-s", "format", fmt, "-Z", m[1], p, "--out", dst)
        sizes = re.findall(
            r"pixel(?:Width|Height): (\d+)",
            invoke("/usr/bin/sips", "-g", "pixelWidth", "-g", "pixelHeight", dst),
        )
        check(
            len(sizes) == 2 and max(map(int, sizes)) == int(m[1]),
            "Could not verify image size.",
        )

    return publish("Resized", fmt, generate)


def media(op, q, p):
    check(
        p.suffix.lower() in VIDEOS,
        "Choose a local video file.",
    )
    common = [
        "-nostdin",
        "-n",
        "-v",
        "error",
        "-protocol_whitelist",
        "file",
        "-format_whitelist",
        "mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,avi",
    ]
    if op == "audio":
        check(not q, "Use audio | video path.")
        return publish(
            "Audio",
            "m4a",
            lambda dst: invoke(
                "ffmpeg",
                *common,
                "-i",
                p,
                "-map",
                "0:a:0",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                dst,
                timeout=900,
            ),
        )
    number = r"\d{1,6}(?:\.\d{1,3})?"
    check(
        re.fullmatch(number if op == "frame" else number + "-" + number, q),
        "Use frame 2.5 or clip 2-8, in seconds.",
    )
    duration = float(
        invoke(
            "ffprobe",
            *common[2:8],
            "-show_entries",
            "format=duration",
            "-of",
            "csv=p=0",
            p,
        )
    )
    start = float(q.split("-")[0])
    check(0 <= start < duration, "Start must be inside the video.")
    src = [*common, "-ss", str(start), "-i", p]
    if op == "frame":
        return publish(
            "Frame",
            "png",
            lambda dst: invoke("ffmpeg", *src, "-frames:v", "1", "-update", "1", dst),
        )
    end = float(q.split("-")[1])
    check(
        start < end <= duration + 0.001, "End must be after start and within the video."
    )

    def generate(dst):
        invoke(
            "ffmpeg",
            *src,
            "-t",
            str(end - start),
            "-map",
            "0:v:0",
            "-map",
            "0:a?",
            "-c:v",
            "h264_videotoolbox",
            "-q:v",
            "70",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-movflags",
            "+faststart",
            dst,
            timeout=900,
        )
        length = float(
            invoke(
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "csv=p=0",
                dst,
            )
        )
        check(abs(length - (end - start)) < 0.2, "Clip duration did not match.")

    return publish("Clip", "mp4", generate)


def export_bubbles(path, items):
    payload = json.dumps({"path": str(path), "items": items})
    result = sp.run(
        [Path(__file__).with_name("Render")],
        input=payload,
        text=True,
        capture_output=True,
        timeout=900,
    )
    check(
        result.returncode == 0,
        result.stdout.strip() or "Video export failed. Check the clip and times.",
    )
    saved = Path(result.stdout.strip())
    check(
        saved.parent.resolve() == (HOME / "Backstage").resolve()
        and saved.is_file()
        and saved.stat().st_size > 0,
        "Could not verify the exported file.",
    )
    return output(f"Exported  ·  {len(items)} bubbles", "~/Backstage/" + saved.name)


def github_release(repo, suffix):
    """Produce a pasteable Markdown download block from public release metadata."""
    check(
        re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}", repo
        )
        and re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", suffix),
        "Use release owner/repo | .zip or specify a longer filename ending.",
    )
    req = urllib.request.Request(
        f"https://api.github.com/repos/{repo}/releases/latest",
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "Backstage-Mac",
        },
    )
    data = json.loads(fetch(req))
    matches = [
        asset
        for asset in data["assets"]
        if asset["name"].lower().endswith(suffix.lower())
        and asset.get("state") == "uploaded"
    ]
    check(matches, "No published asset with that filename ending.")
    if len(matches) > 1:
        raise Problem(
            "Several files match. Ask which build to use.\n"
            + "\n".join(clean(a["name"], 120) for a in matches[:5])
        )
    asset = matches[0]
    name, tag, digest = asset["name"], data["tag_name"], asset.get("digest") or ""
    check(
        re.fullmatch(r"[a-fA-F0-9]{64}", digest.removeprefix("sha256:"))
        and digest.startswith("sha256:"),
        "GitHub did not provide a SHA-256 checksum.",
    )
    check(
        re.fullmatch(r"[A-Za-z0-9_.+-]+", name)
        and re.fullmatch(r"[A-Za-z0-9_.+-]+", tag),
        "Unsupported filename or tag for Markdown.",
    )
    url = asset["browser_download_url"]
    expected = f"https://github.com/{repo}/releases/download/{tag}/{name}"
    check(url.lower() == expected.lower(), "Unexpected release download URL.")
    text = f"[{name}]({url})\n\nSHA-256 " + chr(96) + digest[7:] + chr(96)
    return output(f"GitHub  ·  {tag}  ·  {asset['size']:,} bytes", text)


def run(request):
    check(
        0 < len(request) <= 1500 and all(c.isprintable() for c in request),
        "Enter one line, up to 1500 characters.",
    )
    head, *args = [v.strip() for v in request.strip().split("|")]
    op, _, q = head.partition(" ")
    op = op.lower()
    q = q.strip()
    if op == "peek":
        check(
            bool(q) and not args,
            "Use peek ~/Movies/project or peek ~/Movies/report.txt",
        )
        return peek(q)
    if op == "downloads":
        return downloads([q, *args])
    if op in ("inspect", "ardia"):
        urls = [q, *args]
        check(
            1 <= len(urls) <= 4
            and all(d.public_page(u, HELP_SITES.values()) for u in urls),
            "Use up to four approved HTTPS publisher pages without query strings.",
        )
        if op == "ardia":
            check(
                enabled("ardia") and all("#" not in u for u in urls),
                "Enable Ardia in the menu and use publisher links without fragments.",
            )
        with ThreadPoolExecutor(max_workers=len(urls)) as pool:
            pages = list(pool.map(lambda u: inspect_page(u, op == "ardia"), urls))
        if len(pages) == 1:
            return pages[0]
        return output(
            "Public pages",
            "\n\n".join(
                str(i) + ". " + v["title"] + "\n" + v["text"]
                for i, v in enumerate(pages, 1)
            ),
            all(v["ok"] for v in pages),
        )
    if op == "catalog":
        key, _, focus = q.casefold().partition(" ")
        check(
            not args
            and key in HELP_SITES
            and HELP_SITES[key].startswith("support.google.com/"),
            "Use catalog youtube, gmail, chrome, drive or android.",
        )
        return index_publisher(key, focus)
    if op == "links":
        return links([q, *args])
    if op == "release":
        check(len(args) == 1, "Use release owner/repo | .zip")
        return github_release(q, args[0])
    if op == "demo":
        check(not q and not args, "Just type demo.")
        return export_bubbles(
            Path(__file__).with_name("Start.mp4"),
            [
                dict(start=i * 2, end=i * 2 + 2, text=t)
                for i, t in enumerate(["Ready?", "Set!", "Go!"])
            ],
        )
    if op == "tools":
        check(not q and not args, "Just type tools.")
        return tool_check()
    if op == "files":
        return file_search(q, args)
    if op in ("find", "rg", "grep", "ripgrep"):
        return text_search(q, args)
    if op == "json":
        return json_lookup(q, one(args))
    if op in ("merge", "pages"):
        return pdf_job(op, q, args)
    if op in ("resize", "read"):
        return image_job(op, q, one(args))
    if op in ("clip", "frame", "audio"):
        return media(op, q, one(args))
    if op in ("web", "docs", "drive", "calendar", "inbox"):
        check(not args, "Use a single query without pipes.")
        return mail(None, q.strip()) if op == "inbox" else search(op, q.strip())
    if op in ("mail", "file"):
        check(len(args) == 1 and args[0], "Use one | followed by a query or file path.")
        if op == "mail":
            return mail(fields(head, ["subject", "date", "from", *PATTERNS]), args[0])
        keys = fields(
            head, ["lines", "words", "unique", "bytes", "duration", "width", "height"]
        )
        return file_info(keys, local_file(args[0]))
    if op == "bubbles":
        check(re.fullmatch(r"[1-9]|1[0-2]", q.strip()), "Choose 1 to 12 bubbles.")
        n = int(q)
        check(
            len(args) == n + 1 and all(args),
            f"Expected a video path and {n} timed bubbles. Separate each with |.",
        )
        p = local_file(args[0])
        check(p.suffix.lower() in (".mp4", ".mov", ".m4v"), "Use an MP4 or MOV clip.")
        items = []
        for index, raw in enumerate(args[1:], 1):
            m = re.fullmatch(r"(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)\s+(.{1,72})", raw)
            check(m, f"Bubble {index} needs start-end text, for example 0-2 Ready?")
            start, end = map(float, m.groups()[:2])
            check(
                (not items or items[-1]["end"] <= start) and start < end <= 86400,
                "Use increasing, non-overlapping times in seconds.",
            )
            items.append(dict(start=start, end=end, text=m[3]))
        return export_bubbles(p, items)
    if op == "prefix":
        check(
            re.fullmatch("[a-zA-Z0-9_-]{1,32}", q.strip()) and len(args) == 2,
            "Use prefix trip- | 4 | ~/Backstage/folder",
        )
        check(
            args[0].isdigit() and 1 <= int(args[0]) <= 100,
            "Include an expected file count from 1 to 100.",
        )
        folder = Path(args[1]).expanduser().resolve()
        check(
            folder.is_dir()
            and (HOME / "Backstage") in folder.parents
            and not any(s.startswith(".") for s in folder.parts),
            "Choose a folder inside ~/Backstage.",
        )
        files = [p for p in folder.iterdir() if not p.name.startswith(".")]
        check(
            len(files) == int(args[0])
            and all(p.is_file() and not p.is_symlink() for p in files),
            "Unexpected file count, subfolder or link. Nothing copied.",
        )
        check(
            sum(p.stat().st_size for p in files) <= 500_000_000,
            "Limit each copy to 500 MB.",
        )
        dest = Path(tempfile.mkdtemp(prefix="Copies-", dir=HOME / "Backstage"))
        try:
            for f in files:
                shutil.copyfile(f, dest / (q.strip() + f.name), follow_symlinks=False)
        except Exception:
            shutil.rmtree(dest)
            raise
        return output(f"Copied {len(files)} files", str(dest))
    raise Problem("Unknown command. Choose a tool in Help.")


if __name__ == "__main__":
    os.umask(0o077)
    try:
        check(
            not (HOME / "Backstage").is_symlink(), "Use a real Backstage output folder."
        )
        (HOME / "Backstage").mkdir(mode=0o700, exist_ok=True)
        data = sys.stdin.read().strip()
        if sys.argv[1:] == ["--resume"]:
            item = json.loads(data)
            result = resume(item["command"], item["slots"])
        else:
            result = run(data)
        result["text"] = result["text"].replace(str(HOME) + "/", "~/")
        result["title"] = result["title"].replace(str(HOME) + "/", "~/")
    except Problem as e:
        result = output("Check request", str(e), False)
    except urllib.error.HTTPError as e:
        result = output(
            "Connection failed", f"HTTP {e.code}. Check service access.", False
        )
    except (sp.TimeoutExpired, TimeoutError):
        result = output("Timed out", "Check the output folder before retrying.", False)
    except Exception:
        result = output(
            "Could not complete",
            "Check the source file, network or tool access.",
            False,
        )
    print(json.dumps(result, ensure_ascii=False))
