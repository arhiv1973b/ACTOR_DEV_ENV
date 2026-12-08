import os
import shutil

api_dir = r"H:\ACTOR_DEV_ENV\app\api"
keep_dirs = ["auth", "telemetry"]

for item in os.listdir(api_dir):
    item_path = os.path.join(api_dir, item)
    if os.path.isdir(item_path) and item not in keep_dirs:
        shutil.rmtree(item_path)
        print(f"Removed redundant api directory: {item}")

print("API cleanup complete.")
