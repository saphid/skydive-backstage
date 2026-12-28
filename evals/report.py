"""Build a local report from two compatible Backstage worker runs."""

import argparse
import json
from html import escape as esc
from pathlib import Path
from urllib.parse import quote

from bench import DEFAULT, compare, fingerprint

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("before", type=Path)
p.add_argument("after", type=Path)
p.add_argument("--suite", type=Path, default=DEFAULT)
p.add_argument("--output", type=Path)
args = p.parse_args()
folder = args.suite.resolve()
a, b = [json.loads(p.read_text()) for p in (args.before, args.after)]
changes = compare(a, b)
sources = {
    c["id"]: c for c in json.loads((args.after.parent / "cases.json").read_text())
}
out = args.output or folder / "report.html"


def filelink(p, label):
    import os

    return (
        '<a href="'
        + quote(os.path.relpath(p.resolve(), out.parent.resolve()))
        + '">'
        + esc(label)
        + "</a>"
    )


def summary(run):
    return (
        str(sum(x["status"] == "pass" for x in run["cases"]))
        + " / "
        + str(len(run["cases"]))
    )


def tag(status):
    return '<span class="' + esc(status) + '">' + esc(status.title()) + "</span>"


first = {x["id"]: x for x in a["cases"]}
row = []
for result in b["cases"]:
    name = result["id"]
    c = sources[name]
    assert result["fingerprint"] == fingerprint(c)
    step = "".join(
        "<li><code>"
        + esc(s["command"])
        + "</code>"
        + (" → retry <code>" + esc(s["retry"]) + "</code>" if s.get("retry") else "")
        + "</li>"
        for s in c["steps"]
    )
    links = []
    for label, base, r in [
        ("Baseline", args.before, first.get(name)),
        ("Candidate", args.after, result),
    ]:
        if not r:
            continue
        if "artifact" in r:
            links.append(filelink(base.parent / r["artifact"], label + " output"))
        for stepdata in r["steps"]:
            st = str(stepdata["step"])
            op = stepdata["attempt"]
            links.append(
                filelink(
                    base.parent / name / (st + "-" + op + ".json"),
                    label + " " + st + (" retry" if op == "retry" else ""),
                )
            )
    detail = esc(c["why"])
    grade = c.get("answer") or c["artifact"]
    failed = " · ".join(esc(x) for x in result.get("errors", []))
    change = changes[name]
    mark = (
        "fix" if change == "fixed" else "red" if result["status"] == "fail" else "plain"
    )
    row.append(f'''<details data-state="{mark}" data-kind="{result["kind"]}"><summary>
    <div><b>{esc(c["title"])}</b><small>{esc(name)} · {result["kind"].title()} check</small></div>
    {tag(first.get(name, {"status": "absent"})["status"])}{tag(result["status"])}<i>＋</i></summary>
    <article><p class="task">{esc(c["task"])}</p><p>{detail}</p><h3>Without Backstage</h3>{esc(c["baseline"])}
    <h3>Tool replay</h3><ol>{step}</ol><h3>Source</h3><p>{esc(c["source"])}</p>
    <h3>Inspection</h3><p class="links">{" ".join(links)}</p>
    {('<p class="warning">' + failed + "</p>") if failed else ""}
    <h3>Saved output rules</h3><pre>{esc(json.dumps(grade, ensure_ascii=False, indent=2))}</pre>
    </article></details>''')
out.write_text(
    """<!doctype html><html lang="en"><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><title>Backstage · Workflow evals</title>
<style>
*{box-sizing:border-box}body{font:16px/1.48 system-ui;margin:0;background:#f4f7f6;color:#123331}main{max-width:950px;margin:auto;padding:34px 20px}small,h3{display:block;color:#566c6b;font-size:13px}header{padding:25px;background:#102b30;color:#f3f7f6;border-radius:17px}header small{color:#9fe7d8;text-transform:uppercase;letter-spacing:2px}h1{font-size:clamp(24px,5vw,36px);letter-spacing:-1px;margin:10px 0}header p{margin:0;color:#d1e1e2}.stats{display:flex;gap:30px;flex-wrap:wrap;margin:20px 0 4px}.stats b{display:block;font-size:29px;color:#7de7c3}nav{display:flex;flex-wrap:wrap;gap:7px;margin:20px 0}button{font:inherit;color:inherit;cursor:pointer;border-radius:9px;padding:7px 13px;border:1px solid #bfcfc9;background:white}button[aria-pressed=true]{background:#153832;color:white}details{background:white;border:1px solid #d5e1df;border-radius:11px;margin:6px 0}summary,.head{display:grid;grid-template-columns:1fr 16% 16% 16px;align-items:center;gap:6px;padding:14px;cursor:pointer}summary::-webkit-details-marker{display:none}.head{cursor:default;color:#516663;font-size:13px;padding-block:4px}summary span{font-size:14px;font-weight:650;justify-self:start}.pass{color:#097957}.fail,.warning{color:#b53b26}i{font-style:normal}details[open] i{transform:rotate(45deg)}article{border-top:1px solid #d9e4e1;padding:12px 22px;overflow-wrap:anywhere}h3{margin:16px 0 3px;text-transform:uppercase;letter-spacing:1px}p{margin:5px 0}.task{font-size:18px;font-weight:600}code,pre{font:13px/1.5 ui-monospace,monospace;white-space:pre-wrap}pre{background:#f2f6f5;padding:12px}a{color:#03695c}.links{display:flex;flex-wrap:wrap;gap:13px}footer{margin:18px 0;font-size:13px} @media(max-width:520px){main{padding:10px}header{padding:16px}summary,.head{font-size:13px;grid-template-columns:1fr 58px 64px 12px;padding:9px}small{font-size:11px}}
</style><main><header><small>Backstage · Local report</small><h1>Real workflow checks</h1>
<p>Evidence checks ask whether the tools retrieved the required facts. Artifact checks inspect the finished file. Neither measures autonomous Skydive success.</p>
<div class="stats">"""
    + "".join(
        "<div>" + esc(label) + "<b>" + esc(val) + "</b></div>"
        for label, val in [
            ("Baseline", summary(a)),
            ("Candidate", summary(b)),
            ("Improved", str(list(changes.values()).count("fixed"))),
            ("Regressions", str(list(changes.values()).count("regression"))),
        ]
    )
    + """</div></header>
<nav><button data-filter="all" aria-pressed="true">All</button><button data-filter="red">Still failing</button><button data-filter="fix">Improved</button><button data-filter="artifact">Finished files</button></nav>
<div class="head"><div>Open a workflow to inspect it</div><div>Baseline</div><div>Candidate</div></div>"""
    + "".join(row)
    + f"""<footer>Worker builds {esc(a["bundle"])} → {esc(b["bundle"])} · {filelink(args.before, "Baseline JSON")} · {filelink(args.after, "Candidate JSON")}<p>Local only. This report links to real work files. Keep it private.</p></footer>"""
    + """</main><script>
for(const btn of document.querySelectorAll('button'))btn.onclick=()=>{const f=btn.dataset.filter;for(const b of document.querySelectorAll('button'))b.setAttribute('aria-pressed',b===btn);for(const d of document.querySelectorAll('details'))d.hidden=!(f==='all'||d.dataset.state===f||d.dataset.kind===f)}
</script></html>"""
)
print(out)
