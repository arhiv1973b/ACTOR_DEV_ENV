#!/usr/bin/env bash
set -euo pipefail

link_file="${1:-}"
target_file="${2:-}"
[[ -n "$link_file" && -f "$link_file" && -n "$target_file" && -f "$target_file" ]]

expected="$(jq -r '.sha256 // empty' "$link_file")"
actual="$(sha256sum "$target_file" | awk '{print $1}')"
[[ -n "$expected" && "$expected" == "$actual" ]]
