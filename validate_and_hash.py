import hashlib
import json
import sys
from pathlib import Path
from jsonschema import Draft202012Validator


def validate_and_hash(instance_path: Path, schema_path: Path) -> dict:
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    raw_bytes = instance_path.read_bytes()
    instance = json.loads(raw_bytes.decode("utf-8"))

    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)

    raw_errors = sorted(validator.iter_errors(instance), key=lambda e: list(e.path))
    if not raw_errors:
        return {
            "valid": True,
            "file": str(instance_path),
            "sha256_raw": hashlib.sha256(raw_bytes).hexdigest(),
            "errors": [],
        }

    formatted_errors = [
        {
            "path": ".".join(str(p) for p in err.path) or "<root>",
            "message": err.message,
        }
        for err in raw_errors
    ]
    return {
        "valid": False,
        "file": str(instance_path),
        "sha256_raw": None,
        "errors": formatted_errors,
    }


def main(argv: list[str]) -> int:
    as_json = "--json" in argv
    args = [a for a in argv if a != "--json"]

    inst = Path(args[0]) if len(args) > 0 else Path("canonical.json")
    schm = Path(args[1]) if len(args) > 1 else Path("schema.json")

    result = validate_and_hash(inst, schm)

    if as_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif result["valid"]:
        print("OK: JSON-объект соответствует схеме Draft 2020-12.")
        print(f"SHA-256 (raw bytes): {result['sha256_raw']}")
    else:
        for err in result["errors"]:
            print(f"ERROR [{err['path']}]: {err['message']}")

    return 0 if result["valid"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
