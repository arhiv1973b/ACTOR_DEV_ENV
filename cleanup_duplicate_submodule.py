import subprocess
import configparser
import pathlib
import shutil

# 2. Remove duplicate submodule projects/testcontainers-cloud-nodejs-example from index and .gitmodules
print("--- Removing projects/testcontainers-cloud-nodejs-example from index ---")
subprocess.run(["git", "rm", "-f", "--cached", "projects/testcontainers-cloud-nodejs-example"], check=False)

print("--- Removing section from .gitmodules ---")
cfg = configparser.ConfigParser()
cfg.read(".gitmodules", encoding="utf-8")
sec_name = 'submodule "projects/testcontainers-cloud-nodejs-example"'
if cfg.has_section(sec_name):
    cfg.remove_section(sec_name)
    with open(".gitmodules", "w", encoding="utf-8") as f:
        cfg.write(f)
    print("Removed section from .gitmodules")
else:
    print("Section not found in .gitmodules")

# 3. Clean up .git/modules and working dir for duplicate
mod_path = pathlib.Path(".git/modules/projects/testcontainers-cloud-nodejs-example")
if mod_path.exists():
    shutil.rmtree(mod_path)
    print("Removed .git/modules/projects/testcontainers-cloud-nodejs-example")

work_path = pathlib.Path("projects/testcontainers-cloud-nodejs-example")
if work_path.exists():
    shutil.rmtree(work_path)
    print("Removed working directory projects/testcontainers-cloud-nodejs-example")

# 4. Check status
print("\n--- Git status ---")
subprocess.run(["git", "status", "-s", "--", ".gitmodules", "projects/testcontainers-cloud-nodejs-example", "testcontainers-cloud-nodejs-example"], check=False)
