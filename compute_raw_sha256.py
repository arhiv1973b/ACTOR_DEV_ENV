#!/usr/bin/env python3
"""
Вычисление SHA-256 исключительно по сырым байтам файлов для CASE-MACHERET-1997-2026.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


CHUNK_SIZE = 1024 * 1024  # 1 MiB


def compute_file_raw_sha256(file_path: Path) -> tuple[str, int]:
    """Читает файл строго в бинарном режиме ('rb') и возвращает (hex_digest, byte_size)."""
    digest = hashlib.sha256()
    total_bytes = 0
    with file_path.open("rb") as handle:
        while True:
            chunk = handle.read(CHUNK_SIZE)
            if not chunk:
                break
            digest.update(chunk)
            total_bytes += len(chunk)
    return digest.hexdigest().lower(), total_bytes


def build_manifest(
    root_dir: Path,
    files: list[Path],
    parent_commit: str,
) -> dict:
    records = []
    for path in files:
        resolved = path.resolve()
        if not resolved.is_file():
            records.append(
                {
                    "path": str(path),
                    "status": "MISSING_OR_NOT_FILE",
                    "sha256": "PENDING_RAW_BYTES_SHA256",
                    "byte_size": None,
                }
            )
            continue

        sha256_hex, byte_size = compute_file_raw_sha256(resolved)
        try:
            rel_path = resolved.relative_to(root_dir.resolve()).as_posix()
        except ValueError:
            rel_path = resolved.as_posix()

        records.append(
            {
                "path": rel_path,
                "status": "VERIFIED_RAW_BYTES_SHA256",
                "sha256": sha256_hex,
                "byte_size": byte_size,
            }
        )

    return {
        "schema_version": "1.0.0",
        "case_id": "CASE-MACHERET-1997-2026",
        "graph_id": "NP-INV-JUSCOGENS-DEFAULT-TO-CONCEALMENT-001",
        "repository": "arhiv1973b/TIULA-A-tor",
        "branch_context": "evidence-mvd-dec-2025 / main",
        "parent_commit": parent_commit,
        "write_mode": "append-only",
        "epistemic_policy": "FACTS_SEPARATED_FROM_HYPOTHESES",
        "legal_scope": {
            "included": [
                "UDHR_1948",
                "JUS_COGENS",
                "ERGA_OMNES",
                "CONSTITUTION_REPUBLIC_OF_MOLDOVA_ART_4",
            ],
            "excluded": ["ECHR", "ECTHR"],
        },
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "author_key": 'A©TOR_KEY="# [⚖ A©tor Declaration]"',
        "artifacts": records,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Compute raw-byte SHA-256 hashes for CASE-MACHERET-1997-2026 artifacts."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path("."),
        help="Корневая директория репозитория для формирования относительных путей.",
    )
    parser.add_argument(
        "--parent-commit",
        type=str,
        default="cedb2d6afdb87d7d6f08ae78e548afe304a48ecb",
        help="Подтверждённый родительский коммит в репозитории.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("evidence-graphs/raw_bytes_sha256_manifest_2026-12-04.json"),
        help="Путь к выходному JSON-манифесту.",
    )
    parser.add_argument(
        "files",
        nargs="+",
        type=Path,
        help="Список файлов приложений и артефактов для расчёта SHA-256.",
    )
    args = parser.parse_args()

    manifest = build_manifest(
        root_dir=args.root,
        files=args.files,
        parent_commit=args.parent_commit,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Manifest written: {args.out}")


if __name__ == "__main__":
    main()
