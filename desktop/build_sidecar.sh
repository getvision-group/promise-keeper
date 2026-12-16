#!/usr/bin/env bash
# Build the Python engine as a single executable for the Tauri app.
# Usage: desktop/build_sidecar.sh [python]   (run from the repository root)
set -euo pipefail
PY="${1:-python3}"
TRIPLE="$(rustc -vV | sed -n 's/^host: //p')"
EXT=""; [[ "$TRIPLE" == *windows* ]] && EXT=".exe"
SEP=":"; [[ "$TRIPLE" == *windows* ]] && SEP=";"
"$PY" -m pip install -q -e ".[all]" "pyinstaller>=6.10"
"$PY" -m PyInstaller --noconfirm --clean --onefile --name promise-keeper-server \
  --distpath desktop/build/dist --workpath desktop/build/work --specpath desktop/build \
  --add-data "../../promise_keeper/dashboard${SEP}promise_keeper/dashboard" \
  --add-data "../../promise_keeper/demo.json${SEP}promise_keeper" \
  --collect-submodules promise_keeper \
  --hidden-import google_auth_oauthlib.flow --hidden-import google.oauth2.credentials \
  --hidden-import google.auth.transport.requests --hidden-import msal \
  --collect-submodules anthropic --collect-submodules mcp.server --collect-submodules mcp.shared --collect-submodules mcp.client \
  desktop/server_entry.py
mkdir -p desktop/src-tauri/binaries
cp "desktop/build/dist/promise-keeper-server${EXT}" "desktop/src-tauri/binaries/promise-keeper-server-${TRIPLE}${EXT}"
echo "sidecar: desktop/src-tauri/binaries/promise-keeper-server-${TRIPLE}${EXT}"
