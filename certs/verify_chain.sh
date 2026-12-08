#!/usr/bin/env bash
set -euo pipefail

CA_BUNDLE="/etc/ssl/certs/ca-certificates.crt"

echo "[1] Verify intermediate CA"

openssl verify \
  -x509_strict \
  -CAfile "$CA_BUNDLE" \
  certs/certum-intermediate.crt

echo "[2] Verify intermediate fingerprint"

ACTUAL=$(openssl x509 \
  -in certs/certum-intermediate.crt \
  -noout \
  -fingerprint \
  -sha256 \
  | cut -d= -f2 \
  | tr -d ':')

EXPECTED=$(cat certs/certum-intermediate.sha256)

if [ "$ACTUAL" != "$EXPECTED" ]; then
  echo "[ERROR] Fingerprint mismatch!"
  echo "Actual:   $ACTUAL"
  echo "Expected: $EXPECTED"
  exit 1
fi

echo "[3] Verify apostila.gov.md"

echo | openssl s_client \
  -connect apostila.gov.md:443 \
  -servername apostila.gov.md \
  -verify_hostname apostila.gov.md \
  -verify_return_error \
  -CAfile "$CA_BUNDLE" \
  > /tmp/s_client.log

grep -q "Verify return code: 0 (ok)" \
  /tmp/s_client.log

echo "[OK] TLS validation passed"
