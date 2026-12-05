#!/usr/bin/env bash
set -euo pipefail

mode="${1:-help}"
case "$mode" in
  build)
    state_file="${2:-}"
    out_file="${3:-}"
    [[ -n "$state_file" && -f "$state_file" && -n "$out_file" ]]
    digest="$(sha256sum "$state_file" | awk '{print $1}')"
    printf '{"algorithm":"sha256","root":"%s"}\n' "$digest" > "$out_file"
    ;;
  *)
    echo "Usage: $0 build <state.json> <graph.json>" >&2
    exit 2
    ;;
esac
