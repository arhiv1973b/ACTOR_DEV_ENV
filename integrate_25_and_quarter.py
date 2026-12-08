import os
import shutil
import json

downloads_dir = r"H:\Загрузки"
target_dir = r"H:\ACTOR_DEV_ENV\MASTER_DOSSIER"
os.makedirs(target_dir, exist_ok=True)

files = [
    "25 и четверть _13.jpg",
    "25 и четверть _12.jpg",
    "25 и четверть _11.jpg",
    "25 и четверть _10.jpg",
    "25 и четверть _9.jpg",
    "25 и четверть _8.jpg",
    "25 и четверть _7.jpg",
    "25 и четверть _6.jpg",
    "25 и четверть _5.jpg",
    "25 и четверть _4.jpg",
    "25 и четверть _3.jpg",
    "25 и четверть _2.jpg",
    "25 и четверть _1.jpg",
    "25 и четверть .jpg",
]

manifest_path = os.path.join(target_dir, "handshake_downloads_manifest.json")
manifest = {}
if os.path.exists(manifest_path):
    with open(manifest_path, "r", encoding="utf-8") as f:
        try:
            manifest = json.load(f)
        except:
            pass

for fname in files:
    src = os.path.join(downloads_dir, fname)
    if os.path.exists(src):
        dst = os.path.join(target_dir, fname)
        shutil.copy2(src, dst)
        print(f"Copied {fname} to {target_dir}")
        manifest[fname] = {"status": "integrated_image", "path": dst}
    else:
        print(f"Warning: {fname} not found")

with open(manifest_path, "w", encoding="utf-8") as f:
    json.dump(manifest, f, indent=2, ensure_ascii=False)

print("25 and quarter images successfully handshaked.")
