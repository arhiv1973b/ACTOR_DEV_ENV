import json
import os
from typing import Any


def has_utf8_bom(file_path: str) -> bool:
    """Проверяет наличие UTF-8 BOM (EF BB BF) в начале файла."""
    with open(file_path, "rb") as f:
        return f.read(3) == b"\xef\xbb\xbf"


def inspect_exported_ndjson(
    ndjson_path: str,
    max_bad_samples: int = 20,
) -> dict[str, Any]:
    """
    Потоково проверяет строки active_collisions_and_broken_links.ndjson
    на валидный JSON-объект и подсчитывает записи по export_reasons.
    """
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


if __name__ == "__main__":
    exported_file = r"H:\ACTOR_STORAGE_QUARANTINE\apostille-mirror\active_collisions_and_broken_links.ndjson"
    report = inspect_exported_ndjson(exported_file, max_bad_samples=20)
    print(json.dumps(report, ensure_ascii=False, indent=2))
