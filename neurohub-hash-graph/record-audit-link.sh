#!/usr/bin/env bash
set -euo pipefail

link_file="${1:-}"
target_file="${2:-}"
[[ -n "$link_file" && -n "$target_file" && -f "$target_file" ]]

digest="$(sha256sum "$target_file" | awk '{print $1}')"
printf '{"target":"%s","sha256":"%s"}\n' "$target_file" "$digest" > "$link_file"
