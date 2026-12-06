#!/usr/bin/env bash
# render.sh: render the Mermaid sources in report/diagrams to report/figures/*.svg + *.png (T13).
# Why: diagrams live as text (diff-able, editable) and are rendered on demand with mermaid-cli via npx.
# Uses the locally installed Chrome/Edge (PUPPETEER_SKIP_DOWNLOAD) so no 150 MB Chromium download is needed.
# If Node is missing the .mmd files stay the source of truth (paste them into https://mermaid.live).
set -euo pipefail
cd "$(dirname "$0")"
FIG=../figures
MMDC_VERSION=12.2.0
if ! command -v npx >/dev/null; then
  echo "npx not found: install Node.js, or paste the .mmd files into mermaid.live" >&2
  exit 1
fi
BROWSER="${PUPPETEER_EXECUTABLE_PATH:-}"
for cand in "/c/Program Files/Google/Chrome/Application/chrome.exe" \
            "/c/Program Files (x86)/Microsoft/Edge/Application/msedge.exe" \
            /usr/bin/chromium /usr/bin/google-chrome /opt/pw-browsers/chromium; do
  if [ -z "$BROWSER" ] && [ -x "$cand" ]; then BROWSER="$cand"; fi
done
CFG=$(mktemp)
if [ -n "$BROWSER" ]; then
  WIN_BROWSER=$( (command -v cygpath >/dev/null && cygpath -m "$BROWSER") || echo "$BROWSER")
  printf '{"executablePath": "%s", "args": ["--no-sandbox"]}\n' "$WIN_BROWSER" >"$CFG"
  export PUPPETEER_SKIP_DOWNLOAD=1
else
  echo '{"args": ["--no-sandbox"]}' >"$CFG"
fi
for src in architecture dataflow firmware_flowchart sequence_cmd; do
  for ext in svg png; do
    extra=()
    [ "$ext" = png ] && extra=(-s 2 -b white)
    npx -y "@mermaid-js/mermaid-cli@$MMDC_VERSION" -q -p "$CFG" -i "$src.mmd" -o "$FIG/$src.$ext" "${extra[@]}"
  done
  echo "rendered $src"
done
rm -f "$CFG"
