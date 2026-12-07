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


def _extract_audit_type(entry: dict[str, Any]) -> str | None:
    if isinstance(entry.get("audit_type"), str) and entry["audit_type"].strip():
        return entry["audit_type"].strip()
    meta = entry.get("meta")
    if (
        isinstance(meta, dict)
        and isinstance(meta.get("audit_type"), str)
        and meta["audit_type"].strip()
    ):
        return meta["audit_type"].strip()
    return None


def find_last_integrity_audit(
    audit_log_path: str,
    target_audit_type: str = "audits_journal_integrity_audit",
    skip_invalid_json: bool = True,
) -> tuple[int, dict[str, Any]] | None:
    """
    Потоково читает audit_log_path и возвращает (line_no, entry) для последней
    записи с target_audit_type без загрузки всех строк в список.
    """
    if not os.path.isfile(audit_log_path):
        return None

    latest_match: tuple[int, dict[str, Any]] | None = None

    with open(audit_log_path, "r", encoding="utf-8-sig", newline="") as f:
        for line_no, raw_line in enumerate(f, start=1):
            stripped = raw_line.strip()
            if not stripped:
                continue

            try:
                parsed = json.loads(stripped)
            except json.JSONDecodeError:
                if skip_invalid_json:
                    continue
                raise

            if not isinstance(parsed, dict):
                continue

            if _extract_audit_type(parsed) == target_audit_type:
                latest_match = (line_no, parsed)

    return latest_match


def compare_current_audits_to_snapshot(
    audit_log_path: str,
    target_audit_type: str = "audits_journal_integrity_audit",
    chunk_size: int = 1_048_576,
) -> dict[str, Any]:
    """
    Находит последнюю запись target_audit_type в audit_log_path и сопоставляет
    сохранённый raw_sha256_at_snapshot с текущим raw_sha256 файла на диске.
    """
    if not os.path.isfile(audit_log_path):
        return {
            "audit_log_path": audit_log_path,
            "target_audit_type": target_audit_type,
            "status": "audit_log_not_found",
        }

    found = find_last_integrity_audit(
        audit_log_path=audit_log_path,
        target_audit_type=target_audit_type,
    )
    if found is None:
        return {
            "audit_log_path": audit_log_path,
            "target_audit_type": target_audit_type,
            "status": "integrity_audit_entry_not_found",
        }

    source_line_no, entry = found
    target_info_raw = entry.get("target_journal")
    target_info: dict[str, Any] = (
        target_info_raw if isinstance(target_info_raw, dict) else {}
    )
    path_val = target_info.get("path")
    logged_path: str = (
        path_val.strip()
        if isinstance(path_val, str) and path_val.strip()
        else audit_log_path
    )
    logged_size = target_info.get("size_bytes_at_snapshot")
    logged_sha_raw = target_info.get("raw_sha256_at_snapshot")
    logged_sha256 = (
        logged_sha_raw.strip().lower()
        if isinstance(logged_sha_raw, str) and logged_sha_raw.strip()
        else None
    )

    if not os.path.isfile(logged_path):
        return {
            "audit_log_path": audit_log_path,
            "target_audit_type": target_audit_type,
            "source_audit_line": source_line_no,
            "source_audit_timestamp_utc": entry.get("timestamp_utc"),
            "target_path": logged_path,
            "status": "target_file_not_found",
            "snapshot_size_bytes": logged_size,
            "current_size_bytes": None,
            "size_delta_bytes": None,
            "snapshot_raw_sha256": logged_sha256,
            "current_raw_sha256": None,
        }

    current_size = os.path.getsize(logged_path)
    current_sha256 = compute_raw_sha256(logged_path, chunk_size=chunk_size)

    size_matches = (logged_size is None) or (current_size == logged_size)
    hash_matches = (logged_sha256 is not None) and (current_sha256 == logged_sha256)

    if not logged_sha256:
        status = "missing_snapshot_sha256"
    elif hash_matches and size_matches:
        status = "matches_snapshot"
    elif not hash_matches and not size_matches:
        status = "changed_since_snapshot_size_and_sha256"
    elif not hash_matches:
        status = "changed_since_snapshot_sha256_only"
    else:
        status = "changed_since_snapshot_size_only"

    return {
        "audit_log_path": audit_log_path,
        "target_audit_type": target_audit_type,
        "source_audit_line": source_line_no,
        "source_audit_timestamp_utc": entry.get("timestamp_utc"),
        "target_path": logged_path,
        "status": status,
        "snapshot_size_bytes": logged_size,
        "current_size_bytes": current_size,
        "size_delta_bytes": (
            current_size - logged_size
            if isinstance(logged_size, int) and not isinstance(logged_size, bool)
            else None
        ),
        "snapshot_raw_sha256": logged_sha256,
        "current_raw_sha256": current_sha256,
    }


def append_snapshot_comparison_to_audits(
    audit_log_path: str,
    comparison_result: dict[str, Any],
    extra_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Дописывает результат сопоставления со снимком в audit_log_path
    одной компактной JSON-строкой с меткой времени UTC (UTF-8 без BOM, LF).
    """
    parent = os.path.dirname(audit_log_path)
    if parent:
        os.makedirs(parent, exist_ok=True)

    record: dict[str, Any] = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "audit_type": "audits_journal_snapshot_comparison",
        "comparison": comparison_result,
    }
    if extra_meta:
        record["meta"] = extra_meta

    line = json.dumps(record, ensure_ascii=False, separators=(",", ":"))
    with open(audit_log_path, "a", encoding="utf-8", newline="\n") as f:
        f.write(line + "\n")
        f.flush()

    return record


def verify_and_record_audits_snapshot(
    audit_log_path: str,
    target_audit_type: str = "audits_journal_integrity_audit",
    chunk_size: int = 1_048_576,
    extra_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Потоково находит последнюю запись target_audit_type в audit_log_path,
    сопоставляет raw_sha256_at_snapshot с текущим raw_sha256 файла
    и дописывает итог с меткой времени UTC в audit_log_path.
    """
    comparison = compare_current_audits_to_snapshot(
        audit_log_path=audit_log_path,
        target_audit_type=target_audit_type,
        chunk_size=chunk_size,
    )
    appended_record = append_snapshot_comparison_to_audits(
        audit_log_path=audit_log_path,
        comparison_result=comparison,
        extra_meta=extra_meta or {"source": "verify_and_record_audits_snapshot"},
    )
    return {
        "comparison": comparison,
        "appended_record": appended_record,
    }


if __name__ == "__main__":
    audits_journal = r"H:\ACTOR_STORAGE_QUARANTINE\apostille-mirror\audits.jsonl"
    outcome = verify_and_record_audits_snapshot(
        audit_log_path=audits_journal,
        target_audit_type="audits_journal_integrity_audit",
        chunk_size=1_048_576,
    )
    print(json.dumps(outcome, ensure_ascii=False, indent=2))
