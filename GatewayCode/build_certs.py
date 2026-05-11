# build_certs.py
import subprocess
import hashlib
from datetime import datetime, timezone, timedelta
import os
from cryptography import x509
from cryptography.x509.oid import NameOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, utils
from cryptography.hazmat.backends import default_backend
from cryptography.x509 import random_serial_number

def chip_sign(slot, digest_bytes):
    result = subprocess.run(
        ["sudo", "./chip_sign_helper", str(slot), digest_bytes.hex()],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        raise Exception(f"Chip sign failed: {result.stderr}")
    return bytes.fromhex(result.stdout.strip())


def raw_to_der_sig(raw64):
    """Convert 64-byte raw r||s to DER ECDSA signature"""
    r = int.from_bytes(raw64[:32], 'big')
    s = int.from_bytes(raw64[32:], 'big')

    def encode_int(n):
        """DER encode integer — must be positive so prepend 0x00 if high bit set"""
        b = n.to_bytes((n.bit_length() + 7) // 8, 'big')
        if b[0] & 0x80:
            b = b'\x00' + b
        return b'\x02' + encode_length(len(b)) + b

    r_enc = encode_int(r)
    s_enc = encode_int(s)
    seq = r_enc + s_enc
    return b'\x30' + encode_length(len(seq)) + seq

def load_pubkey(pem_file):
    with open(pem_file, "rb") as f:
        return serialization.load_pem_public_key(f.read())

def encode_length(length):
    """DER encode a length field"""
    if length < 0x80:
        return bytes([length])
    elif length < 0x100:
        return bytes([0x81, length])
    else:
        return bytes([0x82, (length >> 8) & 0xFF, length & 0xFF])

def der_sequence(content):
    """Wrap content in DER SEQUENCE"""
    return b'\x30' + encode_length(len(content)) + content

def build_tbs_cert(subject_cn, issuer_cn, pubkey, serial,
                   not_before, not_after, is_ca):

    dummy_key = ec.generate_private_key(ec.SECP256R1())

    subject = x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, subject_cn)
    ])
    issuer_name = x509.Name([
        x509.NameAttribute(NameOID.COMMON_NAME, issuer_cn)
    ])

    builder = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer_name)
        .public_key(pubkey)
        .serial_number(serial)
        .not_valid_before(not_before)   # v42+ naming
        .not_valid_after(not_after)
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
            x509.SubjectKeyIdentifier.from_public_key(pubkey),
            critical=False
        )
    )
    dummy_cert = builder.sign(dummy_key, hashes.SHA256())
    dummy_der = dummy_cert.public_bytes(serialization.Encoding.DER)
    tbs = dummy_cert.tbs_certificate_bytes
    return tbs, dummy_der, dummy_cert

def replace_signature_in_cert(dummy_der, tbs_bytes, chip_slot):
    """Replace dummy signature with chip signature"""

    # Hash the TBS
    digest = hashlib.sha256(tbs_bytes).digest()
    print(f"  TBS digest: {digest.hex()[:32]}...")

    # Sign with chip
    raw_sig = chip_sign(chip_slot, digest)
    print(f"  Chip signature: {raw_sig.hex()[:32]}...")

    # Convert raw r||s to DER ECDSA signature
    der_sig = raw_to_der_sig(raw_sig)

    # AlgorithmID for ecdsa-with-SHA256
    alg_id = bytes.fromhex("300a06082a8648ce3d040302")

    # BIT STRING: tag 0x03, length, 0x00 (no unused bits), DER signature
    # The 0x00 byte indicates zero unused bits in the bit string
    inner = b'\x00' + der_sig
    sig_bitstring = b'\x03' + encode_length(len(inner)) + inner

    # Assemble: SEQUENCE { TBS, AlgorithmID, BIT STRING }
    cert_content = tbs_bytes + alg_id + sig_bitstring
    cert_der = der_sequence(cert_content)

    return cert_der

def der_to_pem(der_bytes, label="CERTIFICATE"):
    import base64
    b64 = base64.encodebytes(der_bytes).decode()
    return f"-----BEGIN {label}-----\n{b64}-----END {label}-----\n"

def build_ca_cert(subject_slot, pubkey_file, cn, out_file,
                  is_ca=True, issuer_cn=None, signing_slot=None):
    pubkey = load_pubkey(pubkey_file)

    if issuer_cn is None:
        issuer_cn = cn

    # If no signing slot specified use subject's own slot (self-signed)
    if signing_slot is None:
        signing_slot = subject_slot

    now = datetime.now(timezone.utc) 
    serial = random_serial_number()

    tbs_bytes, dummy_der, dummy_cert = build_tbs_cert(
        subject_cn=cn,
        issuer_cn=issuer_cn,
        pubkey=pubkey,
        serial=serial,
        not_before=now,
        not_after=now + timedelta(days=3650),
        is_ca=is_ca
    )

    # Sign with the ISSUER's slot, not the subject's slot
    print(f"  Signing with chip slot {signing_slot} ({issuer_cn})...")
    cert_der = replace_signature_in_cert(dummy_der, tbs_bytes, signing_slot)

    cert_pem = der_to_pem(cert_der)
    with open(out_file, "w") as f:
        f.write(cert_pem)

    result = subprocess.run(
        ["openssl", "x509", "-in", out_file, "-text", "-noout"],
        capture_output=True, text=True
    )
    if result.returncode == 0:
        print(f"  OpenSSL verified OK")
    else:
        print(f"  OpenSSL error: {result.stderr}")

    print(f"  Written: {out_file}\n")

if __name__ == "__main__":
    print("Building certs using chip keys\n")

    # IoT CA — slot 1, self-signed (signing_slot = subject_slot = 1)
    print("1. IoT CA (slot 1):")
    build_ca_cert(
        subject_slot=1,
        pubkey_file="slot1_iot_ca_pub.pem",
        cn="IoT-CA",
        out_file="iot-ca.crt"
    )

    # Flask CA — slot 2, self-signed (signing_slot = subject_slot = 2)
    print("2. Flask CA (slot 2):")
    build_ca_cert(
        subject_slot=2,
        pubkey_file="slot2_flask_ca_pub.pem",
        cn="Flask-CA",
        out_file="flask-ca.crt"
    )

    # Pi server cert — slot 0 is the SUBJECT
    # but IoT CA (slot 1) is the SIGNER
    print("3. Pi server cert (slot 0, signed by IoT CA slot 1):")
    build_ca_cert(
        subject_slot=0,
        pubkey_file="slot0_pi_server_pub.pem",
        cn="192.168.4.1",
        out_file="server.crt",
        is_ca=False,
        issuer_cn="IoT-CA",
        signing_slot=1          # IoT CA signs the server cert
    )
