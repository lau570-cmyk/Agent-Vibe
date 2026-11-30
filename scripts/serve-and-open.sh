#!/bin/bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"
source .venv/bin/activate

LOG="$(mktemp "${TMPDIR:-/tmp}/mac-agent-serve.XXXXXX")"
python -m agent --serve --port 8765 >"$LOG" 2>&1 &
SERVER_PID=$!

URL=""
for _ in $(seq 1 20); do
  URL="$(grep -o 'http://127\.0\.0\.1:8765/?token=[^ ]*' "$LOG" | head -1 || true)"
  if [[ -n "$URL" ]]; then break; fi
  sleep 0.5
done

if [[ -n "$URL" ]]; then
  open "$URL"
  echo "Interface ouverte dans Safari : $URL"
  echo "Serveur en arrière-plan (PID $SERVER_PID), log : $LOG"
  echo "Arrêt : kill $SERVER_PID"
else
  echo "URL introuvable, contenu du log ($LOG) :" >&2
  cat "$LOG" >&2
fi
