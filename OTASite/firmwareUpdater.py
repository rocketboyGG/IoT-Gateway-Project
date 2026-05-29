import subprocess
import json
import os
import hashlib

FIRMWARE_DIR = "/home/gateway/Firmware"
REPO_URL = "https://github.com/rocketboyGG/IoT-Device-Code"

def sync_repo():
    if not os.path.exists(f"{FIRMWARE_DIR}/.git"):
        subprocess.run(["git", "clone", REPO_URL, FIRMWARE_DIR], check=True)
    else:
        subprocess.run(["git", "-C", FIRMWARE_DIR, "pull"], check=True)

def build_manifest(device_id):
    device_path = f"{FIRMWARE_DIR}/devices/{device_id}"
    manifest = {"version": None, "files": []}

    version_file = f"{device_path}/version.txt"
    if os.path.exists(version_file):
        with open(version_file) as f:
            manifest["version"] = f.read().strip()

    for root, dirs, files in os.walk(device_path):
        for filename in files:
            if filename == "version.txt":
                continue
            full_path = os.path.join(root, filename)
            relative_path = os.path.relpath(full_path, device_path)
            manifest["files"].append({"path": relative_path})

    with open(f"{device_path}/manifest.json", "w") as f:
        json.dump(manifest, f, indent=2)

    return manifest

def sync_all():
    sync_repo()

    devices_path = f"{FIRMWARE_DIR}/devices"
    for device_id in os.listdir(devices_path):
        if os.path.isdir(f"{devices_path}/{device_id}"):
            manifest = build_manifest(device_id)
            print(f"{device_id} ready — version {manifest['version']}, {len(manifest['files'])} files")

sync_all()
