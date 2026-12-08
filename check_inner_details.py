import subprocess

paths = [
    "forensic_sandbox",
    "testcontainers-cloud-nodejs-example",
    "projects/testcontainers-cloud-nodejs-example",
]

for p in paths:
    st = subprocess.run(["git", "-C", p, "status", "--porcelain"], capture_output=True, text=True, encoding="utf-8")
    head = subprocess.run(["git", "-C", p, "rev-parse", "HEAD"], capture_output=True, text=True, encoding="utf-8")
    print(f"=== {p} ===")
    print("  rc_status:", st.returncode, "| dirty_lines:", len(st.stdout.splitlines()))
    if st.stdout.strip():
        for line in st.stdout.splitlines()[:10]:
            print("   ", line)
    print("  rc_head:", head.returncode, "| HEAD:", head.stdout.strip())
