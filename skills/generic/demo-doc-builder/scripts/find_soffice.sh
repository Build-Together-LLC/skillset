# Source this file, then: SOFFICE_BIN="$(find_soffice)". Empty when LibreOffice is not found.
# SOFFICE=/path/to/soffice wins, so an app that is not installed (for example inside a mounted disk image) works too.
find_soffice() {
  local c
  for c in "${SOFFICE:-}" "$(command -v soffice || true)" "$(command -v libreoffice || true)" \
    /Applications/LibreOffice.app/Contents/MacOS/soffice "$HOME/Applications/LibreOffice.app/Contents/MacOS/soffice" \
    /snap/bin/libreoffice "/c/Program Files/LibreOffice/program/soffice.exe"; do
    if [ -n "$c" ] && [ -x "$c" ]; then echo "$c"; return 0; fi
  done
  return 0
}
