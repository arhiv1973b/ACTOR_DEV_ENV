import subprocess

paths = [
    "forensic_sandbox",
    "testcontainers-cloud-nodejs-example",
    "projects/testcontainers-cloud-nodejs-example"
]

print("=== 1. Git status inside submodules ===")
for p in paths:
    print(f"--- {p} ---")
    res = subprocess.run(["git", "-C", p, "status", "-s"], capture_output=True, text=True, encoding="utf-8")
    print(res.stdout.strip() or "  <clean or error>")

print("\n=== 2. Git stage entries (160000) ===")
stage_out = subprocess.check_output(["git", "ls-files", "--stage"], text=True, encoding="utf-8")
for line in stage_out.splitlines():
    if any(p in line for p in paths):
        print(f"  {line}")

print("\n=== 3. .gitmodules entries for target paths ===")
res_gm = subprocess.run(["git", "config", "-f", ".gitmodules", "--get-regexp", "path|url"], capture_output=True, text=True, encoding="utf-8")
for line in res_gm.stdout.splitlines():
    if any(p in line for p in paths):
        print(f"  {line}")
