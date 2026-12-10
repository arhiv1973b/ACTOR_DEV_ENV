from __future__ import annotations

import base64
import hashlib
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any

_SHA1_RE = re.compile(r"^[0-9a-f]{40}$")


def _run_git(repo_path: Path, args: list[str]) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["git", "-C", str(repo_path), *args],
        capture_output=True,
        check=False,
    )


def check_commit(
    repo_path: Path,
    commit_sha: str,
    expected_parent: str | None = None,
) -> dict[str, Any]:
    if not _SHA1_RE.match(commit_sha):
        return {"status": "HASH_MISMATCH", "error_detail": "Invalid commit SHA format"}
    if expected_parent is not None and not _SHA1_RE.match(expected_parent):
        return {"status": "HASH_MISMATCH", "error_detail": "Invalid expected_parent SHA format"}

    obj_type = _run_git(repo_path, ["cat-file", "-t", commit_sha])
    if obj_type.returncode != 0 or obj_type.stdout.decode("utf-8", errors="replace").strip() != "commit":
        return {"status": "OBJECT_NOT_FOUND", "error_detail": f"Commit {commit_sha} not found"}

    raw_cat = _run_git(repo_path, ["cat-file", "-p", commit_sha])
    if raw_cat.returncode != 0:
        return {"status": "OBJECT_NOT_FOUND", "error_detail": "Failed to read commit object"}

    # Verify cryptographic SHA-1 integrity of the commit object itself
    recomputed = _run_git_stdin(repo_path, ["hash-object", "-t", "commit", "--stdin"], raw_cat.stdout)
    if recomputed.returncode != 0 or recomputed.stdout.decode("utf-8").strip() != commit_sha:
        return {"status": "HASH_MISMATCH", "error_detail": "Commit hash-object verification failed"}

    tree_proc = _run_git(repo_path, ["rev-parse", f"{commit_sha}^{{tree}}"])
    if tree_proc.returncode != 0:
        return {"status": "HASH_MISMATCH", "error_detail": "Failed to resolve commit tree"}
    tree_sha = tree_proc.stdout.decode("utf-8").strip()

    parent_proc = _run_git(repo_path, ["rev-parse", f"{commit_sha}^"])
    actual_parent = parent_proc.stdout.decode("utf-8").strip() if parent_proc.returncode == 0 else None

    if expected_parent is not None and actual_parent != expected_parent:
        return {
            "status": "HASH_MISMATCH",
            "error_detail": f"Parent mismatch: expected {expected_parent}, got {actual_parent}",
        }

    return {
        "status": "FOUND_VERIFIED",
        "verification": {
            "commit_sha": commit_sha,
            "parent_sha": actual_parent,
            "tree_sha": tree_sha,
            "cat_file_raw": base64.b64encode(raw_cat.stdout).decode("ascii"),
        },
    }


def _run_git_stdin(
    repo_path: Path, args: list[str], stdin_data: bytes
) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["git", "-C", str(repo_path), *args],
        input=stdin_data,
        capture_output=True,
        check=False,
    )


def create_bundle(repo_path: Path, commit_sha: str, output_bundle_path: Path) -> tuple[bytes, str]:
    if not _SHA1_RE.match(commit_sha):
        raise ValueError("Invalid commit SHA")

    # Create a temporary ref-free bundle pointing only at a temporary detached tag inside a temp ref
    temp_ref = f"refs/a2a-temp/{commit_sha}"
    upd = _run_git(repo_path, ["update-ref", temp_ref, commit_sha])
    if upd.returncode != 0:
        raise RuntimeError(f"Failed to stage temporary ref: {upd.stderr.decode('utf-8', errors='replace')}")
    try:
        res = _run_git(repo_path, ["bundle", "create", str(output_bundle_path), temp_ref])
        if res.returncode != 0:
            raise RuntimeError(f"git bundle create failed: {res.stderr.decode('utf-8', errors='replace')}")
    finally:
        _run_git(repo_path, ["update-ref", "-d", temp_ref])

    bundle_bytes = output_bundle_path.read_bytes()
    digest = hashlib.sha256(bundle_bytes).hexdigest()
    return bundle_bytes, digest


def verify_bundle(bundle_bytes: bytes, expected_sha256: str) -> bool:
    actual_sha256 = hashlib.sha256(bundle_bytes).hexdigest()
    if actual_sha256 != expected_sha256:
        return False

    with tempfile.TemporaryDirectory(prefix="a2a_bundle_verify_") as tmp:
        tmp_dir = Path(tmp)
        bundle_file = tmp_dir / "artifact.bundle"
        bundle_file.write_bytes(bundle_bytes)
        bare_repo = tmp_dir / "verify.git"
        init_res = subprocess.run(
            ["git", "init", "--bare", str(bare_repo)],
            capture_output=True,
            check=False,
        )
        if init_res.returncode != 0:
            return False
        ver_res = subprocess.run(
            ["git", "-C", str(bare_repo), "bundle", "verify", str(bundle_file)],
            capture_output=True,
            check=False,
        )
        return ver_res.returncode == 0
