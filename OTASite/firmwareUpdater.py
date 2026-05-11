import requests
import hashlib
import json
import os

FIRMWARE_DIR = "/home/gateway/Firmware"
GITHUB_API = f"https://api.github.com/repos/rocketboyGG/IoT-Device-Code/contents/devices"
GITHUB_RAW = f"https://raw.githubusercontent.com/rocketboyGG/IoT-Device-Code/main/devices"

def fetch_file_list(device_id):
    r = requests.get(f"{GITHUB_API}/{device_id}")
    r.raise_for_status()
    files = []
    _walk_tree(r.json(), device_id, "", files)
    return files

def _walk_tree(items, device_id, prefix, files):
    for item in items:
        if item["type"] == "file":
            # Store relative path e.g. "lib/mqtt_client.py"
            relative_path = f"{prefix}{item['name']}" if prefix else item["name"]
            files.append(relative_path)
        elif item["type"] == "dir":
            # Recurse into subdirectory
            subdir = f"{prefix}{item['name']}/" if prefix else f"{item['name']}/"
            r = requests.get(
                f"{GITHUB_API}/{device_id}/{prefix}{item['name']}"
            )
            r.raise_for_status()
            _walk_tree(r.json(), device_id, subdir, files)

def fetch_file(device_id, relative_path):
    url = f"{GITHUB_RAW}/{device_id}/{relative_path}"
    r = requests.get(url)
    r.raise_for_status()
    return r.content

def cache_file(device_id, relative_path, content):
    full_path = f"{FIRMWARE_DIR}/{device_id}/{relative_path}"
    os.makedirs(os.path.dirname(full_path), exist_ok=True)
    
    with open(full_path, "wb") as f:
        f.write(content)

def get_cached_version(device_id):
    try:
        with open(f"{FIRMWARE_DIR}/{device_id}/manifest.json") as f:
            return json.load(f)["version"]
    except:
        return "0.0.0"

def build_manifest(device_id, files_data):
    manifest = {"version": None, "files": []}

    for relative_path, content in files_data.items():
        if relative_path == "version.txt":
            manifest["version"] = content.decode().strip()
            continue

        manifest["files"].append({
            "path": relative_path
        })

    with open(f"{FIRMWARE_DIR}/{device_id}/manifest.json", "w") as f:
        json.dump(manifest, f, indent=2)
    print(f"[{device_id}] Manifest built with {len(manifest['files'])} files")

def sync_device(device_id):
    try:
        version_content = fetch_file(device_id, "version.txt")
        latest = version_content.decode().strip()
        cached = get_cached_version(device_id)

        if latest == cached:
            print(f"{device_id} Already up to date ({latest})")
            return

        print(f"{device_id} Update: {cached} → {latest}")

        all_files = fetch_file_list(device_id)
        files_data = {"version.txt": version_content}

        for relative_path in all_files:
            if relative_path == "version.txt":
                continue
            print(f"[{device_id}] Fetching {relative_path}...")
            content = fetch_file(device_id, relative_path)
            cache_file(device_id, relative_path, content)
            files_data[relative_path] = content

        build_manifest(device_id, files_data)

    except Exception as e:
        print(f"[{device_id}] Sync failed: {e}")

def sync_all():
    r = requests.get(GITHUB_API)
    r.raise_for_status()
    devices = [item["name"] for item in r.json() if item["type"] == "dir"]
    for device_id in devices:
        sync_device(device_id)

sync_all()
