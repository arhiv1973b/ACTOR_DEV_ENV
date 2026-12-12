#!/usr/bin/env python3
"""
CASE-MACHERET-1997-2026 Manifest v3.0 Builder (25,210,256.15 MDL Financial Evidence Expansion)
Author: Мачерет Алексей Артурович (Alexei Macheret / Alexei Maceret)
IDNP: 2000001159655
Contextual Identifier: A©TOR_KEY="# [⚖ A©tor Declaration]"
"""

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import (
        Ed25519PrivateKey,
        Ed25519PublicKey,
    )

    HAS_CRYPTO = True
except ImportError:
    HAS_CRYPTO = False

V2_MANIFEST = "CASE-MACHERET-1997-2026_chronology_manifest_v2.json"
V2_EXPECTED_SHA256 = "dddd9a64e26a4466fe5632f2c3839a4db400da6379c1cc950f145c5df6c5b7b5"
V2_EXPECTED_SIZE = 33504
V3_MANIFEST = "CASE-MACHERET-1997-2026_chronology_manifest_v3.json"
DEFAULT_MAP_FILE = "slot_mapping_v3.json"

AUTHOR_DECLARATION = {
    "A©TOR_KEY": "# [⚖ A©tor Declaration]",
    "signature_mark": "Ⓐ Алексей Мачерет",
    "author": "Мачерет Алексей Артурович",
}

# Новые финансовые слоты доказательств по сумме 25 210 256,15 MDL (Слой 1 и Слой 2)
FINANCIAL_25M_SLOTS: list[dict] = [
    {
        "event_id": "FIN-2026-04-03-01",
        "document_ref": "25 млн лей.jpg (Скриншот интерфейса FinComBank: баланс 25 210 256,15 MDL, EC 00415 от 03.04.2026, MACERET ALEXEI)",
        "category": "primary_financial_evidence",
        "disputed_amount_mdl": "25210256.15",
        "source_filename": None,
        "sha256_raw_bytes": None,
        "byte_size": None,
        "hashed_at_utc": None,
        "verification_status": "PENDING_RAW_BYTE_HASH",
    },
    {
        "event_id": "FIN-2026-08-17-02",
        "document_ref": "Ответ на досудебном предложение .pdf (B.C. FinComBank S.A. № 6641/Out и № 6387/Out от 17.08.2026 по сумме 25 210 256,15 MDL)",
        "category": "official_bank_response",
        "disputed_amount_mdl": "25210256.15",
        "source_filename": None,
        "sha256_raw_bytes": None,
        "byte_size": None,
        "hashed_at_utc": None,
        "verification_status": "PENDING_RAW_BYTE_HASH",
    },
    {
        "event_id": "FIN-2026-09-01-03",
        "document_ref": "evidence_9f050edd_чеканы дело о 25 милионаз.pdf (Материалы судебного производства сектора Чокана о 25 млн MDL)",
        "category": "court_proceeding_record",
        "disputed_amount_mdl": "25210256.15",
        "source_filename": None,
        "sha256_raw_bytes": None,
        "byte_size": None,
        "hashed_at_utc": None,
        "verification_status": "PENDING_RAW_BYTE_HASH",
    },
    {
        "event_id": "FIN-2026-09-15-04",
        "document_ref": "police_response_k577_26_fincombank_balance.json (Ответ полиции k577_26 о состоянии баланса и счетов в FinComBank)",
        "category": "law_enforcement_record",
        "disputed_amount_mdl": "25210256.15",
        "source_filename": None,
        "sha256_raw_bytes": None,
        "byte_size": None,
        "hashed_at_utc": None,
        "verification_status": "PENDING_RAW_BYTE_HASH",
    },
    {
        "event_id": "FIN-2026-10-10-05",
        "document_ref": "fincombank_25m_trace.json (Цифровой манифест финансовых следов и движения активов 25 210 256,15 MDL)",
        "category": "structured_trace_artifact",
        "disputed_amount_mdl": "25210256.15",
        "source_filename": None,
        "sha256_raw_bytes": None,
        "byte_size": None,
        "hashed_at_utc": None,
        "verification_status": "PENDING_RAW_BYTE_HASH",
    },
    {
        "event_id": "FIN-2026-10-15-06",
        "document_ref": "EVIDENCE_25_ML_2_3_IDENTITY_AND_FINANCIAL_BALANCE.yaml (Реестр сопряжения идентичности IDNP 2000001159655 и баланса 25 210 256,15 MDL)",
        "category": "identity_balance_registry",
        "disputed_amount_mdl": "25210256.15",
        "source_filename": None,
        "sha256_raw_bytes": None,
        "byte_size": None,
        "hashed_at_utc": None,
        "verification_status": "PENDING_RAW_BYTE_HASH",
    },
]

# Токены автопоиска для всех 21 слота (15 базовых + 6 финансовых)
SLOT_SEARCH_TOKENS: dict[str, list[str]] = {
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
    # Финансовые слоты (25 210 256,15 MDL)
    "FIN-2026-04-03-01": ["25 млн лей.jpg", "25 млн лей.jpg", "25_mln", "EC 00415"],
    "FIN-2026-08-17-02": ["Ответ на досудебном предложение", "6641", "6387"],
    "FIN-2026-09-01-03": ["evidence_9f050edd", "чеканы дело о 25"],
    "FIN-2026-09-15-04": ["police_response_k577_26", "k577_26"],
    "FIN-2026-10-10-05": ["fincombank_25m_trace.json"],
    "FIN-2026-10-15-06": ["EVIDENCE_25_ML_2_3_IDENTITY_AND_FINANCIAL_BALANCE.yaml"],
}


def compute_raw_sha256(file_path: Path) -> tuple[str, int]:
    """Потоковый расчет SHA-256 и размера в байтах по сырому содержимому файла."""
    hasher = hashlib.sha256()
    byte_size = 0
    with open(file_path, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
            byte_size += len(chunk)
    return hasher.hexdigest(), byte_size


def load_or_create_ed25519(key_path: Path):
    if not HAS_CRYPTO:
        raise RuntimeError(
            "Пакет 'cryptography' не установлен. Установите: pip install cryptography"
        )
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
    pub = priv.public_key()
    key_path.with_suffix(".pub").write_bytes(
        pub.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )
    return priv, pub


def verify_v2_manifest(v2_path: Path, strict_hash: bool) -> dict:
    if not v2_path.exists():
        sys.exit(f"[!] ERROR: Манифест v2 не найден: {v2_path}")

    raw_bytes = v2_path.read_bytes()
    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        sys.exit("[!] ERROR: Обнаружен UTF-8 BOM в манифесте v2.")

    actual_hash = hashlib.sha256(raw_bytes).hexdigest()
    print(f"[+] V2 Manifest : {v2_path.name} ({len(raw_bytes)} bytes)")
    print(f"[+] V2 SHA-256  : {actual_hash}")

    if strict_hash:
        if len(raw_bytes) != V2_EXPECTED_SIZE:
            sys.exit(
                f"[!] ERROR: Размер V2 ({len(raw_bytes)}) != эталону ({V2_EXPECTED_SIZE})"
            )
        if actual_hash != V2_EXPECTED_SHA256:
            sys.exit(
                f"[!] ERROR: Несовпадение SHA-256 V2 (ожидалось {V2_EXPECTED_SHA256})"
            )

    # Перекрестная проверка подписи v2.0 при наличии .sig и .pub
    sig_path = v2_path.with_suffix(".json.sig")
    pub_path = Path("actor_ed25519.pub")
    if HAS_CRYPTO and sig_path.exists() and pub_path.exists():
        pub = serialization.load_pem_public_key(pub_path.read_bytes())
        if isinstance(pub, Ed25519PublicKey):
            sig_bytes = bytes.fromhex(sig_path.read_text(encoding="utf-8").strip())
            pub.verify(sig_bytes, raw_bytes)
            print(f"[+] V2 Ed25519  : Подпись {sig_path.name} верифицирована.")

    data = json.loads(raw_bytes.decode("utf-8"))
    author_id = data.get("manifest_metadata", {}).get("author_identity", {})
    if author_id.get("author_key") != AUTHOR_DECLARATION["A©TOR_KEY"]:
        sys.exit("[!] ERROR: Нарушение целостности A©TOR_KEY в манифесте v2!")

    print(f'[+] Author Key  : A©TOR_KEY="{AUTHOR_DECLARATION["A©TOR_KEY"]}"')
    return data


def merge_financial_slots(data: dict) -> list[dict]:
    """Идемпотентное добавление 6 финансовых слотов (25 210 256,15 MDL) в Слой 2."""
    custody = data.setdefault("integrity_and_chain_of_custody", {})
    slots: list[dict] = custody.setdefault("evidence_hash_slots", [])
    existing_ids = {s.get("event_id") for s in slots}

    added = 0
    for fin_slot in FINANCIAL_25M_SLOTS:
        if fin_slot["event_id"] not in existing_ids:
            slots.append(dict(fin_slot))
            added += 1

    print(
        f"[+] Слоты доказательств: {len(slots)} всего (добавлено новых финансовых слотов: {added})"
    )
    return slots


def attach_financial_hypothesis_layer(data: dict, search_roots: list[Path]) -> None:
    """Фиксация аналитического отчета financial_anomaly_analysis_25m_mdl.md строго в Слое 4 (working_hypotheses)."""
    hyp_section = data.setdefault("working_hypotheses", {})
    hyp_list = (
        hyp_section
        if isinstance(hyp_section, list)
        else hyp_section.setdefault("hypotheses", [])
    )

    report_path: Path | None = None
    for root in search_roots:
        if root.exists():
            for p in root.rglob("financial_anomaly_analysis_25m_mdl.md"):
                if p.is_file():
                    report_path = p
                    break
        if report_path:
            break

    report_hash = None
    report_size = None
    if report_path:
        report_hash, report_size = compute_raw_sha256(report_path)
        print(
            f"[+] Аналитический отчет (Слой 4): {report_path} | {report_size} B | {report_hash}"
        )

    hyp_entry = {
        "hypothesis_id": "HYP-FIN-25M-01",
        "epistemic_status": "WORKING_HYPOTHESIS_SEPARATED_FROM_PRIMARY_FACTS",
        "disputed_sum_mdl": "25210256.15",
        "statement": (
            "Проверка происхождения целевых средств (эквивалент ~1 100 000 USD / донорские программы INL/UNDP) "
            "и установление причинно-следственной связи между запросами к реестрам СТИ МВД (CJMD-23-090634) "
            "и блокировкой/списанием 25 210 256,15 MDL в B.C. FinComBank S.A. 03.04.2026."
        ),
        "analytical_artifact": {
            "filename": "financial_anomaly_analysis_25m_mdl.md",
            "sha256_raw_bytes": report_hash,
            "byte_size": report_size,
        },
    }

    if isinstance(hyp_list, list):
        if not any(
            isinstance(h, dict) and h.get("hypothesis_id") == "HYP-FIN-25M-01"
            for h in hyp_list
        ):
            hyp_list.append(hyp_entry)


def init_mapping_template(slots: list[dict], map_path: Path) -> None:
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
    map_path.write_text(
        json.dumps(template, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"[+] Шаблон привязки файлов v3 создан (UTF-8 без BOM): {map_path}")


def find_file_in_roots(roots: list[Path], event_id: str) -> Path | None:
    tokens = SLOT_SEARCH_TOKENS.get(event_id, [])
    if not tokens:
        return None
    matches: list[Path] = []
    seen_resolved: set[Path] = set()
    for root in roots:
        if not root.exists():
            continue
        for path in root.rglob("*"):
            if path.is_file():
                resolved = path.resolve()
                if resolved in seen_resolved:
                    continue
                name_lower = path.name.lower()
                if any(tok.lower() in name_lower for tok in tokens):
                    seen_resolved.add(resolved)
                    matches.append(path)
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        print(
            f"[!] WARNING [{event_id}]: найдено несколько кандидатов ({len(matches)}): "
            f"{[m.name for m in matches]}. Уточните путь в slot_mapping_v3.json."
        )
    return None


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Расширение манифеста CASE-MACHERET-1997-2026 до версии v3.0 (финансовые слоты 25 210 256,15 MDL)."
    )
    parser.add_argument(
        "--v2", type=Path, default=Path(V2_MANIFEST), help="Путь к манифесту v2.0"
    )
    parser.add_argument(
        "--v3",
        type=Path,
        default=Path(V3_MANIFEST),
        help="Путь сохранения манифеста v3.0",
    )
    parser.add_argument(
        "--dir",
        type=Path,
        action="append",
        default=[],
        help="Каталог с документами/артефактами (можно указать несколько раз, например --dir . --dir ./evidence_vault)",
    )
    parser.add_argument(
        "--map",
        type=Path,
        default=Path(DEFAULT_MAP_FILE),
        help="JSON-файл явного сопоставления путей",
    )
    parser.add_argument(
        "--init-map",
        action="store_true",
        help="Создать шаблон slot_mapping_v3.json и выйти",
    )
    parser.add_argument(
        "--sign",
        action="store_true",
        help="Подписать слоты и итоговый файл v3 ключом Ed25519",
    )
    parser.add_argument(
        "--skip-v2-check",
        action="store_true",
        help="Пропустить сверку эталонного хэша/размера V2",
    )
    args = parser.parse_args()

    data = verify_v2_manifest(args.v2, strict_hash=not args.skip_v2_check)
    slots = merge_financial_slots(data)

    if args.init_map:
        init_mapping_template(slots, args.map)
        return

    search_roots = args.dir if args.dir else [Path(".")]
    attach_financial_hypothesis_layer(data, search_roots)

    explicit_map: dict[str, str] = {}
    if args.map.exists():
        map_data = json.loads(args.map.read_text(encoding="utf-8"))
        for eid, info in map_data.get("slots", {}).items():
            if isinstance(info, dict) and info.get("file_path"):
                explicit_map[eid] = info["file_path"]
            elif isinstance(info, str) and info:
                explicit_map[eid] = info

    priv_key, pub_key = (
        load_or_create_ed25519(Path("actor_ed25519.pem")) if args.sign else (None, None)
    )

    verified_total = 0
    pending_total = 0

    print(
        "\n[*] Обработка слотов доказательств v3.0 (15 базовых + 6 финансовых по 25 210 256,15 MDL):"
    )
    for slot in slots:
        eid = slot["event_id"]
        target_file: Path | None = None

        if eid in explicit_map:
            candidate = Path(explicit_map[eid])
            if candidate.exists() and candidate.is_file():
                target_file = candidate
            else:
                print(
                    f"[!] ERROR [{eid}]: указанный в {args.map.name} файл не найден: {candidate}"
                )
        else:
            target_file = find_file_in_roots(search_roots, eid)

        if target_file:
            sha256_hex, size_bytes = compute_raw_sha256(target_file)
            slot["source_filename"] = target_file.name
            slot["sha256_raw_bytes"] = sha256_hex
            slot["byte_size"] = size_bytes
            slot["hashed_at_utc"] = datetime.now(timezone.utc).strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            )
            slot["verification_status"] = "VERIFIED_RAW_BYTE_HASH"

            if priv_key:
                payload = f"{eid}:{sha256_hex}:{size_bytes}".encode("utf-8")
                sig = priv_key.sign(payload)
                pub_key.verify(sig, payload)
                slot["ed25519_signature"] = sig.hex()

            verified_total += 1
            print(f"  [OK] {eid} -> {target_file.name} | {size_bytes} B | {sha256_hex}")
        else:
            if slot.get("sha256_raw_bytes"):
                verified_total += 1
                print(
                    f"  [OK] {eid} -> сохранен ранее верифицированный хэш ({slot['sha256_raw_bytes'][:16]}...)"
                )
            else:
                pending_total += 1
                print(f"  [--] {eid} -> файл не задан (оставлен PENDING_RAW_BYTE_HASH)")

    # Обновление метаданных манифеста до версии v3.0
    meta = data["manifest_metadata"]
    meta["manifest_version"] = "3.0"
    meta["previous_manifest_sha256"] = V2_EXPECTED_SHA256
    meta["generated_at_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    meta["encoding"] = "UTF-8 (no BOM)"
    meta["financial_claim_scope_mdl"] = "25210256.15"

    # Жесткий контроль целостности эталонного идентификатора автора
    assert meta["author_identity"]["author_key"] == AUTHOR_DECLARATION["A©TOR_KEY"]

    # Запись строго в UTF-8 без BOM с переводом строки LF
    serialized = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    v3_bytes = serialized.encode("utf-8")
    args.v3.write_bytes(v3_bytes)

    v3_sha256 = hashlib.sha256(v3_bytes).hexdigest()
    print("\n" + "=" * 76)
    print(f"[+] Сформирован файл : {args.v3.name}")
    print(f"[+] Кодировка        : UTF-8 без BOM (строго проверено)")
    print(f"[+] Размер файла v3  : {len(v3_bytes)} байт")
    print(f"[+] Сырой SHA-256 v3 : {v3_sha256}")
    print(
        f"[+] Слоты v3         : {verified_total} верифицировано / {pending_total} ожидают (из {len(slots)})"
    )

    if priv_key:
        v3_sig = priv_key.sign(v3_bytes)
        pub_key.verify(v3_sig, v3_bytes)
        sig_path = args.v3.with_suffix(".json.sig")
        sig_path.write_text(v3_sig.hex() + "\n", encoding="utf-8")
        print(f"[+] Подпись Ed25519  : {sig_path.name} (верифицирована)")
    print("=" * 76)


if __name__ == "__main__":
    main()
