import subprocess
import pathlib

# 1. Run git submodule status --recursive
print("--- git submodule status --recursive ---")
res = subprocess.run(["git", "submodule", "status", "--recursive"], capture_output=True, text=True, encoding="utf-8")
print(res.stdout or res.stderr)

# 2. Check each 160000 path
print("\n--- Detailed path inspection ---")
stage_out = subprocess.check_output(["git", "ls-files", "--stage"], text=True, encoding="utf-8")
for line in stage_out.splitlines():
    if line.startswith("160000 "):
        parts = line.split(None, 3)
        if len(parts) == 4:
            sha, p = parts[1], parts[3]
            pth = pathlib.Path(p)
            print(f"{p} | index={sha[:12]} | exists={pth.exists()} | is_dir={pth.is_dir()} | has_dot_git={(pth / '.git').exists()}")
