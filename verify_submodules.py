import subprocess
import configparser
import pathlib

# 1. Get 160000 entries from git ls-files --stage
stage_out = subprocess.check_output(["git", "ls-files", "--stage"], text=True, encoding="utf-8")
index_160000 = {}
for line in stage_out.splitlines():
    if line.startswith("160000 "):
        parts = line.split(None, 3)
        if len(parts) == 4:
            index_160000[parts[3]] = parts[1]

# 2. Parse .gitmodules
cfg = configparser.ConfigParser()
cfg.read(".gitmodules", encoding="utf-8")
gm_entries = []
for sec in cfg.sections():
    if sec.startswith("submodule "):
        name = sec.split('"', 1)[1].rsplit('"', 1)[0]
        gm_entries.append((name, cfg.get(sec, "path", fallback=""), cfg.get(sec, "url", fallback="")))

print(f"Index 160000 count: {len(index_160000)} | .gitmodules sections: {len(gm_entries)}")
gm_paths = {p for _, p, _ in gm_entries}

print("\n--- Index 160000 paths ---")
for p, sha in sorted(index_160000.items()):
    print(f"  {p} -> {sha} | in_.gitmodules={p in gm_paths}")

print("\n--- .gitmodules sections ---")
for name, p, url in gm_entries:
    print(f"  [{name}] path={p} | url={url} | in_index={p in index_160000}")
