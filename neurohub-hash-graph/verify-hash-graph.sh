#!/usr/bin/env bash
set -euo pipefail

pub_key="${1:-}"
graph_file="${2:-}"
state_file="${3:-}"
[[ -n "$pub_key" && -f "$pub_key" && -n "$graph_file" && -f "$graph_file" && -n "$state_file" && -f "$state_file" ]]

sig_b64="$(jq -r '.signature_b64 // empty' "$graph_file")"
[[ -n "$sig_b64" ]]

tmp_sig="$(mktemp)"
trap 'rm -f "$tmp_sig"' EXIT

printf '%s' "$sig_b64" | base64 -d > "$tmp_sig"
openssl pkeyutl -verify -pubin -inkey "$pub_key" -rawin -in "$state_file" -sigfile "$tmp_sig" >/dev/null
