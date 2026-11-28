#!/bin/sh
# Build the User Guide: USER_GUIDE.md -> USER_GUIDE.html (pandoc) -> USER_GUIDE.pdf (A4),
# USER_GUIDE-A5.pdf and USER_GUIDE-B5.pdf (WeasyPrint).
#   docs/user-guide/build_guide.sh [python]
# Run docs/tools/gen_reference.py first if actions, help or errors changed, and
# docs/tools/make_screenshots.py if the UI changed.
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
PY=${1:-"$(cd "$HERE/../.." && pwd)/.venv/bin/python"}
cd "$HERE"
"$PY" ../tools/gen_reference.py --check
pandoc USER_GUIDE.md -f markdown-implicit_figures+implicit_figures -t html5 -s \
  --css guide.css --metadata lang=en -o USER_GUIDE.html
# The PDFs use a copy without the <link>, so the stylesheets passed below apply in order.
pandoc USER_GUIDE.md -f markdown-implicit_figures+implicit_figures -t html5 -s \
  --metadata lang=en -o .print.html
"$PY" - <<'PYEOF'
import re
from weasyprint import CSS, HTML
# Drop pandoc's built-in <style> so only guide.css (and the size overrides) apply.
src = re.sub(r"<style>.*?</style>", "", open(".print.html", encoding="utf-8").read(), count=1, flags=re.S)
html = HTML(string=src, base_url=".")
# A4 is the main edition; A5 and B5 are pocket/book-sized copies of the same text.
for size, out, extra in (("A4", "USER_GUIDE.pdf", []),
                         ("A5", "USER_GUIDE-A5.pdf", ["guide-small.css"]),
                         ("B5", "USER_GUIDE-B5.pdf", ["guide-small.css"])):
    sheets = [CSS("guide.css")] + [CSS(f) for f in extra] + [CSS(string=f"@page {{ size: {size}; }}")]
    doc = html.render(stylesheets=sheets)
    doc.write_pdf(out)
    print(len(doc.pages), "pages ->", out)
PYEOF
rm -f .print.html
