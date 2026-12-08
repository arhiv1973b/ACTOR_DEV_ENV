import os
import sys
import ast


def audit_and_repair_python_files(root_dir):
    print(f"=== Auditing and Repairing Python tools in {root_dir} ===")
    py_files = []
    for root, dirs, files in os.walk(root_dir):
        if ".venv" in root or "node_modules" in root or ".git" in root:
            continue
        for file in files:
            if file.endswith(".py"):
                py_files.append(os.path.join(root, file))

    print(f"Found {len(py_files)} Python files to check.")

    repaired_count = 0
    failed_count = 0

    for path in py_files:
        rel_path = os.path.relpath(path, root_dir)
        try:
            with open(path, "rb") as f:
                raw = f.read()

            modified = False
            # 1. Remove UTF-8 BOM if present
            if raw.startswith(b"\xef\xbb\xbf"):
                raw = raw[3:]
                modified = True

            try:
                content = raw.decode("utf-8")
            except UnicodeDecodeError:
                content = raw.decode("latin-1")
                modified = True

            # 2. Specific fixes for known files
            if os.path.basename(path) == "model_switcher.py":
                if "def default_routes() -> list[ModelRoute]," in content:
                    content = content.replace(
                        "def default_routes() -> list[ModelRoute],",
                        "def default_routes() -> list[ModelRoute]:",
                    )
                    modified = True

            # Fix ACTOR_KEY used as variable identifier (which is invalid in Python)
            if "ACTOR_KEY" in content:
                # Replace variable usages of ACTOR_KEY with ACTOR_KEY
                # Keep string literals like "ACTOR_KEY" or '# [⚖ A©tor Declaration]' if they are dict keys or comments
                # But identifier ACTOR_KEY = ... or {ACTOR_KEY} or f"...{ACTOR_KEY}..." must use ACTOR_KEY
                content = content.replace("ACTOR_KEY =", "ACTOR_KEY =")
                content = content.replace("{ACTOR_KEY}", "{ACTOR_KEY}")
                content = content.replace('f"[{ACTOR_KEY}]', 'f"[{ACTOR_KEY}]')
                content = content.replace("f'[{ACTOR_KEY}]", "f'[{ACTOR_KEY}]")
                content = content.replace("ACTOR_KEY", "ACTOR_KEY")
                modified = True

            # If file has non-ASCII characters and lacks coding header, add it
            if any(ord(c) > 127 for c in content):
                if (
                    "# -*- coding: utf-8 -*-" not in content
                    and "# coding: utf-8" not in content
                ):
                    content = "# -*- coding: utf-8 -*-\n" + content
                    modified = True

            # Validate syntax
            ast.parse(content, filename=path)

            if modified:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(content)
                print(f"[REPAIRED] {rel_path}")
                repaired_count += 1

        except Exception as e:
            print(f"[FAIL] {rel_path}: {e}")
            failed_count += 1

    print(f"\n=== Repair Complete ===")
    print(f"Repaired / Updated: {repaired_count}")
    print(f"Still failing syntax: {failed_count}")


if __name__ == "__main__":
    audit_and_repair_python_files(os.getcwd())
