#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
TMP_HTML="$(mktemp /tmp/cgfs-print.XXXXXX.html)"
trap 'rm -f "$TMP_HTML"' EXIT

CHROME="${CHROME:-/Applications/Google Chrome.app/Contents/MacOS/Google Chrome}"
ASCIIDOCTOR="${ASCIIDOCTOR:-asciidoctor}"
OUTPUT_PDF="${1:-$ROOT_DIR/book.pdf}"

"$ASCIIDOCTOR" --failure-level=WARN \
  -a toc=auto \
  -a imagesdir="$ROOT_DIR/images" \
  "$ROOT_DIR/index.adoc" \
  -o "$TMP_HTML"

python3 - "$TMP_HTML" "$ROOT_DIR/pdf-print.css" <<'PY'
import sys
html_path, css_path = sys.argv[1], sys.argv[2]
html = open(html_path, encoding="utf-8").read()
css = open(css_path, encoding="utf-8").read()
html = html.replace("</head>", f"<style>\n{css}\n</style>\n</head>", 1)
open(html_path, "w", encoding="utf-8").write(html)
PY

"$CHROME" \
  --headless=new \
  --disable-gpu \
  --no-pdf-header-footer \
  --virtual-time-budget=30000 \
  --print-to-pdf="$OUTPUT_PDF" \
  "file://$TMP_HTML"

echo "Generated: $OUTPUT_PDF"
