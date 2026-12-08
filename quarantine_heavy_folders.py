import os
import shutil

root_env = r"H:\ACTOR_DEV_ENV"
quarantine_dir = r"H:\ACTOR_STORAGE_QUARANTINE"
os.makedirs(quarantine_dir, exist_ok=True)

heavy_folders = [
    "evidence-vault",
    "apostille-mirror",
    ".venv",
    ".venv_test",
    "Apostilles",
    "📦 ARCHIVE",
    "recovered_evidence",
    "forensic_sandbox",
    "actor-repos",
    "apostille-archive-english",
    "MASTER_DOSSIER",
    "🏛️ EVIDENCE",
    "downloaded_apostilles",
    "actual",
]

for folder in heavy_folders:
    src = os.path.join(root_env, folder)
    if os.path.exists(src):
        dst = os.path.join(quarantine_dir, folder)
        if os.path.exists(dst):
            shutil.rmtree(dst)
        shutil.move(src, dst)
        print(f"Quarantined: {folder} -> {dst}")

print("Quarantine complete. Active dev workspace is now light and clean.")
