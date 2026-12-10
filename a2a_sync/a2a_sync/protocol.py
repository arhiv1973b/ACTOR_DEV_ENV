from __future__ import annotations

import base64
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from jsonschema import Draft202012Validator

PROTOCOL_VERSION = "A2A-SYNC/1.0"
_SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schemas" / "messages.schema.json"
_SCHEMA_DATA = json.loads(_SCHEMA_PATH.read_text(encoding="utf-8"))
_VALIDATOR = Draft202012Validator(_SCHEMA_DATA)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def canonical_json(data: dict[str, Any]) -> bytes:
    return json.dumps(
        data,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")


def generate_ed25519_keypair() -> tuple[Ed25519PrivateKey, Ed25519PublicKey]:
    priv = Ed25519PrivateKey.generate()
    return priv, priv.public_key()


def sign_message(message: dict[str, Any], private_key: Ed25519PrivateKey) -> str:
    body = {k: v for k, v in message.items() if k != "signature"}
    sig_bytes = private_key.sign(canonical_json(body))
    return base64.b64encode(sig_bytes).decode("ascii")


def verify_message(message: dict[str, Any], public_key: Ed25519PublicKey) -> bool:
    sig_b64 = message.get("signature")
    if not isinstance(sig_b64, str) or not sig_b64:
        return False
    body = {k: v for k, v in message.items() if k != "signature"}
    try:
        sig_bytes = base64.b64decode(sig_b64, validate=True)
        public_key.verify(sig_bytes, canonical_json(body))
        return True
    except (InvalidSignature, ValueError):
        return False


def validate_schema(message: dict[str, Any]) -> None:
    _VALIDATOR.validate(message)


def check_timestamp(timestamp_utc: str, max_skew_seconds: int = 30) -> bool:
    try:
        ts = datetime.fromisoformat(timestamp_utc.replace("Z", "+00:00"))
        if ts.tzinfo is None:
            return False
        now = datetime.now(timezone.utc)
        return abs((now - ts).total_seconds()) <= max_skew_seconds
    except ValueError:
        return False


class ReplayGuard:
    """Tracks seen (sender, nonce) pairs with TTL expiry to prevent replay attacks."""

    def __init__(self, ttl_seconds: int = 60) -> None:
        self.ttl_seconds = ttl_seconds
        self._seen: dict[tuple[str, str], float] = {}

    def _prune(self, now: float) -> None:
        expired = [k for k, exp in self._seen.items() if exp <= now]
        for k in expired:
            del self._seen[k]

    def check_and_record(self, sender: str, nonce: str) -> bool:
        now = time.monotonic()
        self._prune(now)
        key = (sender, nonce)
        if key in self._seen:
            return False
        self._seen[key] = now + self.ttl_seconds
        return True
