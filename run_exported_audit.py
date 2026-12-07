from datetime import datetime, timezone
import hashlib
import json
import os
from typing import Any, Callable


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


def _default_collision_key(entry: dict[str, Any]) -> tuple[Any, ...] | None:
    out_path = entry.get("output_path")
    logged_sha = entry.get("logged_raw_sha256")
    if out_path is None and logged_sha is None:
        return None
    return (out_path, logged_sha)


def _default_is_excluded_collision(entry: dict[str, Any]) -> bool:
    if entry.get("collision_exception") is True:
        return True
    meta = entry.get("meta")
    if isinstance(meta, dict) and meta.get("collision_exception") is True:
        return True
    return entry.get("status") == "ok_hash_but_size_differs"


def export_active_collisions_and_broken_links(
    input_ndjson_path: str,
    output_ndjson_path: str,
    collision_key_fn: Callable[
        [dict[str, Any]], tuple[Any, ...] | None
    ] = _default_collision_key,
    is_excluded_fn: Callable[[dict[str, Any]], bool] = _default_is_excluded_collision,
) -> dict[str, Any]:
    if not os.path.isfile(input_ndjson_path):
        return {
            "input_ndjson_path": input_ndjson_path,
            "output_ndjson_path": output_ndjson_path,
            "exists": False,
            "error": "input_file_not_found",
        }

    parent = os.path.dirname(output_ndjson_path)
    if parent:
        os.makedirs(parent, exist_ok=True)

    seen_first_line: dict[tuple[Any, ...], int] = {}
    total_non_empty = 0
    written_count = 0
    active_collision_count = 0
    broken_link_count = 0

    with (
        open(input_ndjson_path, "r", encoding="utf-8-sig", newline="") as src_f,
        open(output_ndjson_path, "w", encoding="utf-8", newline="\n") as dst_f,
    ):
        for line_no, raw_line in enumerate(src_f, start=1):
            stripped = raw_line.strip()
            if not stripped:
                continue
            total_non_empty += 1

            try:
                parsed = json.loads(stripped)
            except json.JSONDecodeError as exc:
                broken_link_count += 1
                written_count += 1
                out_rec = {
                    "source_line": line_no,
                    "export_reasons": ["broken_link"],
                    "broken_link_reason": "invalid_json",
                    "detail": str(exc),
                    "raw_line": stripped,
                }
                dst_f.write(
                    json.dumps(out_rec, ensure_ascii=False, separators=(",", ":"))
                    + "\n"
                )
                continue

            if not isinstance(parsed, dict):
                broken_link_count += 1
                written_count += 1
                out_rec = {
                    "source_line": line_no,
                    "export_reasons": ["broken_link"],
                    "broken_link_reason": "not_a_json_object",
                    "type": type(parsed).__name__,
                    "record": parsed,
                }
                dst_f.write(
                    json.dumps(out_rec, ensure_ascii=False, separators=(",", ":"))
                    + "\n"
                )
                continue

            reasons: list[str] = []
            broken_reason: str | None = None
            collision_meta: dict[str, Any] | None = None

            target_path = parsed.get("output_path") or parsed.get("report_path")
            if not isinstance(target_path, str) or not target_path.strip():
                reasons.append("broken_link")
                broken_reason = "missing_target_path"
            elif not os.path.isfile(target_path):
                reasons.append("broken_link")
                broken_reason = "target_file_not_found"

            key = collision_key_fn(parsed)
            if key is not None:
                first_line = seen_first_line.get(key)
                if first_line is None:
                    seen_first_line[key] = line_no
                elif not is_excluded_fn(parsed):
                    reasons.append("active_collision")
                    collision_meta = {
                        "first_seen_line": first_line,
                        "collision_key": list(key),
                    }

            if reasons:
                if "broken_link" in reasons:
                    broken_link_count += 1
                if "active_collision" in reasons:
                    active_collision_count += 1
                written_count += 1

                out_rec = {
                    "source_line": line_no,
                    "export_reasons": reasons,
                    "broken_link_reason": broken_reason,
                    "collision": collision_meta,
                    "record": parsed,
                }
                dst_f.write(
                    json.dumps(out_rec, ensure_ascii=False, separators=(",", ":"))
                    + "\n"
                )

    return {
        "input_ndjson_path": input_ndjson_path,
        "output_ndjson_path": output_ndjson_path,
        "exists": True,
        "total_non_empty_lines": total_non_empty,
        "exported_records": written_count,
        "active_collision_records": active_collision_count,
        "broken_link_records": broken_link_count,
    }


def inspect_exported_ndjson(
    ndjson_path: str,
    max_bad_samples: int = 20,
) -> dict[str, Any]:
    if not os.path.isfile(ndjson_path):
        return {
            "ndjson_path": ndjson_path,
            "exists": False,
            "error": "file_not_found",
        }

    bom_present = has_utf8_bom(ndjson_path)
    total_lines = 0
    empty_lines = 0
    valid_objects = 0
    invalid_json_lines = 0
    non_dict_lines = 0
    missing_or_invalid_reasons = 0

    reason_tag_counts: dict[str, int] = {}
    reason_combo_counts: dict[str, int] = {}
    bad_samples: list[dict[str, Any]] = []

    with open(ndjson_path, "r", encoding="utf-8", newline="") as f:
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
            reasons_raw = parsed.get("export_reasons")

            if not isinstance(reasons_raw, list) or not reasons_raw:
                missing_or_invalid_reasons += 1
                if len(bad_samples) < max_bad_samples:
                    bad_samples.append(
                        {
                            "line": line_no,
                            "reason": "missing_or_invalid_export_reasons",
                            "export_reasons": reasons_raw,
                            "preview": stripped[:160],
                        }
                    )
                continue

            normalized_tags: list[str] = []
            has_non_str_tag = False
            for tag in reasons_raw:
                if isinstance(tag, str) and tag.strip():
                    clean_tag = tag.strip()
                    reason_tag_counts[clean_tag] = (
                        reason_tag_counts.get(clean_tag, 0) + 1
                    )
                    normalized_tags.append(clean_tag)
                else:
                    has_non_str_tag = True

            if has_non_str_tag or not normalized_tags:
                missing_or_invalid_reasons += 1

            combo_key = (
                "|".join(sorted(set(normalized_tags))) if normalized_tags else "_empty_"
            )
            reason_combo_counts[combo_key] = reason_combo_counts.get(combo_key, 0) + 1

    return {
        "ndjson_path": ndjson_path,
        "exists": True,
        "size_bytes": os.path.getsize(ndjson_path),
        "utf8_bom_present": bom_present,
        "total_lines": total_lines,
        "empty_lines": empty_lines,
        "valid_objects": valid_objects,
        "invalid_json_lines": invalid_json_lines,
        "non_dict_lines": non_dict_lines,
        "missing_or_invalid_reasons": missing_or_invalid_reasons,
        "export_reasons_by_tag": reason_tag_counts,
        "export_reasons_by_combination": reason_combo_counts,
        "bad_samples": bad_samples,
    }


def append_exported_ndjson_audit(
    audit_log_path: str,
    exported_ndjson_path: str,
    inspection_report: dict[str, Any],
    chunk_size: int = 1_048_576,
    extra_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    parent = os.path.dirname(audit_log_path)
    if parent:
        os.makedirs(parent, exist_ok=True)

    exists = os.path.isfile(exported_ndjson_path)
    actual_size = os.path.getsize(exported_ndjson_path) if exists else None
    actual_sha256 = (
        compute_raw_sha256(exported_ndjson_path, chunk_size=chunk_size)
        if exists
        else None
    )

    summary_block: dict[str, Any] = {
        "exists": inspection_report.get("exists"),
        "utf8_bom_present": inspection_report.get("utf8_bom_present"),
        "total_lines": inspection_report.get("total_lines"),
        "empty_lines": inspection_report.get("empty_lines"),
        "valid_objects": inspection_report.get("valid_objects"),
        "invalid_json_lines": inspection_report.get("invalid_json_lines"),
        "non_dict_lines": inspection_report.get("non_dict_lines"),
        "missing_or_invalid_reasons": inspection_report.get(
            "missing_or_invalid_reasons"
        ),
        "export_reasons_by_tag": inspection_report.get("export_reasons_by_tag", {}),
        "export_reasons_by_combination": inspection_report.get(
            "export_reasons_by_combination", {}
        ),
        "bad_samples_count": len(inspection_report.get("bad_samples", []))
        if isinstance(inspection_report.get("bad_samples"), list)
        else 0,
    }

    record: dict[str, Any] = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "audit_type": "exported_collisions_broken_links_audit",
        "target_ndjson": {
            "path": exported_ndjson_path,
            "exists": exists,
            "size_bytes": actual_size,
            "raw_sha256": actual_sha256,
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
    base_dir = r"H:\ACTOR_STORAGE_QUARANTINE\apostille-mirror"
    src_file = os.path.join(base_dir, "benchmarks_disk_audit.ndjson")
    dst_file = os.path.join(base_dir, "active_collisions_and_broken_links.ndjson")
    audits_journal = os.path.join(base_dir, "audits.jsonl")

    # 1. Выгрузка активных коллизий и битых связей
    export_active_collisions_and_broken_links(src_file, dst_file)

    # 2. Инспекция выгруженного файла
    report = inspect_exported_ndjson(dst_file)

    # 3. Дописывание результатов в audits.jsonl
    written = append_exported_ndjson_audit(
        audit_log_path=audits_journal,
        exported_ndjson_path=dst_file,
        inspection_report=report,
        extra_meta={"source": "run_exported_audit"},
    )
    print(json.dumps(written, ensure_ascii=False, indent=2))
