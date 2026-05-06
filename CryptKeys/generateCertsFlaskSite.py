import argparse
import json
import subprocess
from pathlib import Path

CERT_DIR   = Path("./flaskCerts")
CA_CERT = "FLASK_CA_cert.crt"
CA_KEY = "FLASK_CA_key.pem"
CERT_DAYS = 365

def run(cmd, check=True, capture=False):
    result = subprocess.run(
        cmd,
        check=check,
        capture_output=capture,
        text=True
    )
    return result

def generate_certs(client_id):
    print(f"Creating FLASK certs for {client_id}")
    device_cert_dir = CERT_DIR / client_id
    device_cert_dir.mkdir(parents=True, exist_ok=True)

    key_file = device_cert_dir / "client.key"
    csr_file = device_cert_dir / "client.csr"
    crt_file = device_cert_dir / "client.crt"

    # Generate key
    run(["openssl", "genrsa", "-out", str(key_file), "2048"],
        capture=True)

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


parser = argparse.ArgumentParser(description="Deploy certs for Flask site")
parser.add_argument("client_id")
args = parser.parse_args()
generate_certs(args.client_id)
