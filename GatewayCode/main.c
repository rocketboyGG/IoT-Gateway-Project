// chip_config.c
#include <stdio.h>
#include <string.h>
#include "cryptoauthlib.h"

int main() {
    ATCAIfaceCfg cfg = cfg_ateccx08a_i2c_default;
    cfg.atcai2c.address = 0xC0;
    cfg.atcai2c.bus = 1;

    ATCA_STATUS status = atcab_init(&cfg);
    if (status != ATCA_SUCCESS) {
        printf("Init failed: %d\n", status);
        return 1;
    }

    bool config_locked;
    atcab_is_locked(LOCK_ZONE_CONFIG, &config_locked);
    if (config_locked) {
        printf("ERROR: Already locked\n");
        atcab_release();
        return 1;
    }

    uint8_t writable[112] = {
	    // Byte 16: I2C address
	    0xC0, 0x00, 0x00, 0x00,
	    // Bytes 20-29: Slots 0-4 ECC private key (0x83 0x20)
	    0x83, 0x20,  // Slot 0 - Pi server key
	    0x83, 0x20,  // Slot 1 - IoT CA key
	    0x83, 0x20,  // Slot 2 - Flask CA key
	    0x83, 0x20,  // Slot 3 - spare
	    0x83, 0x20,  // Slot 4 - spare
	    // Bytes 30-51: Slots 5-15 data (0x0F 0x0F)
	    0x0F, 0x0F, 0x0F, 0x0F, 0x0F, 0x0F,
	    0x0F, 0x0F, 0x0F, 0x0F, 0x0F, 0x0F,
	    0x0F, 0x0F, 0x0F, 0x0F, 0x0F, 0x0F,
	    0x0F, 0x0F, 0x0F, 0x0F,
	    // Bytes 52-59: Counter 0
	    0xFF, 0xFF, 0xFF, 0xFF, 0x00, 0x00, 0x00, 0x00,
	    // Bytes 60-67: Counter 1
	    0xFF, 0xFF, 0xFF, 0xFF, 0x00, 0x00, 0x00, 0x00,
	    // Bytes 68-74
	    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
	    // Bytes 75-83: reserved
	    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
	    // Bytes 84-85: user extra — keep chip default
	    0x33, 0x00,
	    // Bytes 86-89: lock config — 0x5555 = unlocked state for 608B
	    0x55, 0x55, 0xFF, 0xFF,
	    // Bytes 90-95
	    0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
	    // Bytes 96-105: KeyConfig slots 0-4 ECC (0x33 0x00)
	    0x33, 0x00,  // Slot 0
	    0x33, 0x00,  // Slot 1
	    0x33, 0x00,  // Slot 2
	    0x33, 0x00,  // Slot 3
	    0x33, 0x00,  // Slot 4
	    // Bytes 106-127: KeyConfig slots 5-15 data (0x1C 0x00)
	    0x1C, 0x00, 0x1C, 0x00, 0x1C, 0x00,
	    0x1C, 0x00, 0x1C, 0x00, 0x1C, 0x00,
	    0x1C, 0x00, 0x1C, 0x00, 0x1C, 0x00,
	    0x1C, 0x00, 0x1C, 0x00,
	};


    printf("Writable size: %lu (must be 112)\n", sizeof(writable));

    // Write starting at byte offset 16, zone 0 (config)
    printf("Writing bytes 16-127...\n");
    status = atcab_write_bytes_zone(
        ATCA_ZONE_CONFIG,  // config zone
        0,                 // slot (not used for config)
        16,                // offset — start after read-only bytes
        writable,          // data
        112                // length
    );

    if (status != ATCA_SUCCESS) {
        printf("Write failed: %d\n", status);
        atcab_release();
        return 1;
    }
    printf("Write OK\n");

    // Read back full config
    uint8_t readback[128];
    memset(readback, 0, sizeof(readback));
    atcab_read_config_zone(readback);

    // Verify bytes 16-127
    int errors = 0;
    for (int i = 0; i < 112; i++) {
        if (readback[i + 16] != writable[i]) {
            printf("MISMATCH byte %d: wrote 0x%02x got 0x%02x\n",
                i + 16, writable[i], readback[i + 16]);
            errors++;
        }
    }

    if (errors == 0) {
        printf("\nVerification PASSED!\n");
        printf("\nSlot configs:\n");
        for (int slot = 0; slot < 5; slot++) {
            printf("  Slot %d: %02x %02x (want 83 20)\n",
                slot, readback[20+slot*2], readback[21+slot*2]);
        }
        printf("\nKey configs:\n");
        for (int slot = 0; slot < 5; slot++) {
            printf("  Slot %d: %02x %02x (want 33 00)\n",
                slot, readback[96+slot*2], readback[97+slot*2]);
        }
        printf("\nReady — run ./chip_lock\n");
    } else {
        printf("\n%d errors — DO NOT LOCK\n", errors);
    }

    atcab_release();
    return 0;
}
