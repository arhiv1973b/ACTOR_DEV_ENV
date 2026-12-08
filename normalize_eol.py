import subprocess

print("--- Before checkout: EOL check for 05_CRYPTO_MANIFESTS ---")
res = subprocess.run(["git", "ls-files", "--eol", "--", "05_CRYPTO_MANIFESTS"], capture_output=True, text=True, encoding="utf-8")
lines = res.stdout.splitlines()
crlf_before = [l for l in lines if "w/crlf" in l]
print(f"Total files: {len(lines)}, w/crlf count: {len(crlf_before)}")

print("\n--- Running git checkout -- 05_CRYPTO_MANIFESTS ---")
subprocess.run(["git", "checkout", "--", "05_CRYPTO_MANIFESTS"], check=True)

print("\n--- After checkout: EOL check for 05_CRYPTO_MANIFESTS ---")
res2 = subprocess.run(["git", "ls-files", "--eol", "--", "05_CRYPTO_MANIFESTS"], capture_output=True, text=True, encoding="utf-8")
lines2 = res2.stdout.splitlines()
crlf_after = [l for l in lines2 if "w/crlf" in l]
print(f"Total files: {len(lines2)}, w/crlf count: {len(crlf_after)}")
if crlf_after:
    print("Sample remaining w/crlf:")
    for l in crlf_after[:10]:
        print(f"  {l}")
else:
    print("SUCCESS: No w/crlf remaining in 05_CRYPTO_MANIFESTS!")
