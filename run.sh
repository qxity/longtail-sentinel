#!/bin/sh
# LongTail Sentinel — one-command run. Python 3.12+ stdlib only.
set -e
cd "$(dirname "$0")"
python3 main.py "$@"
