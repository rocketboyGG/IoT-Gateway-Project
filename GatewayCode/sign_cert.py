# sign_cert.py
import subprocess
import hashlib
import datetime
import sys
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509 import random_serial_number
import datetime

def chip_sign(slot, digest_bytes):
    result = subprocess.run(
        ["sudo", "./chip_sign_helper", str(slot), digest_bytes.hex()],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        raise Exception(f"Chip sign failed: {result.stderr}")
    return bytes.fromhex(result.stdout.strip())

def encode_length(length):
    if length < 0x80:
        return bytes([length])
    elif length < 0x100:
        return bytes([0x81, length])
    else:
        return bytes([0x82, (length >> 8) & 0xFF, length & 0xFF])

def der_sequence(content):
    return b'\x30' + encode_length(len(content)) + content

def encode_int(n):
    b = n.to_bytes((n.bit_length() + 7) // 8, 'big')
    if b[0] & 0x80:
        b = b'\x00' + b
    return b'\x02' + encode_length(len(b)) + b

def raw_to_der_sig(raw64):
    r = int.from_bytes(raw64[:32], 'big')
    s = int.from_bytes(raw64[32:], 'big')
    r_enc = encode_int(r)
    s_enc = encode_int(s)
    seq = r_enc + s_enc
    return b'\x30' + encode_length(len(seq)) + seq

def der_to_pem(der_bytes, label="CERTIFICATE"):
    import base64
    b64 = base64.encodebytes(der_bytes).decode()
    return f"-----BEGIN {label}-----\n{b64}-----END {label}-----\n"

def sign_csr(csr_file, ca_cert_file, signing_slot, out_file,
             days=825, is_ca=False):
    """Sign a CSR with a chip key"""

    # Load CSR
    with open(csr_file, "rb") as f:
        csr = x509.load_pem_x509_csr(f.read())

    # Load CA cert to get issuer name
    with open(ca_cert_file, "rb") as f:
        ca_cert = x509.load_pem_x509_certificate(f.read())

    now = datetime.datetime.now(datetime.timezone.utc)

    # Build cert from CSR using dummy key then replace signature
    dummy_key = ec.generate_private_key(ec.SECP256R1())

    builder = (
        x509.CertificateBuilder()
        .subject_name(csr.subject)
        .issuer_name(ca_cert.subject)
        .public_key(csr.public_key())
        .serial_number(random_serial_number())
        .not_valid_before(now)
        .not_valid_after(now + datetime.timedelta(days=days))
        .add_extension(
            x509.BasicConstraints(ca=is_ca, path_length=None),
            critical=True
        )
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                key_cert_sign=is_ca,
                crl_sign=is_ca,
                content_commitment=False,
                key_encipherment=False,
                data_encipherment=False,
                key_agreement=False,
                encipher_only=False,
                decipher_only=False
            ),
            critical=True
        )
        .add_extension(
            x509.SubjectKeyIdentifier.from_public_key(csr.public_key()),
            critical=False
        )
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_public_key(
                ca_cert.public_key()
            ),
            critical=False
        )
    )

    # Copy any SANs from CSR if present
    try:
        san = csr.extensions.get_extension_for_class(x509.SubjectAlternativeName)
        builder = builder.add_extension(san.value, critical=False)
    except x509.ExtensionNotFound:
        pass

    # Sign with dummy key to get TBS
    dummy_cert = builder.sign(dummy_key, hashes.SHA256())
    tbs_bytes = dummy_cert.tbs_certificate_bytes

    # Hash TBS and sign with chip
    digest = hashlib.sha256(tbs_bytes).digest()
    print(f"Signing with chip slot {signing_slot}...")
    raw_sig = chip_sign(signing_slot, digest)
    der_sig = raw_to_der_sig(raw_sig)

    # Assemble final cert
    alg_id = bytes.fromhex("300a06082a8648ce3d040302")
    inner = b'\x00' + der_sig
    sig_bitstring = b'\x03' + encode_length(len(inner)) + inner
    cert_der = der_sequence(tbs_bytes + alg_id + sig_bitstring)

    # Write PEM
    with open(out_file, "w") as f:
        f.write(der_to_pem(cert_der))

    print(f"Written: {out_file}")

    # Verify
    result = subprocess.run(
        ["openssl", "verify", "-CAfile", ca_cert_file, out_file],
        capture_output=True, text=True
    )
    print(f"Verify: {result.stdout.strip()}")
    if result.returncode != 0:
        print(f"Error: {result.stderr}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: sign_cert.py <command>")
        print("Commands:")
        print("  iot <csr_file> <out_file>    — sign with IoT CA (slot 1)")
        print("  flask <csr_file> <out_file>  — sign with Flask CA (slot 2)")
        sys.exit(1)

    cmd = sys.argv[1]

    if cmd == "iot":
        sign_csr(
            csr_file=sys.argv[2],
            ca_cert_file="iot-ca.crt",
            signing_slot=1,
            out_file=sys.argv[3]
        )
    elif cmd == "flask":
        sign_csr(
            csr_file=sys.argv[2],
            ca_cert_file="flask-ca.crt",
            signing_slot=2,
            out_file=sys.argv[3]
        )
    else:
        print(f"Unknown command: {cmd}")
        sys.exit(1)
