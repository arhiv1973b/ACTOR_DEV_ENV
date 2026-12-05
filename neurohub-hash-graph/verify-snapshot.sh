#!/usr/bin/env bash
set -euo pipefail

snapshot_file="${1:-}"
[[ -n "$snapshot_file" && -f "$snapshot_file" ]]

ts="$(jq -r '.snapshot_time_utc // empty' "$snapshot_file")"
[[ -n "$ts" ]]

python3 -c '
import sys
from datetime import datetime, timezone

ts_val = sys.argv[1]
if not ts_val.endswith("Z"):
    sys.exit(1)
parsed = datetime.fromisoformat(ts_val[:-1] + "+00:00")
if parsed.tzinfo != timezone.utc:
    sys.exit(1)
' "$ts" || exit 1
