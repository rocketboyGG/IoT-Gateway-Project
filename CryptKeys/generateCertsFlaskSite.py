import argparse
import json
import subprocess
from pathlib import Path

CERT_DIR   = Path("./flaskCerts")
CA_CERT = "flask-ca.crt"
CA_KEY = "flask-ca.key"
CERT_DAYS = 365

def run(cmd, check=True, capture=False):
    result = subprocess.run(
        cmd,
        check=check,
        capture_output=capture,
        text=True
    )
    return result

def generate_certs(client_id, browser):
    print(f"Creating FLASK certs for {client_id}")
    device_cert_dir = CERT_DIR / client_id
    device_cert_dir.mkdir(parents=True, exist_ok=True)

    key_file = device_cert_dir / f"{client_id}.key"
    csr_file = device_cert_dir / f"{client_id}.csr"
    crt_file = device_cert_dir / f"{client_id}.crt"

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
         "-subj", f"/CN={client_id}"],
        capture=True)

    # Sign cert
    run(["openssl", "x509", "-req",
         "-in",          str(csr_file),
         "-CA",          str(CERT_DIR / CA_CERT),
         "-CAkey",       str(CERT_DIR/ CA_KEY),
         "-CAcreateserial",
         "-out",         str(crt_file),
         "-days",        str(CERT_DAYS),"-sha256"],
        capture=True)

    if browser == "yes":
        generate_browser_cert(client_id,device_cert_dir, str(key_file), str(crt_file), str(CERT_DIR / CA_CERT))


def generate_browser_cert(client_id, device_cert_dir, key, cert, ca_cert):
    p12_cert = device_cert_dir / f"{client_id}.p12"
    run(["openssl", "pkcs12", "-export", "-out", p12_cert,
         "-inkey", key,
         "-in", cert,
         "-certfile", ca_cert
    ],capture=True)

parser = argparse.ArgumentParser(description="Deploy certs for Flask site")
parser.add_argument("client_id")
parser.add_argument("browser")
args = parser.parse_args()
generate_certs(args.client_id, args.browser)

