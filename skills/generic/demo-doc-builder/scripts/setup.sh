#!/usr/bin/env bash
# One-time (and idempotent) setup for demo-doc-builder.
# Creates ~/.cache/demo-doc-builder with a Python venv (python-docx, Pillow, PyMuPDF) and playwright-core.
set -euo pipefail
HOME_DIR="${DEMO_DOC_HOME:-$HOME/.cache/demo-doc-builder}"
mkdir -p "$HOME_DIR"

# Rebuild the venv when its python no longer runs (it pointed at an interpreter that was removed or upgraded).
if ! "$HOME_DIR/venv/bin/python" -c '' 2>/dev/null; then
  python3 -m venv --clear "$HOME_DIR/venv"
fi
"$HOME_DIR/venv/bin/pip" install -q --upgrade python-docx pillow pymupdf

if [ ! -d "$HOME_DIR/node_modules/playwright-core" ]; then
  (cd "$HOME_DIR" && { [ -f package.json ] || npm init -y >/dev/null; } && npm install --silent playwright-core)
fi

HERE="$(cd "$(dirname "$0")" && pwd)"
. "$HERE/find_soffice.sh"
BROWSER="$(node "$HERE/browser.js")"
[ -n "$BROWSER" ] || BROWSER="$(ls "$HOME"/.cache/ms-playwright/chromium-*/chrome-linux*/chrome 2>/dev/null | head -1 || true)"
SOFFICE_BIN="$(find_soffice)"

echo "demo-doc-builder home : $HOME_DIR"
echo "python (docx, PIL)    : $HOME_DIR/venv/bin/python"
echo "playwright-core       : $HOME_DIR/node_modules/playwright-core"
echo "browser               : ${BROWSER:-NOT FOUND (install Chrome or set CHROME=/path)}"
echo "libreoffice (preview) : ${SOFFICE_BIN:-not found (render check will not run; install it or set SOFFICE)}"
