#!/usr/bin/env bash
# Convert a .docx to PDF and build contact sheets (8 pages each) so you can SEE the layout.
#   render_check.sh guide.docx          -> prints the page count, the sheet paths and the PDF path
# Look at every sheet before you hand the document over. Needs LibreOffice; pages are drawn with PyMuPDF (setup.sh).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
[ -f "${1:-}" ] || { echo "usage: render_check.sh file.docx"; exit 2; }
HOME_DIR="${DEMO_DOC_HOME:-$HOME/.cache/demo-doc-builder}"
OUT="${DEMO_DOC_RENDER:-$HOME/demo-doc-render}"   # not hidden: a snap libreoffice cannot use dot-folders
. "$HERE/find_soffice.sh"
SOFFICE_BIN="$(find_soffice)"
[ -n "$SOFFICE_BIN" ] || { echo "libreoffice not found, cannot render. Install it, or set SOFFICE=/path/to/soffice"; exit 2; }
PY="$HOME_DIR/venv/bin/python"
"$PY" -c "import pymupdf" 2>/dev/null || { echo "PyMuPDF missing: run $HERE/setup.sh"; exit 2; }

mkdir -p "$OUT"
rm -f "$OUT"/input.docx "$OUT"/input.pdf "$OUT"/sheet*.png      # only this script's own files
# Convert a copy that lives in a non-hidden folder (snap libreoffice cannot touch ~/.claude or ~/.cache).
cp "$1" "$OUT/input.docx"
PROFILE="$("$PY" -c 'import pathlib, sys; print(pathlib.Path(sys.argv[1]).resolve().as_uri())' "$OUT")/profile"
LIMIT="$(command -v timeout || command -v gtimeout || true)"      # macOS has neither by default
# A private profile: a LibreOffice the user already has open does not block the conversion.
${LIMIT:+"$LIMIT" 240} "$SOFFICE_BIN" -env:UserInstallation="$PROFILE" --headless --convert-to pdf --outdir "$OUT" "$OUT/input.docx" >"$OUT/convert.log" 2>&1 || true
[ -f "$OUT/input.pdf" ] || { echo "conversion failed:"; tail -5 "$OUT/convert.log"; exit 1; }

"$PY" - "$OUT" <<'PY'
import sys

import pymupdf
from PIL import Image

out = sys.argv[1]
pages = []
for page in pymupdf.open(f"{out}/input.pdf"):
    pix = page.get_pixmap(dpi=55)
    pages.append(Image.frombytes("RGB", (pix.width, pix.height), pix.samples))
print("Pages:", len(pages))
w, h = pages[0].size
for k in range(0, len(pages), 8):
    sheet = Image.new("RGB", (w * 4 + 18, h * 2 + 6), (110, 110, 110))
    for i, im in enumerate(pages[k:k + 8]):
        sheet.paste(im, ((i % 4) * (w + 6), (i // 4) * (h + 6)))
    sheet.save(f"{out}/sheet{k // 8}.png")
    print(f"{out}/sheet{k // 8}.png")
PY
echo "pdf: $OUT/input.pdf"
