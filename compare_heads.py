import subprocess
import pathlib

print("--- git submodule status --recursive ---")
res = subprocess.run(["git", "submodule", "status", "--recursive"], capture_output=True, text=True, encoding="utf-8")
print(res.stdout or res.stderr)

print("\n--- Submodule HEAD vs Index comparison ---")
stage_out = subprocess.check_output(["git", "ls-files", '--stage'], text=True, encoding="utf-8")
for line in stage_out.splitlines():
    if line.startswith("160000 "):
        parts = line.split(None, 3)
        if len(parts) == 4:
            idx_sha = parts[1]
            p = parts[3]
            pth = pathlib.Path(p)
            head_sha = "<no-git>"
            if (pth / ".git").exists():
                r = subprocess.run(["git", "-C", p, "rev-parse", "HEAD"], capture_output=True, text=True, encoding="utf-8")
                head_sha = r.stdout.strip() if r.returncode == 0 else f"err:{r.stderr.strip()}"
            
            # Compare first 12 chars or full hex
            match = head_sha.lower() == idx_sha.lower()
            print(f"{p:42} | idx={idx_sha[:12]} | head={head_sha[:12]} | match={match}")
