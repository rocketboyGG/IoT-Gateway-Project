import board
import busio
from adafruit_atecc.adafruit_atecc import ATECC

i2c = busio.I2C(board.SCL, board.SDA, frequency=100000)

try:
    atecc = ATECC(i2c, address=0x60)
    sn = atecc.serial_number
    
    # If it's already a string, just print it. 
    # If it's bytes, convert it to hex.
    if isinstance(sn, str):
        full_sn = sn
    else:
        full_sn = "".join([f"{x:02X}" for x in sn])

    print("✅ ATECC608B is Online!")
    print(f"Chip Serial Number: {full_sn}")
    print(f"Config Locked: {atecc.locked}")

except Exception as e:
    print(f"❌ Connection error: {e}")
