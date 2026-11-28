#!/usr/bin/env bash
# Convenience wrapper — list / preview / swap brag music.
set -euo pipefail
SCRIPT="$HOME/.cursor/skills/brag/scripts/set-brag-music.mjs"
exec node "$SCRIPT" "$@"
