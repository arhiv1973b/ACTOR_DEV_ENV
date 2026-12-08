import subprocess
import configparser
import pathlib

print("=== 1. .gitmodules entries ==::")
cfg = configparser.ConfigParser()
cfg.read(".gitmodules", encoding="utf-8")
for sec in cfg.sections():
    if sec.startswith("submodule "):
        name = sec.split('"', 1)[1].rsplit('"', 1)[0]
        path = cfg.get(sec, "path", fallback="")
        url = cfg.get(sec, "url", fallback="")
        if "forensic_sandbox" in path or "testcontainers" in path or "forensic_sandbox" in name or "testcontainers" in name:
            print(f"  [{name}] path={path} | url={url}")

print("\n=== 2. Index 160000 entries matching forensic_sandbox or testcontainers ===")
stage_out = subprocess.check_output(["git", "ls-files", "--stage"], text=True, encoding="utf-8")
for line in stage_out.splitlines():
    if line.startswith("160000 "):
        parts = line.split(None, 3)
        if len(parts) == 4:
            sha, p = parts[1], parts[3]
            if "forensic_sandbox" in p or "testcontainers" in p:
                print(f"  {p} -> {sha}")

print("\n=== 3. Local git config submodule sections ===")
res = subprocess.run(["git", "config", "--get-regexp", "submodule\\..*"], capture_output=True, text=True, encoding="utf-8")
for line in res.stdout.splitlines():
    if "forensic_sandbox" in line or "testcontainers" in line:
        print(f"  {line}")

print("\n=== 4. .git/modules check ===")
modules_dir = pathlib.Path(".git/modules")
if modules_dir.exists():
    for sub in modules_dir.iterdir():
        if "forensic_sandbox" in sub.name or "testcontainers" in sub.name:
            print(f"  Found in .git/modules: {sub}")

print("\n=== 5. Local directory check for forensic_sandbox ===")
fs_path = pathlib.Path("forensic_sandbox")
print(f"  forensic_sandbox exists: {fs_path.exists()}, is_dir: {fs_path.is_dir()}, has_dot_git: {(fs_path / '.git').exists() if fs_path.exists() else False}")
