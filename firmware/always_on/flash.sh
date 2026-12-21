#!/usr/bin/env bash
# DESTRUCTIVE flash wrapper for firmware/always_on. Requires --yes.
set -euo pipefail
exec python3 "$(dirname "$0")/flash_fmc.py" "$@"
