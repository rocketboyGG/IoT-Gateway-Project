from cryptoauthlib import atcab_init, cfg_ateccx08a_i2c_default, atcab_read_serial_number, atcab_release
import binascii

# 1. Opsætning til I2C på Raspberry Pi (Bus 1, Adresse 0x60)
cfg = cfg_ateccx08a_i2c_default()
cfg.cfg.atcai2c.bus = 1
cfg.cfg.atcai2c.address = 0xC0 # Bemærk: Biblioteket bruger ofte 8-bit adresser (0x60 << 1 = 0xC0)

try:
    # 2. Initialiser forbindelsen
    status = atcab_init(cfg)
    if status != 0:
        print(f"Kunne ikke forbinde til chippen. Status kode: {status}")
    else:
        # 3. Læs serienummer (9 bytes)
        sn = bytearray(9)
        atcab_read_serial_number(sn)
        print(f"Succes! Chippens serienummer er: {binascii.hexlify(sn).decode()}")
        
finally:
    # Husk altid at frigive chippen
    atcab_release()
