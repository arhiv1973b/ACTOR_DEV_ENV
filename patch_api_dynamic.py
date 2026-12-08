import os

api_dir = r"H:\ACTOR_DEV_ENV\app\api"
for root, dirs, files in os.walk(api_dir):
    for file in files:
        if file.endswith("route.ts"):
            fp = os.path.join(root, file)
            with open(fp, "r", encoding="utf-8") as f:
                content = f.read()
            if "force-dynamic" not in content:
                new_content = "export const dynamic = 'force-dynamic';\n" + content
                with open(fp, "w", encoding="utf-8") as f:
                    f.write(new_content)
                print(f"Patched {fp}")

print("API dynamic routing patch complete.")
