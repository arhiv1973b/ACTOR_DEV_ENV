import json
import os
from typing import Any


def has_utf8_bom(file_path: str) -> bool:
    """Проверяет наличие UTF-8 BOM (EF BB BF) в начале файла."""
    with open(file_path, "rb") as f:
        return f.read(3) == b"\xef\xbb\xbf"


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


def inspect_audits_jsonl(
    audit_log_path: str,
    max_bad_samples: int = 20,
) -> dict[str, Any]:
    """
    Потоково проверяет строки audits.jsonl на валидный JSON-объект
    и подсчитывает записи по audit_type без загрузки всего файла в память.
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

    audit_type_counts: dict[str, int] = {}
    last_timestamp_by_type: dict[str, str | None] = {}
    bad_samples: list[dict[str, Any]] = []

    with open(audit_log_path, "r", encoding="utf-8", newline="") as f:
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
            audit_type = _extract_audit_type(parsed)
            if audit_type is None:
                missing_audit_type_lines += 1
                continue

            audit_type_counts[audit_type] = audit_type_counts.get(audit_type, 0) + 1
            ts = parsed.get("timestamp_utc")
            last_timestamp_by_type[audit_type] = ts if isinstance(ts, str) else None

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
        "counts_by_audit_type": audit_type_counts,
        "last_timestamp_utc_by_type": last_timestamp_by_type,
        "bad_samples": bad_samples,
    }


if __name__ == "__main__":
    audits_journal = r"H:\ACTOR_STORAGE_QUARANTINE\apostille-mirror\audits.jsonl"
    report = inspect_audits_jsonl(audits_journal, max_bad_samples=20)
    print(json.dumps(report, ensure_ascii=False, indent=2))
