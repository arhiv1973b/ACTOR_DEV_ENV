import subprocess
from collections import Counter

out = subprocess.check_output(["git", "status", "-s"], text=True, encoding="utf-8")
by_code = Counter()
by_top = Counter()
by_pair = Counter()

for line in out.splitlines():
    if len(line) < 4:
        continue
    code = line[:2]
    raw_path = line[3:].strip()
    path = raw_path.split(" -> ", 1)[-1]
    top = path.replace("\\", "/").split("/", 1)[0] if ("/" in path or "\\" in path) else "<root>"
    by_code[code] += 1
    by_top[top] += 1
    by_pair[(code, top)] += 1

print("By status code:", dict(by_code.most_common()))
print("By top dir:", dict(by_top.most_common(15)))
print("By (code, top_dir):", {f"{c}|{t}": n for (c, t), n in by_pair.most_common(20)})
