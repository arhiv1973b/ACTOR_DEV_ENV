#!/usr/bin/env bash
set -euo pipefail

priv_key="${1:-}"
out_graph="${2:-}"
state_file="${3:-}"
[[ -n "$priv_key" && -f "$priv_key" && -n "$out_graph" && -n "$state_file" && -f "$state_file" ]]

tmp_sig="$(mktemp)"
trap 'rm -f "$tmp_sig"' EXIT

openssl pkeyutl -sign -inkey "$priv_key" -rawin -in "$state_file" -out "$tmp_sig"
sig_b64="$(base64 -w 0 "$tmp_sig" 2>/dev/null || base64 "$tmp_sig" | tr -d '\n')"
root_hash="$(sha256sum "$state_file" | awk '{print $1}')"

printf '{"alg":"Ed25519","root":"%s","signature_b64":"%s"}\n' "$root_hash" "$sig_b64" > "$out_graph"
