import subprocess
from pathlib import Path

# 1. Check core.autocrlf and core.eol
print("--- Git config check ---")
for key in ["core.autocrlf", "core.eol"]:
    res = subprocess.run(["git", "config", "--show-origin", "--get-all", key], capture_output=True, text=True, encoding="utf-8")
    print(f"{key}:")
    print(res.stdout.strip() or "  <not set>")

# 2. Normalize CRLF to LF in 05_CRYPTO_MANIFESTS
print("\n--- Normalizing bytes in 05_CRYPTO_MANIFESTS ---")
out = subprocess.check_output(
    ["git", "ls-files", "--eol", "--", "05_CRYPTO_MANIFESTS"],
    text=True,
    encoding="utf-8",
)

fixed = 0
for line in out.splitlines():
    if "w/crlf" not in line or "\t" not in line:
        continue
    rel_path = line.split("\t", 1)[1].strip()
    p = Path(rel_path)
    if not p.is_file():
        continue
    raw = p.read_bytes()
    normalized = raw.replace(b"\r\n", b"\n")
    if normalized != raw:
        p.write_bytes(normalized)
        fixed += 1

print(f"Normalized CRLF->LF files: {fixed}")

after = subprocess.check_output(
    ["git", "ls-files", "--eol", "--", "05_CRYPTO_MANIFESTS"],
    text=True,
    encoding="utf-8",
).splitlines()
rem = [l for l in after if "w/crlf" in l]
print(f"Total files: {len(after)}, remaining w/crlf: {len(rem)}")
for l in rem[:10]:
    print(" ", l)
