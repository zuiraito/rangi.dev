#!/usr/bin/env python3
"""Compile posts.csv into index.html using template.html.

posts.csv columns:
  favorite    "x" puts the post in the Favorites section (it also stays under its month)
  date        YYYY-MM-DD (or just YYYY-MM when the day is unknown); empty = "Older"
  text        the tsubu; real line breaks become <br>
  source      who/what it's from (may be empty)
  source_url  optional; if set, the source becomes a link

Page order:
  1. the current month (by today's date)
  2. Favorites
  3. all other months, newest first
  4. Older (rows without a date)

Rows are sorted by date automatically (newest first; ties keep CSV order), so the CSV
can be in any order. A favorite with an empty date only appears under Favorites.
Set TSUBU_TODAY=YYYY-MM-DD to build as if it were another day.

Usage: python3 build.py [posts.csv] [template.html] [index.html]
"""
import csv
import os
import re
import sys
from datetime import date
from html import escape
from pathlib import Path

FAVORITES_HEADING = "Favorites 🌟"
OLDER_HEADING = "Older"
MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]

csv_path = Path(sys.argv[1] if len(sys.argv) > 1 else "posts.csv")
tpl_path = Path(sys.argv[2] if len(sys.argv) > 2 else "template.html")
out_path = Path(sys.argv[3] if len(sys.argv) > 3 else "index.html")

today = date.fromisoformat(os.environ["TSUBU_TODAY"]) if os.environ.get("TSUBU_TODAY") else date.today()
current_ym = (today.year, today.month)


def parse_date(s: str):
    """'2026-11-29' or '2026-11' -> normalized string and (year, month); else None."""
    m = re.fullmatch(r"(\d{4})-(\d{2})(?:-(\d{2}))?", s.strip())
    if not m:
        return None
    y, mo, d = int(m[1]), int(m[2]), int(m[3] or 1)
    try:
        date(y, mo, d)
    except ValueError:
        return None
    return s.strip(), (y, mo)


def render_text(s: str) -> str:
    lines = s.replace("\r\n", "\n").strip().split("\n")
    return "<br>\n".join(escape(line.strip(), quote=False) for line in lines)


def render_source(source: str, url: str) -> str:
    source, url = source.strip(), url.strip()
    if not source:
        return ""
    label = escape(source, quote=False)
    if url:
        return f'<a href="{escape(url)}" target="_blank">{label}</a>'
    return label


def render_post(row) -> str:
    meta = render_source(row.get("source") or "", row.get("source_url") or "")
    return (
        '<div class="post"><p>\n'
        f"{render_text(row['text'])}</p>"
        f'<div class="post-meta">{meta}</div></div>'
    )


def heading(ym) -> str:
    if ym is None:
        return f"<h3>{OLDER_HEADING}</h3>"
    return f"<h3>{MONTHS[ym[1] - 1]} {ym[0]}</h3>"


rows = []
with csv_path.open(newline="", encoding="utf-8") as f:
    for lineno, row in enumerate(csv.DictReader(f), start=2):
        if not (row.get("text") or "").strip():
            print(f"warning: row {lineno} has no text, skipped", file=sys.stderr)
            continue
        raw = (row.get("date") or "").strip()
        parsed = parse_date(raw) if raw else None
        if raw and not parsed:
            print(f"warning: row {lineno} has an invalid date {raw!r} (use YYYY-MM-DD); treated as undated",
                  file=sys.stderr)
        row["_date"], row["_ym"] = parsed if parsed else ("", None)
        row["_fav"] = (row.get("favorite") or "").strip().lower() == "x"
        rows.append(row)

rows.sort(key=lambda r: r["_date"], reverse=True)  # stable: undated last, ties keep CSV order

parts = []

# 1. current month
current = [r for r in rows if r["_ym"] == current_ym]
if current:
    parts.append(heading(current_ym))
    parts.extend(render_post(r) for r in current)

# 2. favorites
favs = [r for r in rows if r["_fav"]]
if favs:
    parts.append(f"<h3>{escape(FAVORITES_HEADING, quote=False)}</h3>")
    parts.extend(render_post(r) for r in favs)

# 3. + 4. everything else, grouped by month, undated ("Older") last
last = object()
for r in rows:
    if r["_ym"] == current_ym:
        continue
    if r["_ym"] is None and r["_fav"]:
        continue  # undated favorites only show under Favorites
    if r["_ym"] != last:
        last = r["_ym"]
        parts.append(heading(last))
    parts.append(render_post(r))

template = tpl_path.read_text(encoding="utf-8")
if "{{POSTS}}" not in template:
    sys.exit("template.html is missing the {{POSTS}} placeholder")
out_path.write_text(template.replace("{{POSTS}}", "\n\n".join(parts)), encoding="utf-8")
print(f"wrote {out_path}: {len(rows)} posts ({len(current)} this month, {len(favs)} favorites)")
