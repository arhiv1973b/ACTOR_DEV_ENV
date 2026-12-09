#!/usr/bin/env python3
"""
CASE-MACHERET-1997-2026 Batch Raw-Byte SHA-256 Hasher & Manifest v2 Builder
Strict Chain-of-Custody Forensic Edition with 12 Hardened Security & Integrity Checks
Author: Мачерет Алексей Артурович (Alexei Macheret / Alexei Maceret)
IDNP: 2000001159655
Contextual Identifier: A©TOR_KEY="# [⚖ A©tor Declaration]"
"""

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    HAS_CRYPTO = True
except ImportError:
    HAS_CRYPTO = False

V1_MANIFEST = "CASE-MACHERET-1997-2026_chronology_manifest.json"
V1_EXPECTED_SHA256 = "18275176ad4b8d8543965878daf7ef717cbbb9d3c4d7da0da994fab808d6cdf8"
V2_MANIFEST = "CASE-MACHERET-1997-2026_chronology_manifest_v2.json"
DEFAULT_MAP_FILE = "slot_mapping.json"
EXPECTED_SLOT_COUNT = 15

AUTHOR_DECLARATION = {
    "A©TOR_KEY": "# [⚖ A©tor Declaration]",
    "signature_mark": "Ⓐ Алексей Мачерет",
    "author": "Мачерет Алексей Артурович",
}

# Ключевые маркеры для автоматического поиска файлов по 15 слотам
SLOT_SEARCH_TOKENS = {
    "EVT-1998-10-13-01": ["1-568", "7H2Q3790FZEI5", "FL2VB340JYEG5"],
    "EVT-2003-02-21-02": ["1-272", "5S2WF92X7X4R8"],
    "EVT-2003-11-12-03": ["1-649", "DR4Y1584JW9F4", "8I6O30ASHY6M6"],
    "EVT-2006-11-08-04": ["1-989", "3R3T11BQ6TJI1", "FJXU588SHPDP2"],
    "EVT-2008-03-19-05": ["1-157", "3S6V078ZELJK9"],
    "EVT-2009-02-03-07": ["1a-42", "6R3U2Y63JZ6M3", "CK5O133ZKLJE8"],
    "EVT-2009-07-21-08": ["1ra-834", "5GTUD58SJQ5N6", "CG0T6Y1TBUEL7"],
    "EVT-2021-04-05-09": ["C013564402308", "CNDDCM"],
    "EVT-2022-02-10-11": ["13_22", "13-22", "Cricova", "Крикова"],
    "EVT-2022-06-08-12": ["1ra-719", "DLTP7B8ZHWGQ7"],
    "EVT-2023-08-15-13": ["CJMD-23-090634", "007392"],
    "EVT-2026-10-01-14": ["269", "Hasdeu", "Хашдеу"],
    "EVT-2026-11-09-15": ["M-3808", "3808"],
    "EVT-2026-11-18-16": ["3-2917", "2-26147280"],
    "EVT-2026-12-04-17": ["EC0079904", "EC 0079904", "0079904"],
}

HTML_ENTITY_RE = re.compile(r"&(?:gt|lt|amp|quot);|&#(?:\d+|x[0-9a-fA-F]+);")


def detect_html_entities(text: str, context_name: str) -> None:
    """Запрещает нежелательное HTML-экранирование в критических полях."""
    matches = sorted(set(HTML_ENTITY_RE.findall(text)))
    if matches:
        raise ValueError(f"[!] ERROR: HTML entities detected in {context_name}: {', '.join(matches)}")


def validate_unique_event_ids(slots):
    """Проверка уникальности event_id в слотах."""
    seen = set()
    for slot in slots:
        eid = slot.get("event_id")
        if eid in seen:
            raise ValueError(f"[!] ERROR: Duplicate event_id detected: {eid}")
        seen.add(eid)


def compute_raw_sha256(file_path):
    """Потоковый расчет SHA-256 и размера в байтах по сырому содержимому файла."""
    hasher = hashlib.sha256()
    byte_size = 0
    with open(file_path, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            hasher.update(chunk)
            byte_size += len(chunk)
    return hasher.hexdigest(), byte_size


def load_or_create_ed25519(key_path):
    if not HAS_CRYPTO:
        raise RuntimeError("Пакет 'cryptography' не установлен. Установите: pip install cryptography")
    if key_path.exists():
        priv = serialization.load_pem_private_key(key_path.read_bytes(), password=None)
    else:
        priv = Ed25519PrivateKey.generate()
        key_path.write_bytes(
            priv.private_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PrivateFormat.PKCS8,
                encryption_algorithm=serialization.NoEncryption(),
            )
        )
    if not isinstance(priv, Ed25519PrivateKey):
        raise ValueError("[!] ERROR: Loaded key is not Ed25519.")

    pub = priv.public_key()
    key_path.with_suffix(".pub").write_bytes(
        pub.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )
    return priv, pub


def verify_v1_manifest(v1_path):
    if not v1_path.exists():
        sys.exit(f"[!] ERROR: Исходный манифест не найден: {v1_path}")

    raw_bytes = v1_path.read_bytes()
    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        sys.exit("[!] ERROR: Обнаружен UTF-8 BOM в исходном манифесте.")

    try:
        raw_text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"[!] ERROR: Manifest is not valid UTF-8: {exc}")

    actual_hash = hashlib.sha256(raw_bytes).hexdigest()
    print(f"[+] V1 Manifest : {v1_path.name} ({len(raw_bytes)} bytes)")
    print(f"[+] V1 SHA-256  : {actual_hash}")

    if actual_hash != V1_EXPECTED_SHA256:
        sys.exit(f"[!] ERROR: Несовпадение контрольной суммы V1 (ожидалось {V1_EXPECTED_SHA256})")

    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"[!] ERROR: Invalid JSON in manifest: {exc}")

    required_sections = [
        "manifest_metadata",
        "primary_evidence",
        "integrity_and_chain_of_custody",
        "analytical_logic",
        "working_hypotheses",
    ]
    for section in required_sections:
        if section not in data:
            raise ValueError(f"[!] ERROR: Missing required section in V1: {section}")

    slots = data.get("integrity_and_chain_of_custody", {}).get("evidence_hash_slots", [])
    validate_unique_event_ids(slots)

    if len(slots) != EXPECTED_SLOT_COUNT:
        raise ValueError(f"[!] ERROR: Expected {EXPECTED_SLOT_COUNT} slots, found {len(slots)}")

    required_slot_keys = {"event_id", "document_ref"}
    for idx, slot in enumerate(slots):
        missing = required_slot_keys - set(slot)
        if missing:
            raise ValueError(f"[!] ERROR: Slot at index {idx} missing required keys: {missing}")
        detect_html_entities(str(slot.get("event_id", "")), f"slot[{idx}].event_id")
        detect_html_entities(str(slot.get("document_ref", "")), f"slot[{idx}].document_ref")

    meta_sec = data.get("manifest_metadata", {})
    author_id = meta_sec.get("author_identity", {})
    if not isinstance(author_id, dict):
        raise ValueError("[!] ERROR: author_identity must be an object.")
    if "author_key" not in author_id:
        raise ValueError("[!] ERROR: author_identity.author_key missing.")

    author_key = author_id.get("author_key", "")
    detect_html_entities(str(author_key), "manifest_metadata.author_identity.author_key")

    if author_key != AUTHOR_DECLARATION["A©TOR_KEY"]:
        sys.exit("[!] ERROR: Нарушение целостности A©TOR_KEY в исходном манифесте!")

    print(f"[+] Author Key  : A©TOR_KEY=\"{AUTHOR_DECLARATION['A©TOR_KEY']}\"")
    return data


def init_mapping_template(data, map_path):
    slots = data.get("integrity_and_chain_of_custody", {}).get("evidence_hash_slots", [])
    template = {
        "_instruction": "Укажите локальный путь к файлу для каждого event_id (или null, если файл еще не прикреплен).",
        "A©TOR_KEY": AUTHOR_DECLARATION["A©TOR_KEY"],
        "slots": {
            slot["event_id"]: {
                "document_ref": slot["document_ref"],
                "file_path": None,
            }
            for slot in slots
        },
    }
    map_path.write_text(json.dumps(template, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[+] Шаблон привязки файлов создан (UTF-8 без BOM): {map_path}")


def find_file_in_dir(evidence_dir, event_id):
    tokens = SLOT_SEARCH_TOKENS.get(event_id, [])
    if not tokens or not evidence_dir.exists():
        return None
    matches = []
    for path in evidence_dir.rglob("*"):
        if path.is_file():
            name_lower = path.name.lower()
            if any(tok.lower() in name_lower for tok in tokens):
                matches.append(path)
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        print(f"[!] WARNING [{event_id}]: найдено несколько кандидатов ({len(matches)}): {[m.name for m in matches]}. Уточните в slot_mapping.json.")
    return None


def main():
    parser = argparse.ArgumentParser(description="Пакетное заполнение 15 слотов SHA-256 и выпуск манифеста v2 (строгий режим chain-of-custody).")
    parser.add_argument("--v1", type=Path, default=Path(V1_MANIFEST), help="Путь к манифесту v1.1")
    parser.add_argument("--v2", type=Path, default=Path(V2_MANIFEST), help="Путь сохранения манифеста v2")
    parser.add_argument("--dir", type=Path, default=None, help="Папка с первичными документами для автопоиска")
    parser.add_argument("--map", type=Path, default=Path(DEFAULT_MAP_FILE), help="JSON-файл явного сопоставления путей")
    parser.add_argument("--init-map", action="store_true", help="Создать шаблон slot_mapping.json и выйти")
    parser.add_argument("--sign", action="store_true", help="Подписать слоты и итоговый файл v2 ключом Ed25519")
    args = parser.parse_args()

    data = verify_v1_manifest(args.v1)

    if args.init_map:
        init_mapping_template(data, args.map)
        return

    explicit_map = {}
    if args.map.exists():
        try:
            map_data = json.loads(args.map.read_text(encoding="utf-8"))
        except Exception as exc:
            raise ValueError(f"[!] ERROR: Invalid JSON in {args.map.name}: {exc}")

        if not isinstance(map_data, dict):
            raise ValueError(f"[!] ERROR: {args.map.name} must contain a JSON object.")
        if "slots" not in map_data:
            raise ValueError(f"[!] ERROR: {args.map.name} missing 'slots' key.")

        manifest_event_ids = {slot["event_id"] for slot in data.get("integrity_and_chain_of_custody", {}).get("evidence_hash_slots", [])}

        for eid, info in map_data.get("slots", {}).items():
            if eid not in manifest_event_ids:
                raise ValueError(f"[!] ERROR: Unknown event_id in slot_mapping.json: {eid}")
            if isinstance(info, dict) and info.get("file_path"):
                explicit_map[eid] = info["file_path"]
            elif isinstance(info, str) and info:
                explicit_map[eid] = info

    priv_key, pub_key = (load_or_create_ed25519(Path("actor_ed25519.pem")) if args.sign else (None, None))

    slots = data.get("integrity_and_chain_of_custody", {}).get("evidence_hash_slots", [])
    verified_total = 0
    pending_total = 0
    used_files = {}
    used_hashes = {}
    used_names = {}

    print("\n[*] Обработка 15 слотов доказательств (режим strict chain-of-custody):")
    for slot in slots:
        eid = slot["event_id"]
        target_file = None

        existing_hash = slot.get("sha256_raw_bytes")
        if existing_hash not in (None, "", "PENDING_RAW_BYTE_HASH"):
            raise ValueError(f"[!] ERROR: Slot {eid} already contains hash ({existing_hash}); overwrite forbidden.")

        if eid in explicit_map and explicit_map[eid]:
            candidate = Path(explicit_map[eid])
            try:
                resolved = candidate.resolve(strict=True)
            except FileNotFoundError:
                raise ValueError(f"[!] ERROR [{eid}]: File not found: {candidate}")

            if args.dir:
                root = args.dir.resolve()
                if root not in resolved.parents and resolved != root:
                    raise ValueError(f"[!] ERROR [{eid}]: File outside evidence tree: {resolved}")
            target_file = resolved
        elif args.dir:
            candidate = find_file_in_dir(args.dir, eid)
            if candidate:
                try:
                    resolved = candidate.resolve(strict=True)
                except FileNotFoundError:
                    raise ValueError(f"[!] ERROR [{eid}]: Auto-discovered file not found: {candidate}")

                root = args.dir.resolve()
                if root not in resolved.parents and resolved != root:
                    raise ValueError(f"[!] ERROR [{eid}]: Auto-discovered file outside evidence tree: {resolved}")
                target_file = resolved

        if target_file:
            resolved = target_file.resolve(strict=True)
            if resolved in used_files:
                raise ValueError(f"[!] ERROR: File reused in multiple slots: {used_files[resolved]} and {eid} ({resolved})")
            used_files[resolved] = eid

            if resolved.name in used_names:
                print(f"[!] WARNING: same filename used by {used_names[resolved.name]} and {eid}: {resolved.name}")
            used_names[resolved.name] = eid

            sha256_hex, size_bytes = compute_raw_sha256(resolved)
            if len(sha256_hex) != 64:
                raise ValueError(f"[!] ERROR: Invalid SHA-256 digest for {resolved}: {sha256_hex}")
            if size_bytes <= 0:
                raise ValueError(f"[!] ERROR: Evidence file is empty: {resolved}")

            if sha256_hex in used_hashes:
                raise ValueError(f"[!] ERROR: Duplicate evidence content detected: {used_hashes[sha256_hex]} and {eid} ({resolved.name})")
            used_hashes[sha256_hex] = eid

            detect_html_entities(resolved.name, f"{eid}.source_filename")

            slot["source_filename"] = resolved.name
            slot["sha256_raw_bytes"] = sha256_hex
            slot["byte_size"] = size_bytes
            slot["hashed_at_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            slot["verification_status"] = "VERIFIED_RAW_BYTE_HASH"

            if priv_key:
                payload = f"{eid}:{sha256_hex}:{size_bytes}".encode("utf-8")
                sig = priv_key.sign(payload)
                pub_key.verify(sig, payload)
                slot["ed25519_signature"] = sig.hex()

            verified_total += 1
            print(f"  [OK] {eid} -> {resolved.name} | {size_bytes} B | {sha256_hex}")
        else:
            pending_total += 1
            print(f"  [--] {eid} -> файл не задан (оставлен PENDING_RAW_BYTE_HASH)")

    meta = data["manifest_metadata"]
    meta["manifest_version"] = "2.0"
    meta["previous_manifest_sha256"] = V1_EXPECTED_SHA256
    meta["generated_at_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    meta["encoding"] = "UTF-8 (no BOM)"

    author_key_v2 = meta.get("author_identity", {}).get("author_key", "")
    if author_key_v2 != AUTHOR_DECLARATION["A©TOR_KEY"]:
        raise ValueError("[!] ERROR: A©TOR_KEY modified during processing.")

    serialized = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    v2_bytes = serialized.encode("utf-8")

    try:
        json.loads(v2_bytes.decode("utf-8"))
    except Exception as exc:
        raise ValueError(f"[!] ERROR: Generated v2 JSON invalid: {exc}")

    detect_html_entities(author_key_v2, "v2.author_key")
    for slot in slots:
        detect_html_entities(str(slot.get("event_id", "")), f"v2.{slot.get('event_id')}.event_id")
        detect_html_entities(str(slot.get("document_ref", "")), f"v2.{slot.get('event_id')}.document_ref")

    args.v2.write_bytes(v2_bytes)
    v2_sha256 = hashlib.sha256(v2_bytes).hexdigest()

    if priv_key:
        v2_sig = priv_key.sign(v2_bytes)
        sig_path = args.v2.with_suffix(".json.sig")
        sig_path.write_text(v2_sig.hex() + "\n", encoding="utf-8")

        written_sig = bytes.fromhex(sig_path.read_text(encoding="utf-8").strip())
        pub_key.verify(written_sig, v2_bytes)
        print(f"[+] Подпись Ed25519  : {sig_path.name} (перепроверена с диска)")

    print("\n" + "=" * 72)
    print(f"[+] Сформирован файл : {args.v2.name}")
    print(f"[+] Кодировка        : UTF-8 без BOM (проверено)")
    print(f"[+] Размер файла v2  : {len(v2_bytes)} байт")
    print(f"[+] Сырой SHA-256 v2 : {v2_sha256}")
    print(f"[+] Слоты v2         : {verified_total} верифицировано / {pending_total} ожидают")
    print("=" * 72)


if __name__ == "__main__":
    main()
