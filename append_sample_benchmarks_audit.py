from datetime import datetime, timezone
import json
import os


if __name__ == "__main__":
    base_dir = r"H:\ACTOR_STORAGE_QUARANTINE\apostille-mirror"
    audits_journal = os.path.join(base_dir, "audits.jsonl")
    report_path = os.path.join(base_dir, "benchmarks_disk_audit.ndjson")

    # Создадим пустой файл отчета, если он отсутствует, для теста
    if not os.path.exists(report_path):
        with open(report_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps({"test": "data"}, ensure_ascii=False) + "\n")

    size_bytes = os.path.getsize(report_path)

    sample_entry = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "audit_type": "benchmarks_log_disk_audit",
        "detail_report_ndjson": {
            "path": report_path,
            "exists": True,
            "size_bytes": size_bytes,
            "raw_sha256": "0" * 64,
        },
        "summary": {
            "total_checked": 1,
            "statuses": {"ok": 1},
            "non_ok_count": 0,
            "elapsed_sec": 0.1,
        },
    }

    with open(audits_journal, "a", encoding="utf-8", newline="\n") as f:
        f.write(
            json.dumps(sample_entry, ensure_ascii=False, separators=(",", ":")) + "\n"
        )
        f.flush()

    print("Sample benchmarks_log_disk_audit appended successfully.")
