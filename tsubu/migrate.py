#!/usr/bin/env python3
"""One-time migration: extract posts from the old hand-written index.html into posts.csv.

Usage: python3 migrate.py [old_index.html] [posts.csv] [--force]
  defaults: index.html -> posts.csv

Run this on your OLD index.html BEFORE running build.py (build.py overwrites it).

- Ignores everything after the first </html> (the old file had a duplicated copy).
- Tolerates the malformed spots in the old file (missing </p>, a truncated </div>).
- The old "Favorites" section is merged: a quote that also appears under a date gets
  favorite = x there; a favorite with no dated copy keeps an empty date.
- Refuses to overwrite an existing posts.csv unless --force is given.
"""
import csv
import re
import sys
from html import unescape
from pathlib import Path

args = [a for a in sys.argv[1:] if not a.startswith("--")]
force = "--force" in sys.argv
src_path = Path(args[0] if len(args) > 0 else "index.html")
out = Path(args[1] if len(args) > 1 else "posts.csv")

if not src_path.exists():
    sys.exit(f"{src_path} not found. Usage: python3 migrate.py [old_index.html] [posts.csv] [--force]")
if out.exists() and not force:
    sys.exit(f"{out} already exists; refusing to overwrite it (use --force to replace it)")

src = src_path.read_text(encoding="utf-8").split("</html>", 1)[0]
src = re.sub(r"<!--.*?-->", "", src, flags=re.S)  # drop HTML comments (e.g. the old post template)

token = re.compile(
    r"<h3>(?P<h>.*?)</h3>"
    r'|<div class="post">\s*<p>(?P<text>.*?)(?:</p>)?\s*<div class="post-meta">(?P<meta>.*?)</div>',
    re.S,
)
anchor = re.compile(r'<a\s+[^>]*href="([^"]*)"[^>]*>(.*?)</a>', re.S)


def clean(s: str) -> str:
    return re.sub(r"[ \t]+", " ", unescape(re.sub(r"<[^>]+>", "", s))).strip()


posts = []
section = ""
for m in token.finditer(src):
    if m.group("h") is not None:
        section = clean(m.group("h"))
        continue

    lines = re.split(r"<br\s*/?>", m.group("text"))
    text = "\n".join(clean(l) for l in lines)
    text = re.sub(r"\n{2,}", "\n", text).strip()

    meta_html, url = m.group("meta").strip(), ""
    a = anchor.fullmatch(meta_html)
    if a:
        url, source = a.group(1), clean(a.group(2))
    elif anchor.search(meta_html):
        # text followed by a stray link: keep the text, drop the link
        source = clean(meta_html[: meta_html.index("<a")])
        print(f"warning: dropped stray link in source of {source!r}; add it back by hand if wanted", file=sys.stderr)
    else:
        source = clean(meta_html)

    posts.append({"section": section, "text": text, "source": source, "source_url": url})

MONTHS = {n: i for i, n in enumerate(
    ["january", "february", "march", "april", "may", "june", "july",
     "august", "september", "october", "november", "december"], start=1)}
MONTHS.update({"oktober": 10, "märz": 3, "maerz": 3, "mai": 5, "dezember": 12})


def to_iso(heading: str) -> str:
    """'November 2026' -> '2026-11' (day unknown); anything else ('Older') -> ''."""
    m = re.fullmatch(r"(\w+)\s+(\d{4})", heading.strip())
    if m and m[1].lower() in MONTHS:
        return f"{m[2]}-{MONTHS[m[1].lower()]:02d}"
    if heading.strip().lower() != "older":
        print(f"warning: could not turn heading {heading!r} into a date; left empty", file=sys.stderr)
    return ""


key = lambda p: (p["text"], p["source"], p["source_url"])
is_fav = lambda p: "favorite" in p["section"].lower()

fav_keys = {key(p) for p in posts if is_fav(p)}
dated = [p for p in posts if not is_fav(p)]
dated_keys = {key(p) for p in dated}

rows = []
for p in dated:
    rows.append({"favorite": "x" if key(p) in fav_keys else "", "date": to_iso(p["section"]),
                 "text": p["text"], "source": p["source"], "source_url": p["source_url"]})
seen = set()
for p in posts:  # favorites that have no dated twin
    if is_fav(p) and key(p) not in dated_keys and key(p) not in seen:
        seen.add(key(p))
        rows.append({"favorite": "x", "date": "", "text": p["text"],
                     "source": p["source"], "source_url": p["source_url"]})

with out.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["favorite", "date", "text", "source", "source_url"])
    w.writeheader()
    w.writerows(rows)

print(f"wrote {len(rows)} posts to {out} ({sum(1 for r in rows if r['favorite'])} favorites)")
