#!/usr/bin/env python3
"""
CASE-MACHERET-1997-2026 Chronology Manifest Audit, SHA-256 & Ed25519 Sealing Script
Author: Alexei Macheret (IDNP: 2000001159655)
Contextual Identifier: A©TOR_KEY="# [⚖ A©tor Declaration]"
"""

import os
import sys
import json
import hashlib
from pathlib import Path
from datetime import datetime, timezone

try:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    HAS_CRYPTO = True
except ImportError:
    HAS_CRYPTO = False

MANIFEST_FILENAME = "CASE-MACHERET-1997-2026_chronology_manifest.json"
EXPECTED_SHA256 = "18275176ad4b8d8543965878daf7ef717cbbb9d3c4d7da0da994fab808d6cdf8"

AUTHOR_DECLARATION = {
    "A©TOR_KEY": "# [⚖ A©tor Declaration]",
    "signature_mark": "Ⓐ Алексей Мачерет",
    "author": "Мачерет Алексей Артурович"
}


def compute_raw_sha256(file_path: Path) -> tuple[str, int]:
    """Потоковый расчет SHA-256 по сырым байтам файла."""
    hasher = hashlib.sha256()
    total_bytes = 0
    with open(file_path, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
            total_bytes += len(chunk)
    return hasher.hexdigest(), total_bytes


def audit_manifest(manifest_path: Path, expected_hash: str | None = EXPECTED_SHA256) -> bytes | None:
    print(f"[*] Audit target: {manifest_path}")
    if not manifest_path.exists():
        print(f"[!] ERROR: File not found: {manifest_path}")
        return None

    raw_bytes = manifest_path.read_bytes()

    # 1. Проверка кодировки UTF-8 без BOM
    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        print("[!] ERROR: UTF-8 BOM (EF BB BF) detected. Strict policy violation.")
        return None
    print("[+] Encoding: UTF-8 without BOM confirmed.")

    # 2. Проверка сырой контрольной суммы SHA-256
    computed_hash = hashlib.sha256(raw_bytes).hexdigest()
    print(f"[+] Raw byte size : {len(raw_bytes)} bytes")
    print(f"[+] Computed SHA256: {computed_hash}")

    if expected_hash:
        print(f"[+] Expected SHA256: {expected_hash}")
        if computed_hash != expected_hash:
            print("[!] ERROR: SHA-256 mismatch!")
            return None
        print("[+] Checksum match: VERIFIED.")

    # 3. Валидация структуры 4 изолированных слоев
    try:
        data = json.loads(raw_bytes.decode("utf-8"))
    except Exception as exc:
        print(f"[!] ERROR: Invalid JSON: {exc}")
        return None

    required_sections = [
        "manifest_metadata",
        "primary_evidence",
        "integrity_and_chain_of_custody",
        "analytical_logic",
        "working_hypotheses",
    ]
    missing = [sec for sec in required_sections if sec not in data]
    if missing:
        print(f"[!] ERROR: Missing required sections: {missing}")
        return None

    # 3.1. Проверка сохранности эталонного идентификатора A©TOR_KEY без искажений
    author_id = data.get("manifest_metadata", {}).get("author_identity", {})
    if author_id.get("author_key") != AUTHOR_DECLARATION["A©TOR_KEY"]:
        print("[!] ERROR: A©TOR_KEY integrity violation detected!")
        return None
    print(f"[+] Author key verified: A©TOR_KEY=\"{AUTHOR_DECLARATION['A©TOR_KEY']}\"")

    # 4. Проверка отсутствия синтетических хэшей в слотах
    slots = data.get("integrity_and_chain_of_custody", {}).get("evidence_hash_slots", [])
    pending_count = sum(1 for s in slots if s.get("sha256_raw_bytes") is None)
    verified_count = len(slots) - pending_count
    print(f"[+] Evidence slots : {len(slots)} total ({verified_count} verified, {pending_count} pending raw hash)")

    return raw_bytes


def seal_ed25519(raw_bytes: bytes, manifest_path: Path, key_path: Path) -> None:
    if not HAS_CRYPTO:
        print("[!] WARNING: 'cryptography' package not installed. Run: pip install cryptography")
        return

    if key_path.exists():
        private_key = serialization.load_pem_private_key(key_path.read_bytes(), password=None)
    else:
        private_key = Ed25519PrivateKey.generate()
        key_path.write_bytes(
            private_key.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.NoEncryption(),
            )
        )
        print(f"[+] Generated new Ed25519 private key: {key_path}")

    public_key = private_key.public_key()
    pub_path = key_path.with_suffix(".pub")
    pub_path.write_bytes(
        public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )

    signature = private_key.sign(raw_bytes)
    sig_path = manifest_path.with_suffix(".json.sig")
    sig_path.write_text(signature.hex() + "\n", encoding="utf-8")

    # Немедленная перекрестная проверка подписи
    public_key.verify(signature, raw_bytes)
    print(f"[+] Ed25519 signature written : {sig_path}")
    print(f"[+] Ed25519 public key written: {pub_path}")
    print("[SUCCESS] Cryptographic seal verified.")


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(MANIFEST_FILENAME)
    expected = None if len(sys.argv) > 1 and target.name != MANIFEST_FILENAME else EXPECTED_SHA256

    verified_bytes = audit_manifest(target, expected_hash=expected)
    if verified_bytes is None:
        sys.exit(1)

    if "--sign" in sys.argv:
        seal_ed25519(verified_bytes, target, Path("actor_ed25519.pem"))
