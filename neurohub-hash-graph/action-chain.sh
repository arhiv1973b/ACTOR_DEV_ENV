#!/usr/bin/env bash
set -euo pipefail

action="${1:-help}"
case "$action" in
  append)
    chain_file="${2:-}"
    payload="${3:-}"
    [[ -n "$chain_file" && -n "$payload" ]]
    digest="$(printf '%s' "$payload" | sha256sum | awk '{print $1}')"
    printf '{"payload":%s,"digest":"%s"}\n' "$payload" "$digest" >> "$chain_file"
    ;;
  *)
    echo "Usage: $0 append <chain.jsonl> <json-payload>" >&2
    exit 2
    ;;
esac
