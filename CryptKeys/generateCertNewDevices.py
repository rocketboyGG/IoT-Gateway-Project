import argparse
import json
import subprocess
from datetime import datetime
from pathlib import Path
import re
import shutil

ESP_PORT   = "/dev/ttyUSB0"
CERT_DAYS  = 365
CERT_DIR   = Path("./certs")
CONFIG_DIR = Path("./configs")
CODE_DIR = Path("./IoTCode")
CA_CERT = "/etc/cryptoauthlib/iot_ca.crt"

HOSTAPD_CONF      = Path("/etc/hostapd/hostapd.conf")
ALLOWED_MACS      = Path("/etc/hostapd/allowed_macs")
DNSMASQ_CONF      = Path("/etc/dnsmasq.conf")
DHCP_BASE         = "192.168.4."
DHCP_START        = 10

def run(cmd, check=True, capture=False):
    result = subprocess.run(
        cmd,
        check=check,
        capture_output=capture,
        text=True
    )
    return result

def mpremote(args):
    try:
        run([
            "/home/gateway/GatewayProject/GatewayCode/.venv/bin/mpremote",
            "connect", ESP_PORT,
            "resume", 
            "+"
        ] + args)
    except subprocess.CalledProcessError as e:
        print(f"mpremote failed: {e}")


def interrupt_esp32():
    try:
        run([
            "/home/gateway/GatewayProject/GatewayCode/.venv/bin/mpremote",
            "connect", ESP_PORT,
            "resume", 
            "+",
            "exec", "pass" 
        ])
    except subprocess.CalledProcessError as e:
        print(f"Interrupt failed: {e}")

def check_esp32():
    print(f"Checking ESP32 on {ESP_PORT}")
    if not Path(ESP_PORT).exists():
        print(f"ESP32 not found on {ESP_PORT} — check USB connection")
        return False
    print(f"ESP32 found on {ESP_PORT}")
    return True

def get_next_ip():
    if not DNSMASQ_CONF.exists():
        return f"{DHCP_BASE}{DHCP_START}"
    content = DNSMASQ_CONF.read_text()
    existing = re.findall(
        rf"^dhcp-host=[\da-f:]+,\S+,{re.escape(DHCP_BASE)}(\d+)",
        content,
        re.MULTILINE
    )
    used     = [int(x) for x in existing if int(x) >= DHCP_START]
    next_ip  = max(used) + 1 if used else DHCP_START
    if next_ip > 254:
        return None
    return f"{DHCP_BASE}{next_ip}"

def get_esp32_mac():
    result = subprocess.run(
        ["/home/gateway/GatewayProject/GatewayCode/.venv/bin/mpremote", "connect", ESP_PORT, "exec",
         "import network, ubinascii\n"
         "w = network.WLAN(network.STA_IF)\n"
         "w.active(True)\n"
         "print(ubinascii.hexlify(w.config('mac'), b':').decode())"],
        capture_output=True,
        text=True
    )
    mac = result.stdout.strip().lower()
    print(f"Reading MAC addr of ESP32: {mac}")
    return mac

def register_static_dhcp(device_id, mac, ip):
    content = DNSMASQ_CONF.read_text() if DNSMASQ_CONF.exists() else ""
    if device_id in content:
        print(f"{ip} already has static dhcp entry — skipping")
        return

    with open(DNSMASQ_CONF, "a") as f:
        f.write(f"dhcp-host={mac},{device_id},{ip}\n")

    print(f"Static lease: {device_id} → {ip}")

def register_mac_hostapd(mac, device_id):
    content = ALLOWED_MACS.read_text() if ALLOWED_MACS.exists() else ""
    if mac in content:
        print(f"{mac} already in allowlist — skipping")
        return
    with open(ALLOWED_MACS, "a") as f:
        f.write(f"{mac}  # {device_id} added {datetime.now().date()}\n")
    print(f"Added {mac} to {ALLOWED_MACS}")

def register_static_arp(mac, static_ip):
    run(["arp", "-s", static_ip, mac], check=False)
    ethers_file = Path("/etc/ethers")
    content     = ethers_file.read_text() if ethers_file.exists() else ""
    if mac not in content:
        with open(ethers_file, "a") as f:
            f.write(f"{mac} {static_ip}\n")
    print(f"Static ARP: {static_ip} → {mac}")

def expiry_to_tuple(expiry_str):
    dt = datetime.strptime(expiry_str.strip(), "%b %d %H:%M:%S %Y %Z")
    return (dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second)

def generate_certs(device_id):
    print(f"Generating certs for {device_id}")

    device_cert_dir = CERT_DIR / device_id
    device_cert_dir.mkdir(parents=True, exist_ok=True)

    key_file = device_cert_dir / "client.key"
    csr_file = device_cert_dir / "client.csr"
    crt_file = device_cert_dir / "client.crt"

    # Generate key
    run(["openssl", "ecparam", 
         "-name", "prime256v1",
         "-genkey", "-noout",
         "-out", key_file
    ],capture=True)

    # Generate CSR
    run(["openssl", "req", "-new",
         "-key", str(key_file),
         "-out", str(csr_file),
         "-subj", f"/CN={device_id}"],
        capture=True)

    """
    # Sign cert (first iteration of signing with CA NOT ON CHIP)
    run(["openssl", "x509", "-req",
         "-in",          str(csr_file),
         "-CA",          str(CERT_DIR / CA_CERT),
         "-CAkey",       str(CERT_DIR/ CA_KEY),
         "-CAcreateserial",
         "-out",         str(crt_file),
         "-days",        str(CERT_DAYS),"-sha256"],
        capture=True)
    """
    try:
        result = run([
            "sudo", "openssl", "x509", "-req",
            "-in",          str(csr_file),
            "-CA",          CA_CERT,
            "-CAkey",       "pkcs11:model=ATECC608B;token=00ABC;object=iot_ca;type=private",
            "-CAkeyform",   "engine",
            "-engine",      "pkcs11",
            "-CAcreateserial",
            "-out",         str(crt_file),
            "-days",        str(CERT_DAYS),
            "-sha256"
        ],
            capture=True,
        )
        print("RESULT: ", result.stdout)
    except subprocess.CalledProcessError as e:
        print("=== STDOUT ===")
        print(e.stdout)
        print("=== STDERR ===")
        print(e.stderr)   # ← actual OpenSSL error will be here
        raise

    # Get expiry date
    result = run(
        ["openssl", "x509", "-enddate", "-noout", "-in", str(crt_file)],
        capture=True
    )
    expiry_output = result.stdout.strip().replace("notAfter=", "")
    expiry = expiry_to_tuple(expiry_output)
    print(f"Certs generated — expires: {expiry}")

    return expiry

def generate_config(device_id, expiry):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    config_file = CONFIG_DIR / f"{device_id}.json"

    config = {
        "device_id":     device_id,
        "wifi_ssid":     "MyPiAP",
        "wifi_password": "YourPassword123",
        "broker_ip":     "192.168.4.1",
        "cert_expiry":   expiry,
        "deployed_at":   datetime.now().isoformat()
    }

    with open(config_file, "w") as f:
        json.dump(config, f, indent=4)
    print(json.dumps(config, indent=4))

    return config_file

def transfer_files(device_id, config_file):
    print(f"Transferring files to {device_id}")

    device_cert_dir = CERT_DIR / device_id

    files = [
        (CA_CERT,           "ca.crt"),
        (device_cert_dir / "client.crt", "client.crt"),
        (device_cert_dir / "client.csr", "client.csr"),
        (device_cert_dir / "client.key", "client.key"),
        (config_file,   "config.json"),
        (CODE_DIR / "main.py", "main.py"),
        (CODE_DIR / "boot.py", "boot.py"),
        (CODE_DIR / "mqtt.py", "lib/mqtt.py"),
        (CODE_DIR / "firmware_updater.py", "lib/firmware_updater.py")
    ]

    cmd = [
        "/home/gateway/GatewayProject/GatewayCode/.venv/bin/mpremote",
        "connect", ESP_PORT,
        "resume", 
        "+",
    ]

    for src, dst in files:
        print(f"  Copying {src} → :{dst}")
        cmd += ["fs", "cp", str(src), f":{dst}", "+"]

    try:
        run(cmd)
    except subprocess.CalledProcessError as e:
        print(f"Transfer failed: {e}")

def remove_certs_and_config(device_id):
    print(f"Removing certs and config of: {device_id}")
    device_cert_dir = CERT_DIR / device_id
    if device_cert_dir.exists():
        shutil.rmtree(device_cert_dir)
    config_file = CONFIG_DIR / f"{device_id}.json"
    config_file.unlink(missing_ok=True)

def reload_services():
    print("Reloading network services")
    result = subprocess.run(
        ["sudo", "systemctl", "restart", "hostapd"],
        capture_output=True, text=True
    )
    result = subprocess.run(
        ["sudo", "systemctl", "restart", "dnsmasq"],
        capture_output=True, text=True
    )
    print("Services reloaded")

def reset_esp32():
    print("Resetting ESP32")
    mpremote(["reset"])

parser = argparse.ArgumentParser(description="Deploy certs and config to ESP32")
parser.add_argument("device_id")
args = parser.parse_args()

device_connected = check_esp32()
if device_connected:
    interrupt_esp32()
    mac = get_esp32_mac()
    print(f"Device connected: {mac}")
    static_ip = get_next_ip()
    if static_ip:
        register_mac_hostapd(mac, args.device_id)
        register_static_dhcp(args.device_id, mac, static_ip)
        register_static_arp(mac, static_ip)
        reload_services()

        expiry = generate_certs(args.device_id)
        config_file  = generate_config(args.device_id, expiry)
        transfer_files(args.device_id, config_file)
        remove_certs_and_config(args.device_id)
        reset_esp32()
    else:
        print("ERROR: No more IP's. Need to extend the range")
