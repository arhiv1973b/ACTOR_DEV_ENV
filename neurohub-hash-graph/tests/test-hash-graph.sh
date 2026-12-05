#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
tmp_dir="$(mktemp -d)"
trap 'rm -rf "$tmp_dir"' EXIT

printf '{"ok":true}\n' > "$tmp_dir/state.json"
bash "$ROOT_DIR/hash-graph.sh" build "$tmp_dir/state.json" "$tmp_dir/graph.json"
bash "$ROOT_DIR/record-audit-link.sh" "$tmp_dir/link.json" "$tmp_dir/state.json"
bash "$ROOT_DIR/verify-audit-link.sh" "$tmp_dir/link.json" "$tmp_dir/state.json"
echo "TEST-HASH-GRAPH: OK"
