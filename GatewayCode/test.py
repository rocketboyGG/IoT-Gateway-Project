import board
import busio
from adafruit_atecc.adafruit_atecc import ATECC
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

i2c = busio.I2C(board.SCL, board.SDA)
atecc = ATECC(i2c)

print(f"Config Locked: {atecc.locked}")

public_key_buffer = bytearray(64)

# 2. Call the function
# key = public_key_buffer
# slot_num = 0
# private_key = False (because we want to EXPORT the public key)
atecc.gen_key(public_key_buffer, 0, False)

# 1. This is the 64-byte raw public key you got from atecc.gen_key(0)
# (Assuming 'public_key' is the bytes object returned by the chip)
raw_pub_key = public_key_buffer 

# 2. Add the '0x04' prefix 
# This is a standard marker that tells crypto libraries: "This is an uncompressed point"
full_key_bytes = b'\x04' + raw_pub_key

# 3. Load the bytes into an Elliptic Curve object (NIST P-256 / secp256r1)
public_key_obj = ec.EllipticCurvePublicNumbers.from_encoded_point(
    ec.SECP256R1(), 
    full_key_bytes
).public_key()

# 4. Serialize to PEM format
pem_data = public_key_obj.public_bytes(
    encoding=serialization.Encoding.PEM,
    format=serialization.PublicFormat.SubjectPublicKeyInfo
)

# 5. Save it to a file
with open("gateway_public_key.pem", "wb") as f:
    f.write(pem_data)

print("Success! 'gateway_public_key.pem' created.")
