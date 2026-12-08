#!/usr/bin/env python3
"""
Формирует реестр артефактов CASE-MACHERET-1997-2026 с расчётом SHA-256 по сырым байтам
и генерацией кликабельных ссылок для каждого хеша в контуре TI-ULA.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

CHUNK_SIZE = 1024 * 1024  # 1 MiB


def sha256_raw_bytes(path: Path) -> tuple[str, int]:
    h = hashlib.sha256()
    size = 0
    with path.open("rb") as f:
        while True:
            chunk = f.read(CHUNK_SIZE)
            if not chunk:
                break
            h.update(chunk)
            size += len(chunk)
    return h.hexdigest().lower(), size


def build_url(
    base_url_template: str, commit: str, rel_path: str, sha256_hex: str
) -> str:
    return (
        base_url_template.replace("{commit}", commit)
        .replace("{path}", rel_path.lstrip("/"))
        .replace("{sha256}", sha256_hex)
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build clickable SHA-256 hash links and manifest from raw file bytes."
    )
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument(
        "--commit",
        type=str,
        default="cedb2d6afdb87d7d6f08ae78e548afe304a48ecb",
        help="Целевой коммит для формирования сетевой ссылки на файл.",
    )
    parser.add_argument(
        "--url-template",
        type=str,
        default="https://raw.githubusercontent.com/arhiv1973b/TIULA-A-tor/{commit}/{path}",
        help="Шаблон ссылки с плейсхолдерами {commit}, {path}, {sha256}.",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=Path(
            "evidence/CASE-MACHERET-1997-2026/integrity/hash_links_registry.json"
        ),
    )
    parser.add_argument(
        "--md-out",
        type=Path,
        default=Path("evidence/CASE-MACHERET-1997-2026/integrity/HASH_LINKS_INDEX.md"),
    )
    parser.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args()

    root_resolved = args.root.resolve()
    entries = []

    for p in args.files:
        resolved = p.resolve()
        try:
            rel = resolved.relative_to(root_resolved).as_posix()
        except ValueError:
            rel = resolved.as_posix()

        if not resolved.is_file():
            entries.append(
                {
                    "path": rel,
                    "status": "PENDING_RAW_BYTES_SHA256",
                    "sha256": "PENDING_RAW_BYTES_SHA256",
                    "byte_size": None,
                    "url": None,
                    "markdown_link": f"`PENDING_RAW_BYTES_SHA256` ({rel})",
                }
            )
            continue

        digest, byte_size = sha256_raw_bytes(resolved)
        url = build_url(args.url_template, args.commit, rel, digest)
        entries.append(
            {
                "path": rel,
                "status": "COMPUTED_RAW_BYTES_SHA256",
                "sha256": digest,
                "byte_size": byte_size,
                "url": url,
                "markdown_link": f"[{digest}]({url})",
            }
        )

    payload = {
        "schema_version": "1.0.0",
        "case_id": "CASE-MACHERET-1997-2026",
        "graph_id": "NP-INV-JUSCOGENS-DEFAULT-TO-CONCEALMENT-001",
        "repository": "arhiv1973b/TIULA-A-tor",
        "branch_context": "evidence-mvd-dec-2025 / main",
        "commit": args.commit,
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
        "entries": entries,
    }

    args.json_out.parent.mkdir(parents=True, exist_ok=True)
    args.json_out.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    lines = [
        "# Реестр активных ссылок хешей SHA-256 (TI-ULA / CASE-MACHERET-1997-2026)",
        "",
        f"- Коммит привязки: `{args.commit}`",
        "- Режим записи: `append-only`",
        "- Эпистемический режим: `FACTS_SEPARATED_FROM_HYPOTHESES`",
        "",
        "| Файл | Размер (байт) | Статус | Активная ссылка по хешу SHA-256 |",
        "|---|---:|---|---|",
    ]
    for item in entries:
        size_str = str(item["byte_size"]) if item["byte_size"] is not None else "—"
        lines.append(
            f"| `{item['path']}` | {size_str} | `{item['status']}` | {item['markdown_link']} |"
        )

    args.md_out.parent.mkdir(parents=True, exist_ok=True)
    args.md_out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {args.json_out} and {args.md_out}")


if __name__ == "__main__":
    main()
