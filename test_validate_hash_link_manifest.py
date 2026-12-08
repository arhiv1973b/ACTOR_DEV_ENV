from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import validate_hash_link_manifest as validator


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().lower()


def _base_manifest(entries: list[dict]) -> dict:
    return {
        "schema_version": "1.0.0",
        "case_id": "CASE-MACHERET-1997-2026",
        "graph_id": "NP-INV-JUSCOGENS-DEFAULT-TO-CONCEALMENT-001",
        "parent_commit": "cedb2d6afdb87d7d6f08ae78e548afe304a48ecb",
        "encoding": "UTF-8-no-BOM",
        "entries": entries,
    }


def test_valid_verified_entry_matches_raw_bytes(tmp_path: Path) -> None:
    artifact_rel = Path("evidence") / "sample.bin"
    artifact_path = tmp_path / artifact_rel
    artifact_path.parent.mkdir(parents=True, exist_ok=True)
    raw_content = b"\x00\x01\r\nraw-bytes-check\n\xff"
    artifact_path.write_bytes(raw_content)

    digest = _sha256_bytes(raw_content)
    manifest = _base_manifest(
        [
            {
                "sha256": digest,
                "byte_size": len(raw_content),
                "verification_status": "VERIFIED_RAW_BYTES_SHA256",
                "node_id": "EVID-SAMPLE-01",
                "edge_ids": ["EDG-01"],
                "file_path": artifact_rel.as_posix(),
                "target_url": f"viewer.html?sha256={digest}",
                "link_kind": "local_viewer",
            }
        ]
    )

    errors = validator.validate_manifest(manifest, root_dir=tmp_path, check_disk=True)
    assert errors == []


def test_pending_status_with_non_null_target_url_fails(tmp_path: Path) -> None:
    artifact_path = tmp_path / "pending.txt"
    raw_content = b"pending content"
    artifact_path.write_bytes(raw_content)

    manifest = _base_manifest(
        [
            {
                "sha256": _sha256_bytes(raw_content),
                "byte_size": len(raw_content),
                "verification_status": "PENDING_RAW_BYTES_SHA256",
                "node_id": "NODE-PENDING-01",
                "file_path": "pending.txt",
                "target_url": "viewer.html?sha256=abc",
            }
        ]
    )

    errors = validator.validate_manifest(manifest, root_dir=tmp_path, check_disk=False)
    assert any(
        "target_url: must be null when verification_status is PENDING_RAW_BYTES_SHA256"
        in e
        for e in errors
    )


def test_verified_status_without_target_url_fails(tmp_path: Path) -> None:
    raw_content = b"verified without url"
    manifest = _base_manifest(
        [
            {
                "sha256": _sha256_bytes(raw_content),
                "byte_size": len(raw_content),
                "verification_status": "VERIFIED_RAW_BYTES_SHA256",
                "node_id": "EVID-NO-URL-01",
                "file_path": "doc.pdf",
                "target_url": None,
            }
        ]
    )

    errors = validator.validate_manifest(manifest, root_dir=tmp_path, check_disk=False)
    assert any(
        "target_url: must be a non-empty string when verification_status is VERIFIED_RAW_BYTES_SHA256"
        in e
        for e in errors
    )


def test_manifest_with_utf8_bom_raises_value_error(tmp_path: Path) -> None:
    manifest_file = tmp_path / "bom_manifest.json"
    payload = json.dumps(_base_manifest([]), ensure_ascii=False).encode("utf-8")
    manifest_file.write_bytes(b"\xef\xbb\xbf" + payload)

    try:
        validator.load_manifest(manifest_file)
        raise AssertionError("Expected ValueError for UTF-8 BOM")
    except ValueError as exc:
        assert "UTF-8 BOM" in str(exc)


def test_raw_bytes_sha256_and_size_mismatch_on_disk(tmp_path: Path) -> None:
    artifact_path = tmp_path / "payload.bin"
    artifact_path.write_bytes(b"actual-bytes-on-disk")

    other_bytes = b"different-bytes"
    digest = _sha256_bytes(other_bytes)
    manifest = _base_manifest(
        [
            {
                "sha256": digest,
                "byte_size": len(other_bytes),
                "verification_status": "VERIFIED_RAW_BYTES_SHA256",
                "node_id": "EVID-MISMATCH-01",
                "file_path": "payload.bin",
                "target_url": f"viewer.html?sha256={digest}",
            }
        ]
    )

    errors = validator.validate_manifest(manifest, root_dir=tmp_path, check_disk=True)
    assert any("sha256: mismatch on disk" in e for e in errors)
    assert any("byte_size: mismatch on disk" in e for e in errors)


if __name__ == "__main__":
    import tempfile

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        test_valid_verified_entry_matches_raw_bytes(tmp_path)
        test_pending_status_with_non_null_target_url_fails(tmp_path)
        test_verified_status_without_target_url_fails(tmp_path)
        test_manifest_with_utf8_bom_raises_value_error(tmp_path)
        test_raw_bytes_sha256_and_size_mismatch_on_disk(tmp_path)
    print("ALL TESTS PASSED SUCCESSFULLY!")
