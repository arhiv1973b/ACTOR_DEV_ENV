from datetime import datetime, timezone
import hashlib
import json
import os
from typing import Any


def compute_raw_sha256(file_path: str, chunk_size: int = 1_048_576) -> str:
    """Вычисляет SHA-256 строго по сырым байтам файла."""
    digest = hashlib.sha256()
    with open(file_path, "rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def verify_detail_report(
    source_audit_entry: dict[str, Any],
    chunk_size: int = 1_048_576,
) -> dict[str, Any]:
    """
    Проверяет существование, размер и сырой SHA-256 детального отчёта (detail_report_ndjson),
    указанного в записи аудита.
    """
    raw_detail = source_audit_entry.get("detail_report_ndjson")
    detail_info: dict[str, Any] = raw_detail if isinstance(raw_detail, dict) else {}

    report_path = (
        detail_info.get("path") if isinstance(detail_info.get("path"), str) else None
    )
    logged_size = detail_info.get("size_bytes")
    logged_sha256_raw = detail_info.get("raw_sha256")
    logged_sha256 = (
        logged_sha256_raw.strip().lower()
        if isinstance(logged_sha256_raw, str) and logged_sha256_raw.strip()
        else None
    )

    verification_result: dict[str, Any] = {
        "source_audit_line": source_audit_entry.get("_source_line"),
        "source_audit_timestamp": source_audit_entry.get("timestamp_utc"),
        "report_path": report_path,
        "logged_size_bytes": logged_size,
        "actual_size_bytes": None,
        "logged_raw_sha256": logged_sha256,
        "actual_raw_sha256": None,
        "status": "unchecked",
    }

    if not report_path:
        verification_result["status"] = "missing_report_path"
        return verification_result

    if not os.path.isfile(report_path):
        verification_result["status"] = "report_not_found"
        return verification_result

    actual_size = os.path.getsize(report_path)
    actual_sha256 = compute_raw_sha256(report_path, chunk_size=chunk_size)

    verification_result["actual_size_bytes"] = actual_size
    verification_result["actual_raw_sha256"] = actual_sha256

    size_matches = (logged_size is None) or (actual_size == logged_size)
    hash_matches = (logged_sha256 is not None) and (actual_sha256 == logged_sha256)

    if not logged_sha256:
        verification_result["status"] = "missing_logged_sha256"
    elif hash_matches and size_matches:
        verification_result["status"] = "ok"
    elif hash_matches and not size_matches:
        verification_result["status"] = "ok_hash_but_size_differs"
    else:
        verification_result["status"] = (
            "sha256_mismatch" if not hash_matches else "size_mismatch"
        )

    return verification_result


def append_detail_report_verification(
    audit_log_path: str,
    source_audit_entry: dict[str, Any],
    extra_meta: dict[str, Any] | None = None,
    chunk_size: int = 1_048_576,
) -> dict[str, Any]:
    """
    Выполняет верификацию детального отчёта из записи аудита и дописывает результат
    в audit_log_path одной компактной JSON-строкой (UTF-8 без BOM).
    """
    parent = os.path.dirname(audit_log_path)
    if parent:
        os.makedirs(parent, exist_ok=True)

    verification = verify_detail_report(source_audit_entry, chunk_size=chunk_size)

    record: dict[str, Any] = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "audit_type": "detail_report_verification",
        "verification": verification,
    }

    if extra_meta:
        record["meta"] = extra_meta

    line = json.dumps(record, ensure_ascii=False, separators=(",", ":"))
    with open(audit_log_path, "a", encoding="utf-8", newline="\n") as f:
        f.write(line + "\n")
        f.flush()

    return record


if __name__ == "__main__":
    base_dir = r"H:\ACTOR_STORAGE_QUARANTINE\apostille-mirror"
    audits_journal = os.path.join(base_dir, "audits.jsonl")

    sample_last_audit = {
        "_source_line": 1,
        "timestamp_utc": "2026-12-07T18:00:00+00:00",
        "audit_type": "benchmarks_log_disk_audit",
        "detail_report_ndjson": {
            "path": os.path.join(base_dir, "benchmarks_disk_audit.ndjson"),
            "exists": True,
            "size_bytes": 1024,
            "raw_sha256": "0" * 64,
        },
    }

    written = append_detail_report_verification(
        audit_log_path=audits_journal,
        source_audit_entry=sample_last_audit,
        extra_meta={"check_mode": "raw_bytes_sha256"},
    )
    print(json.dumps(written, ensure_ascii=False, indent=2))
