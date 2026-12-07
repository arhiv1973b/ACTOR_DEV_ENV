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


def has_utf8_bom(file_path: str) -> bool:
    """Проверяет наличие UTF-8 BOM (EF BB BF) в начале файла."""
    with open(file_path, "rb") as f:
        return f.read(3) == b"\xef\xbb\xbf"


def _extract_audit_type(entry: dict[str, Any]) -> str | None:
    if isinstance(entry.get("audit_type"), str):
        return entry["audit_type"]
    meta = entry.get("meta")
    if isinstance(meta, dict) and isinstance(meta.get("audit_type"), str):
        return meta["audit_type"]
    return None


def inspect_audits_jsonl(
    audit_log_path: str,
    max_bad_samples: int = 20,
) -> dict[str, Any]:
    """
    Потоково проверяет audits.jsonl на валидные JSON-объекты, собирает статистику
    по типам аудита и последним меткам времени.
    """
    if not os.path.isfile(audit_log_path):
        return {
            "audit_log_path": audit_log_path,
            "exists": False,
            "error": "file_not_found",
        }

    bom_present = has_utf8_bom(audit_log_path)
    total_lines = 0
    empty_lines = 0
    valid_objects = 0
    invalid_json_lines = 0
    non_dict_lines = 0
    missing_audit_type_lines = 0

    counts_by_type: dict[str, int] = {}
    last_timestamp_by_type: dict[str, str] = {}
    bad_samples: list[dict[str, Any]] = []

    with open(audit_log_path, "r", encoding="utf-8-sig", newline="") as f:
        for line_no, raw_line in enumerate(f, start=1):
            total_lines += 1
            stripped = raw_line.strip()
            if not stripped:
                empty_lines += 1
                continue

            try:
                parsed = json.loads(stripped)
            except json.JSONDecodeError as exc:
                invalid_json_lines += 1
                if len(bad_samples) < max_bad_samples:
                    bad_samples.append(
                        {
                            "line": line_no,
                            "reason": "json_decode_error",
                            "detail": str(exc),
                            "preview": stripped[:160],
                        }
                    )
                continue

            if not isinstance(parsed, dict):
                non_dict_lines += 1
                if len(bad_samples) < max_bad_samples:
                    bad_samples.append(
                        {
                            "line": line_no,
                            "reason": "not_a_json_object",
                            "type": type(parsed).__name__,
                            "preview": stripped[:160],
                        }
                    )
                continue

            valid_objects += 1
            a_type = _extract_audit_type(parsed)
            ts = parsed.get("timestamp_utc")

            if not a_type:
                missing_audit_type_lines += 1
                if len(bad_samples) < max_bad_samples:
                    bad_samples.append(
                        {
                            "line": line_no,
                            "reason": "missing_audit_type",
                            "preview": stripped[:160],
                        }
                    )
            else:
                counts_by_type[a_type] = counts_by_type.get(a_type, 0) + 1
                if isinstance(ts, str) and ts.strip():
                    last_timestamp_by_type[a_type] = ts.strip()

    return {
        "audit_log_path": audit_log_path,
        "exists": True,
        "size_bytes": os.path.getsize(audit_log_path),
        "utf8_bom_present": bom_present,
        "total_lines": total_lines,
        "empty_lines": empty_lines,
        "valid_objects": valid_objects,
        "invalid_json_lines": invalid_json_lines,
        "non_dict_lines": non_dict_lines,
        "missing_audit_type_lines": missing_audit_type_lines,
        "counts_by_audit_type": counts_by_type,
        "last_timestamp_utc_by_type": last_timestamp_by_type,
        "bad_samples": bad_samples,
    }


def append_audits_inspection_result(
    audit_log_path: str,
    inspection_report: dict[str, Any],
    chunk_size: int = 1_048_576,
    extra_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Вычисляет текущий размер и raw_sha256 файла audit_log_path по сырым байтам,
    формирует сводку по результату inspect_audits_jsonl и дописывает запись
    с меткой времени UTC в audit_log_path (UTF-8 без BOM, LF).
    """
    parent = os.path.dirname(audit_log_path)
    if parent:
        os.makedirs(parent, exist_ok=True)

    exists = os.path.isfile(audit_log_path)
    actual_size = os.path.getsize(audit_log_path) if exists else None
    actual_sha256 = (
        compute_raw_sha256(audit_log_path, chunk_size=chunk_size) if exists else None
    )

    bad_samples = inspection_report.get("bad_samples")
    bad_samples_count = len(bad_samples) if isinstance(bad_samples, list) else 0

    summary_block: dict[str, Any] = {
        "exists": inspection_report.get("exists"),
        "utf8_bom_present": inspection_report.get("utf8_bom_present"),
        "total_lines": inspection_report.get("total_lines"),
        "empty_lines": inspection_report.get("empty_lines"),
        "valid_objects": inspection_report.get("valid_objects"),
        "invalid_json_lines": inspection_report.get("invalid_json_lines"),
        "non_dict_lines": inspection_report.get("non_dict_lines"),
        "missing_audit_type_lines": inspection_report.get("missing_audit_type_lines"),
        "counts_by_audit_type": inspection_report.get("counts_by_audit_type", {}),
        "last_timestamp_utc_by_type": inspection_report.get(
            "last_timestamp_utc_by_type", {}
        ),
        "bad_samples_count": bad_samples_count,
    }

    record: dict[str, Any] = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "audit_type": "audits_journal_integrity_audit",
        "target_journal": {
            "path": audit_log_path,
            "exists": exists,
            "size_bytes_at_snapshot": actual_size,
            "raw_sha256_at_snapshot": actual_sha256,
        },
        "inspection_summary": summary_block,
    }

    if extra_meta:
        record["meta"] = extra_meta

    line = json.dumps(record, ensure_ascii=False, separators=(",", ":"))
    with open(audit_log_path, "a", encoding="utf-8", newline="\n") as f:
        f.write(line + "\n")
        f.flush()

    return record


if __name__ == "__main__":
    audits_journal = r"H:\ACTOR_STORAGE_QUARANTINE\apostille-mirror\audits.jsonl"
    report = inspect_audits_jsonl(audits_journal)
    written = append_audits_inspection_result(
        audit_log_path=audits_journal,
        inspection_report=report,
        extra_meta={"source": "run_audits_integrity"},
    )
    print(json.dumps(written, ensure_ascii=False, indent=2))
