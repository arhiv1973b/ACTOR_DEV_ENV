import subprocess
import configparser
import pathlib

stage_lines = subprocess.check_output(['git', 'ls-files', '--stage']).decode('utf-8').splitlines()
submodules = []
for line in stage_lines:
    if line.startswith('160000'):
        parts = line.split(None, 3)
        if len(parts) >= 4:
            sha = parts[1]
            path = parts[3]
            submodules.append((sha, path))

gm_paths = {}
if pathlib.Path('.gitmodules').exists():
    gm_config = configparser.ConfigParser()
    gm_config.read('.gitmodules')
    for section in gm_config.sections():
        if section.startswith('submodule '):
            name = section.split('"', 1)[1].rsplit('"', 1)[0]
            path = gm_config.get(section, 'path', fallback='')
            url = gm_config.get(section, 'url', fallback='')
            gm_paths[path] = {'name': name, 'url': url}

print(f"Found {len(submodules)} index 160000 entries and {len(gm_paths)} .gitmodules paths.\n")

for sha, path in submodules:
    gm = gm_paths.get(path)
    in_gm = bool(gm)
    name = gm['name'] if gm else '<missing>'
    url = gm['url'] if gm else '<none>'
    
    status_res = subprocess.run(['git', 'submodule', 'status', '--', path], capture_output=True, text=True)
    status_line = status_res.stdout.strip() or status_res.stderr.strip()
    
    print(f"Path: {path}")
    print(f"  Index SHA: {sha}")
    print(f"  In .gitmodules: {in_gm} ({name})")
    print(f"  URL: {url}")
    print(f"  Status: {status_line}")
    print("-" * 60)
