#!/usr/bin/env python3
"""
CASE-MACHERET-1997-2026 Ed25519 Signature & SHA-256 Verification Utility

Author: Мачерет Алексей Артурович
Contextual Identifier: A©TOR_KEY="# [⚖ A©tor Declaration]"

Назначение:
- Проверка существования манифеста.
- Проверка UTF-8 без BOM.
- Расчёт SHA-256 по сырым байтам.
- Проверка наличия подписи Ed25519.
- Проверка наличия открытого ключа.
- Проверка корректности PEM-ключа.
- Проверка корректности HEX-подписи.
- Проверка криптографической подписи Ed25519.
"""

import hashlib
import sys
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

DEFAULT_MANIFEST = "CASE-MACHERET-1997-2026_chronology_manifest.json"
PUBLIC_KEY_FILE = "actor_ed25519.pub"


def fail(message: str) -> bool:
    print(message)
    return False


def verify_file(manifest_path: Path) -> bool:
    print(f"[*] Verifying manifest: {manifest_path}")

    if not manifest_path.exists():
        return fail(
            f"[!] ERROR: File not found: {manifest_path}"
        )

    if not manifest_path.is_file():
        return fail(
            f"[!] ERROR: Not a regular file: {manifest_path}"
        )

    try:
        raw_bytes = manifest_path.read_bytes()
    except OSError as exc:
        return fail(
            f"[!] ERROR: Unable to read manifest: {exc}"
        )

    if len(raw_bytes) == 0:
        return fail(
            "[!] ERROR: Manifest file is empty."
        )

    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        return fail(
            "[!] ERROR: UTF-8 BOM detected."
        )

    try:
        raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        return fail(
            f"[!] ERROR: Manifest is not valid UTF-8: {exc}"
        )

    computed_sha256 = hashlib.sha256(raw_bytes).hexdigest()

    if len(computed_sha256) != 64:
        return fail(
            "[!] ERROR: Invalid SHA-256 digest length."
        )

    print(f"[+] Raw byte size : {len(raw_bytes)} bytes")
    print(f"[+] Computed SHA256: {computed_sha256}")

    sig_path = manifest_path.with_suffix(".json.sig")
    pub_path = Path(PUBLIC_KEY_FILE)

    if not sig_path.exists():
        print(
            f"[!] WARNING: Signature file not found: {sig_path}"
        )
        print(
            "[+] SHA-256 verification completed."
        )
        return True

    if not pub_path.exists():
        return fail(
            f"[!] ERROR: Public key not found: {pub_path}"
        )

    try:
        pub_key_bytes = pub_path.read_bytes()
    except OSError as exc:
        return fail(
            f"[!] ERROR: Unable to read public key: {exc}"
        )

    try:
        public_key = serialization.load_pem_public_key(
            pub_key_bytes
        )
    except Exception as exc:
        return fail(
            f"[!] ERROR: Invalid PEM public key: {exc}"
        )

    if not isinstance(public_key, Ed25519PublicKey):
        return fail(
            "[!] ERROR: Loaded key is not an Ed25519 public key."
        )

    try:
        sig_hex = sig_path.read_text(
            encoding="utf-8"
        ).strip()
    except UnicodeDecodeError as exc:
        return fail(
            f"[!] ERROR: Signature file is not valid UTF-8: {exc}"
        )
    except OSError as exc:
        return fail(
            f"[!] ERROR: Unable to read signature file: {exc}"
        )

    if not sig_hex:
        return fail(
            "[!] ERROR: Signature file is empty."
        )

    try:
        signature = bytes.fromhex(sig_hex)
    except ValueError as exc:
        return fail(
            f"[!] ERROR: Invalid signature hex: {exc}"
        )

    try:
        public_key.verify(signature, raw_bytes)
    except Exception as exc:
        return fail(
            f"[!] ERROR: Signature verification failed: {exc}"
        )

    print(
        f"[+] Ed25519 Signature: VERIFIED successfully using {pub_path.name}"
    )

    return True


def main() -> int:
    target = (
        Path(sys.argv[1])
        if len(sys.argv) > 1
        else Path(DEFAULT_MANIFEST)
    )

    success = verify_file(target)

    if success:
        print("[SUCCESS] Verification completed successfully.")
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
