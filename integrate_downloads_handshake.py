import os
import shutil
import json
import yaml

downloads_dir = r"H:\Загрузки"
target_dir = r"H:\ACTOR_DEV_ENV\MASTER_DOSSIER"
os.makedirs(target_dir, exist_ok=True)

files_to_copy = [
    "case_3_2917_2026_analysis.json",
    "case_3_2917_2026_analysis.yaml",
    "prosecution_inaction_and_medical_data_analysis.json",
    "prosecution_inaction_and_medical_data_analysis.yaml",
    "macheret_evidence_weights_tokens.json",
    "macheret_evidence_weights_tokens (1).json",
    "macheret_evidence_weights_tokens_1.json",
    "macheret_ai_routing_tokens.yaml",
    "macheret_ai_routing_tokens (1).yaml",
    "macheret_ai_routing_tokens_1.yaml",
]

manifest = {}
for fname in files_to_copy:
    src = os.path.join(downloads_dir, fname)
    if os.path.exists(src):
        dst = os.path.join(target_dir, fname)
        shutil.copy2(src, dst)
        print(f"Copied {fname} to {target_dir}")
        manifest[fname] = {"status": "integrated", "path": dst}
    else:
        print(f"Warning: {fname} not found in {downloads_dir}")

manifest_path = os.path.join(target_dir, "handshake_downloads_manifest.json")
with open(manifest_path, "w", encoding="utf-8") as f:
    json.dump(manifest, f, indent=2, ensure_ascii=False)

print(f"Handshake manifest written to {manifest_path}")
