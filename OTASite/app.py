import os
import re
import json
import ssl
import subprocess
import base64
import tempfile
from datetime import datetime
from flask import Flask, request, send_file, jsonify

app = Flask(__name__)

FIRMWARE_DIR = "/home/gateway/Firmware/devices"
CA_CERT = "/etc/cryptoauthlib/iot_ca.crt"
SERVER_CERT = "/home/gateway/GatewayProject/CryptKeys/certs/gateway_iot.crt"
SERVER_KEY = "/home/gateway/GatewayProject/CryptKeys/certs/gateway_iot.key"

@app.route("/ota/<device_id>/manifest")
def device_manifest(device_id):
    if not re.match(r'^[a-zA-Z0-9_-]+$', device_id):
        return jsonify({"error": "Invalid device ID"}), 400
    manifest_path = f"{FIRMWARE_DIR}/{device_id}/manifest.json"
    if not os.path.exists(manifest_path):
        return jsonify({"error": "No manifest found"}), 404

    with open(manifest_path) as f:
        return jsonify(json.load(f))

@app.route("/ota/<device_id>/file/<path:filename>")
def device_file(device_id, filename):
    if not re.match(r'^[a-zA-Z0-9_-]+$', device_id):
        return jsonify({"error": "Invalid device ID"}), 400
    filepath = f"{FIRMWARE_DIR}/{device_id}/{filename}"
    if not os.path.exists(filepath):
        return jsonify({"error": "File not found"}), 404

    return send_file(filepath, mimetype="text/plain")

@app.route("/cert/renew/<device_id>", methods=["POST"])
def update_cert(device_id):
    data = request.get_json()
    csr_b64 = data.get("csr")
    try:
        csr_data = base64.b64decode(csr_b64)
        with tempfile.NamedTemporaryFile(suffix=".csr", delete=False) as f:
            f.write(csr_data)
            csr_path = f.name

        cert_path = csr_path.replace(".csr", ".crt")

        try:
            result = run([
                "sudo", "openssl", "x509", "-req",
                "-in",          csr_path,
                "-CA",          CA_CERT,
                "-CAkey",       "pkcs11:model=ATECC608B;token=00ABC;object=iot_ca;type=private",
                "-CAkeyform",   "engine",
                "-engine",      "pkcs11",
                "-CAcreateserial",
                "-out",         cert_path,
                "-days",        "365",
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


        result = subprocess.run([
            "openssl", "x509", "-enddate", "-noout", "-in", cert_path
        ], capture_output=True, text=True)
        expiry = result.stdout.strip().replace("notAfter=", "")
        dt = datetime.strptime(expiry.strip(), "%b %d %H:%M:%S %Y %Z")
        expiry_list = [dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second]

        response = send_file(
            cert_path,
            mimetype="application/x-pem-file",
            as_attachment=True,
            download_name="client.crt"
        )
        response.headers["X-Cert-Expiry"] = ",".join(str(x) for x in expiry_list)

        os.unlink(csr_path)
        os.unlink(cert_path)
        return response

    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == "__main__":
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.verify_mode = ssl.CERT_REQUIRED
    ctx.load_verify_locations(CA_CERT)
    ctx.load_cert_chain(SERVER_CERT, SERVER_KEY)
    app.run(host="192.168.4.1", port=5001, ssl_context=ctx)
