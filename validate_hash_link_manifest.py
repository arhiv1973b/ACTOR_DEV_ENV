#!/usr/bin/env python3
"""
Валидатор манифеста связки SHA-256, узла графа, пути файла и целевой ссылки
с проверкой фактических сырых байтов (SHA-256 и размер) на диске.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

try:
    import yaml  # type: ignore[import-untyped]
except ImportError:
    yaml = None

CHUNK_SIZE = 1024 * 1024  # 1 MiB

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
COMMIT_RE = re.compile(r"^[0-9a-f]{7,64}$")
NODE_ID_RE = re.compile(r"^(NODE|EVID|FACT)-[A-Za-z0-9_.-]+$")
EDGE_ID_RE = re.compile(r"^EDG-[A-Za-z0-9_.-]+$")
ALLOWED_LINK_KINDS = {
    "local_viewer",
    "github_blob",
    "ipfs_gateway",
    "doi_archive",
    None,
}
ALLOWED_TOP_KEYS = {
    "schema_version",
    "case_id",
    "graph_id",
    "parent_commit",
    "encoding",
    "entries",
}
ALLOWED_ENTRY_KEYS = {
    "sha256",
    "byte_size",
    "verification_status",
    "node_id",
    "edge_ids",
    "file_path",
    "target_url",
    "link_kind",
    "notes_fact_only",
}


def load_manifest(manifest_path: Path) -> Any:
    raw_bytes = manifest_path.read_bytes()
    if raw_bytes.startswith(b"\xef\xbb\xbf"):
        raise ValueError("Manifest contains UTF-8 BOM; expected UTF-8 without BOM.")
    text = raw_bytes.decode("utf-8")

    suffix = manifest_path.suffix.lower()
    if suffix == ".json":
        return json.loads(text)
    if suffix in {".yaml", ".yml"}:
        if yaml is None:
            raise RuntimeError(
                "PyYAML is not installed. Install pyyaml or use a .json manifest."
            )
        return yaml.safe_load(text)

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        if yaml is not None:
            return yaml.safe_load(text)
        raise ValueError(f"Unsupported or invalid manifest format in {manifest_path}")


def compute_raw_sha256_and_size(file_path: Path) -> tuple[str, int]:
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


def validate_manifest(manifest: Any, root_dir: Path, check_disk: bool) -> list[str]:
    errors: list[str] = []

    if not isinstance(manifest, dict):
        return ["Top-level manifest must be an object/mapping."]

    unknown_top = set(manifest.keys()) - ALLOWED_TOP_KEYS
    if unknown_top:
        errors.append(f"Unknown top-level keys: {sorted(unknown_top)}")

    for req_key in (
        "schema_version",
        "case_id",
        "graph_id",
        "parent_commit",
        "encoding",
        "entries",
    ):
        if req_key not in manifest:
            errors.append(f"Missing required top-level key: '{req_key}'")

    if manifest.get("schema_version") != "1.0.0":
        errors.append(
            f"Invalid schema_version: {manifest.get('schema_version')!r} (expected '1.0.0')"
        )

    for str_key in ("case_id", "graph_id"):
        val = manifest.get(str_key)
        if not isinstance(val, str) or not val.strip():
            errors.append(f"Invalid {str_key}: must be a non-empty string.")

    parent_commit = manifest.get("parent_commit")
    if not isinstance(parent_commit, str) or not COMMIT_RE.match(parent_commit):
        errors.append(f"Invalid parent_commit: {parent_commit!r}")

    if manifest.get("encoding") != "UTF-8-no-BOM":
        errors.append(
            f"Invalid encoding: {manifest.get('encoding')!r} (expected 'UTF-8-no-BOM')"
        )

    entries = manifest.get("entries")
    if not isinstance(entries, list):
        errors.append("'entries' must be a list.")
        return errors

    resolved_root = root_dir.resolve()

    for idx, entry in enumerate(entries):
        prefix = f"entries[{idx}]"
        if not isinstance(entry, dict):
            errors.append(f"{prefix}: entry must be an object/mapping.")
            continue

        unknown_entry = set(entry.keys()) - ALLOWED_ENTRY_KEYS
        if unknown_entry:
            errors.append(f"{prefix}: unknown keys {sorted(unknown_entry)}")

        for req_entry_key in (
            "sha256",
            "byte_size",
            "verification_status",
            "node_id",
            "file_path",
        ):
            if req_entry_key not in entry:
                errors.append(f"{prefix}: missing required key '{req_entry_key}'")

        sha = entry.get("sha256")
        if not isinstance(sha, str) or not SHA256_RE.match(sha):
            errors.append(f"{prefix}.sha256: invalid SHA-256 hex string {sha!r}")

        byte_size = entry.get("byte_size")
        if (
            not isinstance(byte_size, int)
            or isinstance(byte_size, bool)
            or byte_size < 0
        ):
            errors.append(
                f"{prefix}.byte_size: must be a non-negative integer, got {byte_size!r}"
            )

        status = entry.get("verification_status")
        if status not in {"VERIFIED_RAW_BYTES_SHA256", "PENDING_RAW_BYTES_SHA256"}:
            errors.append(f"{prefix}.verification_status: invalid status {status!r}")

        node_id = entry.get("node_id")
        if not isinstance(node_id, str) or not NODE_ID_RE.match(node_id):
            errors.append(f"{prefix}.node_id: invalid node_id {node_id!r}")

        if "edge_ids" in entry and entry["edge_ids"] is not None:
            edge_ids = entry["edge_ids"]
            if not isinstance(edge_ids, list) or any(
                not isinstance(e, str) or not EDGE_ID_RE.match(e) for e in edge_ids
            ):
                errors.append(
                    f"{prefix}.edge_ids: must be a list of valid EDG-* identifiers."
                )

        file_path_str = entry.get("file_path")
        if not isinstance(file_path_str, str) or not file_path_str.strip():
            errors.append(f"{prefix}.file_path: must be a non-empty string.")
            continue

        has_target_url = "target_url" in entry
        target_url = entry.get("target_url")

        if "link_kind" in entry and entry["link_kind"] not in ALLOWED_LINK_KINDS:
            errors.append(
                f"{prefix}.link_kind: invalid link_kind {entry.get('link_kind')!r}"
            )

        if status == "VERIFIED_RAW_BYTES_SHA256":
            if (
                not has_target_url
                or not isinstance(target_url, str)
                or not target_url.strip()
            ):
                errors.append(
                    f"{prefix}.target_url: must be a non-empty string when verification_status is VERIFIED_RAW_BYTES_SHA256."
                )
        elif status == "PENDING_RAW_BYTES_SHA256":
            if has_target_url and target_url is not None:
                errors.append(
                    f"{prefix}.target_url: must be null when verification_status is PENDING_RAW_BYTES_SHA256."
                )

        if check_disk:
            candidate = (resolved_root / file_path_str).resolve()
            try:
                candidate.relative_to(resolved_root)
            except ValueError:
                errors.append(
                    f"{prefix}.file_path: path escapes root directory ({file_path_str!r})."
                )
                continue

            if not candidate.is_file():
                errors.append(
                    f"{prefix}.file_path: file not found on disk: {candidate}"
                )
                continue

            actual_sha, actual_size = compute_raw_sha256_and_size(candidate)
            if status == "VERIFIED_RAW_BYTES_SHA256":
                if isinstance(sha, str) and actual_sha != sha:
                    errors.append(
                        f"{prefix}.sha256: mismatch on disk for {file_path_str}: manifest={sha}, actual={actual_sha}"
                    )
                if isinstance(byte_size, int) and actual_size != byte_size:
                    errors.append(
                        f"{prefix}.byte_size: mismatch on disk for {file_path_str}: manifest={byte_size}, actual={actual_size}"
                    )

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate TI-ULA SHA-256 link manifest against schema and raw bytes on disk."
    )
    parser.add_argument(
        "manifest", type=Path, help="Path to JSON or YAML manifest file."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=Path("."),
        help="Root directory against which relative file_path entries are resolved.",
    )
    parser.add_argument(
        "--no-disk",
        action="store_true",
        help="Skip raw-byte disk checks (schema and link rules only).",
    )
    args = parser.parse_args()

    try:
        manifest = load_manifest(args.manifest)
        errors = validate_manifest(
            manifest=manifest,
            root_dir=args.root,
            check_disk=not args.no_disk,
        )
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if errors:
        print(f"VALIDATION FAILED ({len(errors)} issue(s)):")
        for err in errors:
            print(f"  - {err}")
        return 1

    print(f"VALIDATION PASSED: {args.manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
