import json
import sys
from pathlib import Path
from jsonschema import Draft202012Validator


def validate_artifact(instance_path: Path, schema_path: Path) -> bool:
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    instance = json.loads(instance_path.read_text(encoding="utf-8"))

    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)

    errors = sorted(validator.iter_errors(instance), key=lambda e: list(e.path))
    if not errors:
        print("OK: JSON-объект соответствует схеме Draft 2020-12.")
        return True

    for err in errors:
        path = ".".join(str(p) for p in err.path) or "<root>"
        print(f"ERROR [{path}]: {err.message}")
    return False


if __name__ == "__main__":
    inst = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("canonical.json")
    schm = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("schema.json")
    sys.exit(0 if validate_artifact(inst, schm) else 1)
