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


def _extract_detail_report_meta(entry: dict[str, Any]) -> dict[str, Any]:
    """
    Извлекает путь к detail_report_ndjson и возможные сохранённые
    значение размера и raw_sha256 из записи benchmarks_log_disk_audit.
    """
    candidate_containers: list[dict[str, Any]] = [entry]
    for key in (
        "detail_report",
        "detail_report_ndjson_info",
        "report",
        "target",
        "result",
        "meta",
    ):
        sub = entry.get(key)
        if isinstance(sub, dict):
            candidate_containers.append(sub)

    report_path: str | None = None
    for container in candidate_containers:
        for field in (
            "detail_report_ndjson",
            "detail_report_path",
            "detail_report",
            "ndjson_path",
            "report_path",
            "path",
        ):
            val = container.get(field)
            if isinstance(val, str) and val.strip():
                report_path = val.strip()
                break
        if report_path:
            break

    expected_size: int | None = None
    for container in candidate_containers:
        for size_field in (
            "detail_report_size_bytes",
            "detail_report_ndjson_size_bytes",
            "size_bytes",
            "size_bytes_at_snapshot",
        ):
            val = container.get(size_field)
            if isinstance(val, int) and not isinstance(val, bool):
                expected_size = val
                break
        if expected_size is not None:
            break

    expected_sha256: str | None = None
    for container in candidate_containers:
        for sha_field in (
            "detail_report_raw_sha256",
            "detail_report_ndjson_raw_sha256",
            "raw_sha256",
            "raw_sha256_at_snapshot",
            "sha256",
        ):
            val = container.get(sha_field)
            if isinstance(val, str) and val.strip():
                expected_sha256 = val.strip().lower()
                break
        if expected_sha256:
            break

    return {
        "detail_report_ndjson": report_path,
        "expected_size_bytes": expected_size,
        "expected_raw_sha256": expected_sha256,
    }


def find_last_audit_entry(
    audit_log_path: str,
    target_audit_type: str = "benchmarks_log_disk_audit",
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


def verify_latest_benchmarks_detail_report(
    audit_log_path: str,
    target_audit_type: str = "benchmarks_log_disk_audit",
    chunk_size: int = 1_048_576,
) -> dict[str, Any]:
    """
    Потоково находит последнюю запись benchmarks_log_disk_audit в audits.jsonl
    и сверяет её detail_report_ndjson на диске (существование, размер, raw_sha256).
    """
    if not os.path.isfile(audit_log_path):
        return {
            "audit_log_path": audit_log_path,
            "target_audit_type": target_audit_type,
            "status": "audit_log_not_found",
        }

    found = find_last_audit_entry(
        audit_log_path=audit_log_path,
        target_audit_type=target_audit_type,
    )
    if found is None:
        return {
            "audit_log_path": audit_log_path,
            "target_audit_type": target_audit_type,
            "status": "audit_entry_not_found",
        }

    line_no, entry = found
    meta = _extract_detail_report_meta(entry)
    report_path = meta["detail_report_ndjson"]
    expected_size = meta["expected_size_bytes"]
    expected_sha256 = meta["expected_raw_sha256"]

    if not report_path:
        return {
            "audit_log_path": audit_log_path,
            "source_audit_line": line_no,
            "source_audit_timestamp_utc": entry.get("timestamp_utc"),
            "detail_report_ndjson": None,
            "status": "detail_report_path_missing_in_entry",
            "expected_size_bytes": expected_size,
            "current_size_bytes": None,
            "expected_raw_sha256": expected_sha256,
            "current_raw_sha256": None,
        }

    if not os.path.isfile(report_path):
        return {
            "audit_log_path": audit_log_path,
            "source_audit_line": line_no,
            "source_audit_timestamp_utc": entry.get("timestamp_utc"),
            "detail_report_ndjson": report_path,
            "status": "detail_report_file_not_found",
            "expected_size_bytes": expected_size,
            "current_size_bytes": None,
            "expected_raw_sha256": expected_sha256,
            "current_raw_sha256": None,
        }

    current_size = os.path.getsize(report_path)
    current_sha256 = compute_raw_sha256(report_path, chunk_size=chunk_size)

    size_matches = (expected_size is None) or (current_size == expected_size)
    sha_matches = (expected_sha256 is None) or (current_sha256 == expected_sha256)

    if expected_size is None and expected_sha256 is None:
        status = "computed_current_disk_facts_no_baseline_in_entry"
    elif size_matches and sha_matches:
        status = "matches_recorded_baseline"
    elif not sha_matches and not size_matches:
        status = "mismatch_size_and_raw_sha256"
    elif not sha_matches:
        status = "mismatch_raw_sha256_only"
    else:
        status = "mismatch_size_only"

    return {
        "audit_log_path": audit_log_path,
        "source_audit_line": line_no,
        "source_audit_timestamp_utc": entry.get("timestamp_utc"),
        "detail_report_ndjson": report_path,
        "status": status,
        "expected_size_bytes": expected_size,
        "current_size_bytes": current_size,
        "size_delta_bytes": (
            current_size - expected_size if expected_size is not None else None
        ),
        "expected_raw_sha256": expected_sha256,
        "current_raw_sha256": current_sha256,
    }


def append_detail_report_verification_to_audits(
    audit_log_path: str,
    verification_result: dict[str, Any],
    extra_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Дописывает результат сверки detail_report_ndjson с меткой времени UTC
    в audit_log_path одной компактной JSON-строкой (UTF-8 без BOM, LF).
    """
    parent = os.path.dirname(audit_log_path)
    if parent:
        os.makedirs(parent, exist_ok=True)

    record: dict[str, Any] = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "audit_type": "benchmarks_detail_report_disk_verification",
        "verification": verification_result,
    }
    if extra_meta:
        record["meta"] = extra_meta

    line = json.dumps(record, ensure_ascii=False, separators=(",", ":"))
    with open(audit_log_path, "a", encoding="utf-8", newline="\n") as f:
        f.write(line + "\n")
        f.flush()

    return record


def verify_and_record_latest_detail_report(
    audit_log_path: str,
    target_audit_type: str = "benchmarks_log_disk_audit",
    chunk_size: int = 1_048_576,
    extra_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Выполняет потоковый поиск последней записи target_audit_type, сверяет её
    detail_report_ndjson на диске и дописывает итог с меткой UTC в audit_log_path.
    """
    verification = verify_latest_benchmarks_detail_report(
        audit_log_path=audit_log_path,
        target_audit_type=target_audit_type,
        chunk_size=chunk_size,
    )
    appended_record = append_detail_report_verification_to_audits(
        audit_log_path=audit_log_path,
        verification_result=verification,
        extra_meta=extra_meta or {"source": "verify_and_record_latest_detail_report"},
    )
    return {
        "verification": verification,
        "appended_record": appended_record,
    }


if __name__ == "__main__":
    audits_journal = r"H:\ACTOR_STORAGE_QUARANTINE\apostille-mirror\audits.jsonl"
    outcome = verify_and_record_latest_detail_report(
        audit_log_path=audits_journal,
        target_audit_type="benchmarks_log_disk_audit",
        chunk_size=1_048_576,
    )
    print(json.dumps(outcome, ensure_ascii=False, indent=2))
