#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 || -z "$1" ]]; then
  printf 'Usage: %s <private-output-path>\n' "${0##*/}" >&2
  exit 2
fi

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
SRC="$SCRIPT_DIR/xctl.c"
OUT="$1"

if [[ ! -x "$OUT" || "$SRC" -nt "$OUT" ]]; then
  gcc -O2 -Wall -Wextra "$SRC" -lX11 -lXtst -o "$OUT"
fi

printf '%s\n' "$OUT"
