#!/usr/bin/env bash
# GramPool on localhost (macOS / Linux): same as  python3 run.py  (see RUNNING.md)
cd "$(dirname "$0")"
for py in python3.12 python3.13 python3.14 python3.11 python3; do
  if command -v "$py" >/dev/null 2>&1; then exec "$py" run.py "$@"; fi
done
echo "Python 3.11+ was not found. Install Python 3.12 from python.org." >&2
exit 1
