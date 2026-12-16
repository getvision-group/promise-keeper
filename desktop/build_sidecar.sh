#!/usr/bin/env bash
# Build the Python engine as a single executable for the Tauri app.
# Usage: desktop/build_sidecar.sh [python]   (run from the repository root)
set -euo pipefail
PY="${1:-python3}"
TRIPLE="$(rustc -vV | sed -n 's/^host: //p')"
EXT=""; [[ "$TRIPLE" == *windows* ]] && EXT=".exe"
SEP=":"; [[ "$TRIPLE" == *windows* ]] && SEP=";"
"$PY" -m pip install -q -e ".[all]" "pyinstaller>=6.10"
"$PY" -m PyInstaller --noconfirm --clean --onedir --name promise-keeper-server \
  --distpath desktop/build/dist --workpath desktop/build/work --specpath desktop/build \
  --add-data "../../promise_keeper/dashboard${SEP}promise_keeper/dashboard" \
  --add-data "../../promise_keeper/demo.json${SEP}promise_keeper" \
  --collect-submodules promise_keeper \
  --hidden-import google_auth_oauthlib.flow --hidden-import google.oauth2.credentials \
  --hidden-import google.auth.transport.requests --hidden-import msal \
  --collect-submodules anthropic --collect-submodules mcp.server --collect-submodules mcp.shared --collect-submodules mcp.client \
  desktop/server_entry.py
# The engine ships as a folder (fast start: unpacked once, not on every launch).
rm -rf desktop/src-tauri/engine
mkdir -p desktop/src-tauri
cp -R "desktop/build/dist/promise-keeper-server" desktop/src-tauri/engine
# Licences of everything bundled, shipped inside the app (see scripts/third_party_notices.py).
"$PY" scripts/third_party_notices.py desktop/src-tauri/engine/THIRD-PARTY-NOTICES.txt
echo "engine: desktop/src-tauri/engine/promise-keeper-server${EXT}"
