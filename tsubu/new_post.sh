#!/usr/bin/env bash
# Add a post to posts.csv and rebuild index.html.
#
#   ./new_post.sh        write the text in nvim, then enter source, (optional) url,
#                        and answer whether it's a favorite
#   ./new_post.sh -f     mark it as a favorite without asking
#
# In the editor every line break becomes a <br> on the page, so for prose just write
# one long line; use line breaks only for poems/lyrics. Quit with an empty file to cancel.
# Editor defaults to nvim; override with TSUBU_EDITOR=vim.
set -euo pipefail

cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")"

favorite=""
while getopts "fh" opt; do
  case "$opt" in
    f) favorite="x" ;;
    h|*) sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
  esac
done

tmp="$(mktemp)"
trap 'rm -f "$tmp"' EXIT

"${TSUBU_EDITOR:-nvim}" "$tmp"

if ! grep -q '[^[:space:]]' "$tmp"; then
  echo "Empty post, nothing added."
  exit 1
fi

read -r -p "Source: " source
read -r -p "URL (optional): " url

if [ -z "$favorite" ]; then
  read -r -p "Favorite? [y/N]: " answer || answer=""
  case "$answer" in
    [yY]|[yY][eE][sS]) favorite="x" ;;
  esac
fi

python3 - "$tmp" "$favorite" "$source" "$url" <<'EOF'
import csv, sys
from datetime import date
from pathlib import Path

text_file, favorite, source, url = sys.argv[1:5]
text = "\n".join(l.rstrip() for l in Path(text_file).read_text(encoding="utf-8").strip().splitlines())

path = Path("posts.csv")
if not path.exists():
    path.write_text("favorite,date,text,source,source_url\r\n", encoding="utf-8")

# make sure the file ends with a newline before appending
with path.open("rb") as f:
    f.seek(0, 2)
    if f.tell():
        f.seek(-1, 2)
        needs_newline = f.read(1) not in (b"\n", b"\r")
    else:
        needs_newline = False

with path.open("a", newline="", encoding="utf-8") as f:
    if needs_newline:
        f.write("\r\n")
    csv.writer(f).writerow([favorite, date.today().isoformat(), text, source.strip(), url.strip()])
print(f"Added post for {date.today().isoformat()}.")
EOF

python3 build.py
