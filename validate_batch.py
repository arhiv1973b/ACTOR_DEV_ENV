import fnmatch
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from jsonschema import Draft202012Validator

UTF8_BOM = b"\xef\xbb\xbf"
GLOB_CHARS = set("*?[")


def canonicalize_json_bytes(instance: object) -> bytes:
    canonical_text = (
        json.dumps(instance, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    )
    return canonical_text.encode("utf-8")


def write_canonical_copy(
    source_path: Path,
    canonical_bytes: bytes,
    fix_dir: Path,
) -> dict:
    fix_dir.mkdir(parents=True, exist_ok=True)
    try:
        rel = source_path.resolve().relative_to(Path.cwd().resolve())
        dest_path = fix_dir / rel
    except ValueError:
        dest_path = fix_dir / source_path.name

    dest_path.parent.mkdir(parents=True, exist_ok=True)
    dest_path.write_bytes(canonical_bytes)
    return {
        "source": str(source_path),
        "output": str(dest_path),
        "byte_size": len(canonical_bytes),
        "sha256_raw": hashlib.sha256(canonical_bytes).hexdigest(),
    }


def is_excluded(path: Path, exclude_patterns: list[str]) -> bool:
    if not exclude_patterns:
        return False

    posix_str = path.as_posix()
    name_str = path.name
    resolved_posix = path.resolve().as_posix()

    for pat in exclude_patterns:
        norm_pat = Path(pat).as_posix()
        if (
            fnmatch.fnmatchcase(name_str, norm_pat)
            or fnmatch.fnmatchcase(posix_str, norm_pat)
            or fnmatch.fnmatchcase(resolved_posix, norm_pat)
            or path.match(norm_pat)
        ):
            return True
    return False


def expand_instance_paths(
    raw_targets: list[str],
    recursive: bool = True,
    exclude_patterns: list[str] | None = None,
) -> list[Path]:
    excludes = exclude_patterns or []
    expanded: list[Path] = []
    seen: set[Path] = set()

    def _add_candidate(candidate: Path) -> None:
        if candidate.is_file() and not is_excluded(candidate, excludes):
            resolved = candidate.resolve()
            if resolved not in seen:
                seen.add(resolved)
                expanded.append(candidate)

    for raw in raw_targets:
        has_glob = any(ch in GLOB_CHARS for ch in raw)
        if has_glob:
            path_obj = Path(raw)
            if path_obj.is_absolute():
                anchor = Path(path_obj.anchor)
                rel_pattern = str(path_obj.relative_to(anchor))
                matches = sorted(anchor.glob(rel_pattern))
            else:
                matches = sorted(Path(".").glob(raw))

            if matches:
                for match in matches:
                    if match.is_dir():
                        walker = (
                            match.rglob("*.json") if recursive else match.glob("*.json")
                        )
                        for sub in sorted(walker):
                            _add_candidate(sub)
                    else:
                        _add_candidate(match)
            else:
                missing = Path(raw)
                if not is_excluded(missing, excludes):
                    resolved_missing = missing.resolve()
                    if resolved_missing not in seen:
                        seen.add(resolved_missing)
                        expanded.append(missing)
            continue

        target = Path(raw)
        if target.is_dir():
            walker = target.rglob("*.json") if recursive else target.glob("*.json")
            for found in sorted(walker):
                _add_candidate(found)
        else:
            if not is_excluded(target, excludes):
                resolved = target.resolve()
                if resolved not in seen:
                    seen.add(resolved)
                    expanded.append(target)

    return expanded


def verify_merkle_proof(
    leaf_hash: str,
    proof: list[dict[str, str]] | None,
    merkle_root: str | None,
) -> bool:
    if not leaf_hash or not merkle_root or proof is None:
        return False

    try:
        current = bytes.fromhex(leaf_hash.lower())
        expected_root = bytes.fromhex(merkle_root.lower())
    except ValueError:
        return False

    for step in proof:
        side = step.get("side")
        sibling_hex = step.get("hash")
        if side not in ("left", "right") or not isinstance(sibling_hex, str):
            return False

        try:
            sibling = bytes.fromhex(sibling_hex.lower())
        except ValueError:
            return False

        if side == "right":
            combined = current + sibling
        else:
            combined = sibling + current

        current = hashlib.sha256(combined).digest()

    return current == expected_root


def build_merkle_tree_and_proofs(
    hex_hashes: list[str],
) -> tuple[str | None, dict[str, list[dict[str, str]]]]:
    if not hex_hashes:
        return None, {}

    ordered_hex = sorted(h.lower() for h in hex_hashes)
    proofs_by_hash: dict[str, list[dict[str, str]]] = {h: [] for h in ordered_hex}

    unique_ordered_hex = list(proofs_by_hash.keys())
    level: list[bytes] = [bytes.fromhex(h) for h in unique_ordered_hex]
    leaf_positions: dict[str, int] = {h: i for i, h in enumerate(unique_ordered_hex)}

    while len(level) > 1:
        if len(level) % 2 == 1:
            level.append(level[-1])

        for leaf_hex, pos in leaf_positions.items():
            if pos % 2 == 0:
                sibling_pos = pos + 1
                side = "right"
            else:
                sibling_pos = pos - 1
                side = "left"

            proofs_by_hash[leaf_hex].append(
                {
                    "side": side,
                    "hash": level[sibling_pos].hex(),
                }
            )
            leaf_positions[leaf_hex] = pos // 2

        next_level: list[bytes] = []
        for idx in range(0, len(level), 2):
            combined = level[idx] + level[idx + 1]
            next_level.append(hashlib.sha256(combined).digest())
        level = next_level

    return level[0].hex(), proofs_by_hash


def validate_single_file(
    instance_path: Path,
    validator: Draft202012Validator,
    require_canonical: bool = False,
    fix_canonical_dir: Path | None = None,
) -> tuple[dict, dict | None]:
    if not instance_path.exists():
        return (
            {
                "valid": False,
                "file": str(instance_path),
                "byte_size": None,
                "utf8_bom_absent": None,
                "canonical_json": None,
                "sha256_raw": None,
                "duplicate_sha256": None,
                "merkle_proof": None,
                "merkle_proof_verified": None,
                "errors": [{"path": "<file>", "message": "File not found."}],
            },
            None,
        )

    raw_bytes = instance_path.read_bytes()
    byte_size = len(raw_bytes)
    has_bom = raw_bytes.startswith(UTF8_BOM)
    utf8_bom_absent = not has_bom

    errors: list[dict[str, str]] = []
    if has_bom:
        errors.append(
            {
                "path": "<encoding>",
                "message": "UTF-8 BOM (EF BB BF) detected; expected UTF-8 without BOM.",
            }
        )

    instance = None
    try:
        instance = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        errors.append({"path": "<json>", "message": str(exc)})

    canonical_json: bool | None = None
    expected_canonical: bytes | None = None
    if instance is not None:
        expected_canonical = canonicalize_json_bytes(instance)
        canonical_json = raw_bytes == expected_canonical
        if require_canonical and not canonical_json:
            errors.append(
                {
                    "path": "<canonical>",
                    "message": "JSON is not canonical (expected sorted keys, 2-space indent, LF newline, no BOM).",
                }
            )

        raw_errors = sorted(validator.iter_errors(instance), key=lambda e: list(e.path))
        for err in raw_errors:
            errors.append(
                {
                    "path": ".".join(str(p) for p in err.path) or "<root>",
                    "message": err.message,
                }
            )

    fixed_record: dict | None = None
    if fix_canonical_dir is not None and expected_canonical is not None:
        fixed_record = write_canonical_copy(
            instance_path, expected_canonical, fix_canonical_dir
        )

    is_valid = len(errors) == 0
    sha256_hex = hashlib.sha256(raw_bytes).hexdigest() if is_valid else None
    return (
        {
            "valid": is_valid,
            "file": str(instance_path),
            "byte_size": byte_size,
            "utf8_bom_absent": utf8_bom_absent,
            "canonical_json": canonical_json,
            "sha256_raw": sha256_hex,
            "duplicate_sha256": False if is_valid else None,
            "merkle_proof": [] if is_valid else None,
            "merkle_proof_verified": False if is_valid else None,
            "errors": errors,
        },
        fixed_record,
    )


def validate_batch(
    instance_paths: list[Path],
    schema_path: Path,
    require_canonical: bool = False,
    fix_canonical_dir: Path | None = None,
) -> dict:
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)

    results: list[dict] = []
    fixed_files: list[dict] = []
    for p in instance_paths:
        item_res, fixed_rec = validate_single_file(
            p,
            validator,
            require_canonical=require_canonical,
            fix_canonical_dir=fix_canonical_dir,
        )
        results.append(item_res)
        if fixed_rec is not None:
            fixed_files.append(fixed_rec)

    valid_hashes = [r["sha256_raw"] for r in results if r["valid"] and r["sha256_raw"]]
    hash_counts = Counter(valid_hashes)
    duplicate_hashes = sorted(h for h, cnt in hash_counts.items() if cnt > 1)
    duplicate_set = set(duplicate_hashes)

    for entry in results:
        h = entry["sha256_raw"]
        if entry["valid"] and h:
            is_dup = h in duplicate_set
            entry["duplicate_sha256"] = is_dup
            if is_dup:
                entry["valid"] = False
                entry["errors"].append(
                    {
                        "path": "<uniqueness>",
                        "message": f"Duplicate sha256_raw detected among valid files: {h}",
                    }
                )

    unique_valid_hashes = [
        r["sha256_raw"] for r in results if r["valid"] and r["sha256_raw"]
    ]
    merkle_root, proofs_by_hash = build_merkle_tree_and_proofs(unique_valid_hashes)

    for entry in results:
        h = entry["sha256_raw"]
        if entry["valid"] and h and h in proofs_by_hash:
            proof = proofs_by_hash[h]
            entry["merkle_proof"] = proof
            entry["merkle_proof_verified"] = verify_merkle_proof(h, proof, merkle_root)
        elif not entry["valid"]:
            entry["merkle_proof"] = None
            entry["merkle_proof_verified"] = None

    valid_count = len(unique_valid_hashes)
    total_count = len(results)

    return {
        "all_valid": valid_count == total_count,
        "canonical_required": require_canonical,
        "fix_canonical_dir": str(fix_canonical_dir)
        if fix_canonical_dir is not None
        else None,
        "fixed_files_count": len(fixed_files),
        "fixed_files": fixed_files,
        "merkle_root": merkle_root,
        "merkle_leaf_count": valid_count,
        "unique_sha256_among_valid": len(duplicate_hashes) == 0,
        "duplicate_sha256_count": len(duplicate_hashes),
        "duplicate_sha256_hashes": duplicate_hashes,
        "report_file": None,
        "report_sha256_raw": None,
        "summary": {
            "total": total_count,
            "valid": valid_count,
            "invalid": total_count - valid_count,
        },
        "schema": str(schema_path),
        "results": results,
    }


def write_report_and_hash(report: dict, out_path: Path) -> str:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    report["report_file"] = str(out_path)
    report["report_sha256_raw"] = None

    initial_bytes = (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode(
        "utf-8"
    )
    out_path.write_bytes(initial_bytes)

    written_raw = out_path.read_bytes()
    report_sha256 = hashlib.sha256(written_raw).hexdigest()
    report["report_sha256_raw"] = report_sha256

    final_bytes = (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode(
        "utf-8"
    )
    out_path.write_bytes(final_bytes)
    return hashlib.sha256(out_path.read_bytes()).hexdigest()


def parse_cli_args(
    argv: list[str],
) -> tuple[
    bool, bool, bool, Path | None, Path | None, list[str], list[str], str | None
]:
    as_json = False
    no_recursive = False
    require_canonical = False
    fix_dir: Path | None = None
    out_path: Path | None = None
    excludes: list[str] = []
    positional: list[str] = []

    idx = 0
    while idx < len(argv):
        token = argv[idx]
        if token == "--json":
            as_json = True
        elif token == "--no-recursive":
            no_recursive = True
        elif token == "--canonical":
            require_canonical = True
        elif token == "--fix-canonical":
            if idx + 1 >= len(argv):
                return (
                    False,
                    False,
                    False,
                    None,
                    None,
                    [],
                    [],
                    "Missing value after --fix-canonical",
                )
            fix_dir = Path(argv[idx + 1])
            idx += 1
        elif token.startswith("--fix-canonical="):
            value = token.split("=", 1)[1]
            if not value:
                return (
                    False,
                    False,
                    False,
                    None,
                    None,
                    [],
                    [],
                    "Empty value after --fix-canonical=",
                )
            fix_dir = Path(value)
        elif token == "--out":
            if idx + 1 >= len(argv):
                return (
                    False,
                    False,
                    False,
                    None,
                    None,
                    [],
                    [],
                    "Missing value after --out",
                )
            out_path = Path(argv[idx + 1])
            idx += 1
        elif token.startswith("--out="):
            value = token.split("=", 1)[1]
            if not value:
                return (
                    False,
                    False,
                    False,
                    None,
                    None,
                    [],
                    [],
                    "Empty value after --out=",
                )
            out_path = Path(value)
        elif token == "--exclude":
            if idx + 1 >= len(argv):
                return (
                    False,
                    False,
                    False,
                    None,
                    None,
                    [],
                    [],
                    "Missing value after --exclude",
                )
            excludes.append(argv[idx + 1])
            idx += 1
        elif token.startswith("--exclude="):
            value = token.split("=", 1)[1]
            if not value:
                return False, False, False, None, [], [], "Empty value after --exclude="
            excludes.append(value)
        else:
            positional.append(token)
        idx += 1

    return (
        as_json,
        not no_recursive,
        require_canonical,
        fix_dir,
        out_path,
        excludes,
        positional,
        None,
    )


def main(argv: list[str]) -> int:
    (
        as_json,
        recursive,
        require_canonical,
        fix_dir,
        out_path,
        excludes,
        args,
        parse_error,
    ) = parse_cli_args(argv)
    if parse_error:
        print(f"Error: {parse_error}", file=sys.stderr)
        return 2

    if len(args) < 2:
        print(
            "Usage: python validate_batch.py <schema.json> <target1> [target2 ...] "
            "[--canonical] [--fix-canonical <dir>] [--exclude <glob>] [--no-recursive] "
            "[--out <report.json>] [--json]",
            file=sys.stderr,
        )
        return 2

    schema_path = Path(args[0])
    instance_paths = expand_instance_paths(
        args[1:],
        recursive=recursive,
        exclude_patterns=excludes,
    )

    report = validate_batch(
        instance_paths,
        schema_path,
        require_canonical=require_canonical,
        fix_canonical_dir=fix_canonical_dir,
    )

    if out_path is not None:
        write_report_and_hash(report, out_path)

    serialized_report = json.dumps(report, ensure_ascii=False, indent=2) + "\n"

    if as_json:
        print(serialized_report, end="")
    else:
        for item in report["results"]:
            if item["valid"]:
                proof_len = len(item["merkle_proof"] or [])
                print(
                    f"OK [{item['file']}]: bytes={item['byte_size']}, "
                    f"bom_absent={item['utf8_bom_absent']}, canonical={item['canonical_json']}, "
                    f"sha256={item['sha256_raw']}, dup={item['duplicate_sha256']}, "
                    f"proof_steps={proof_len}, "
                    f"proof_verified={item['merkle_proof_verified']}"
                )
            else:
                print(
                    f"FAIL [{item['file']}]: bytes={item['byte_size']}, "
                    f"bom_absent={item['utf8_bom_absent']}, canonical={item['canonical_json']}, "
                    f"dup={item['duplicate_sha256']}"
                )
                for err in item["errors"]:
                    print(f"  ERROR [{err['path']}]: {err['message']}")
        s = report["summary"]
        print(f"Summary: {s['valid']}/{s['total']} valid, {s['invalid']} invalid.")
        print(
            f"Unique SHA-256: {report['unique_sha256_among_valid']} "
            f"(duplicates={report['duplicate_sha256_count']})"
        )
        if report["fix_canonical_dir"] is not None:
            print(
                f"Canonicalized files ({report['fixed_files_count']}) -> {report['fix_canonical_dir']}"
            )
        print(
            f"Merkle root ({report['merkle_leaf_count']} valid leaves): {report['merkle_root']}"
        )
        if out_path is not None:
            print(f"Report written to: {report['report_file']}")
            print(f"Report SHA-256 (raw bytes): {report['report_sha256_raw']}")

    return 0 if report["all_valid"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
