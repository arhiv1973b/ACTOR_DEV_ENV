#!/usr/bin/env bash
set -euo pipefail

cmd="${1:-status}"
case "$cmd" in
  status)
    printf '{"rotational_memory":"ready"}\n'
    ;;
  *)
    echo "Usage: $0 status" >&2
    exit 2
    ;;
esac
