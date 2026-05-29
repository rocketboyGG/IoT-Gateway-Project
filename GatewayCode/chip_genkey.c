// chip_genkeys.c
#include <stdio.h>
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

    // Safety checks
    bool config_locked, data_locked;
    atcab_is_locked(LOCK_ZONE_CONFIG, &config_locked);
    atcab_is_locked(LOCK_ZONE_DATA, &data_locked);

    if (!config_locked) {
        printf("ERROR: Config zone not locked — lock first\n");
        atcab_release();
        return 1;
    }
    if (data_locked) {
        printf("ERROR: Data zone already locked — keys already generated\n");
        atcab_release();
        return 1;
    }

    printf("Generating ECC P256 keys...\n\n");

    const char* slot_names[] = {
        "Pi server key",
        "IoT CA key",
        "Flask CA key"
    };

    // Generate keys in slots 0, 1, 2
    for (int slot = 0; slot < 3; slot++) {
        uint8_t public_key[64];
        status = atcab_genkey(slot, public_key);

        if (status != ATCA_SUCCESS) {
            printf("Slot %d (%s) genkey failed: %d\n",
                slot, slot_names[slot], status);
            atcab_release();
            return 1;
        }

        printf("Slot %d — %s\n", slot, slot_names[slot]);
        printf("  Public X: ");
        for (int i = 0; i < 32; i++) printf("%02x", public_key[i]);
        printf("\n");
        printf("  Public Y: ");
        for (int i = 32; i < 64; i++) printf("%02x", public_key[i]);
        printf("\n\n");

        // Save public key to file for use with openssl
        char filename[32];
        snprintf(filename, sizeof(filename), "slot%d_pubkey.bin", slot);
        FILE *f = fopen(filename, "wb");
        if (f) {
            fwrite(public_key, 1, 64, f);
            fclose(f);
            printf("  Saved to %s\n\n", filename);
        }
    }

    printf("All keys generated successfully!\n");
    printf("\nNext steps:\n");
    printf("  1. Convert public keys to PEM format\n");
    printf("  2. Build CA certs from public keys\n");
    printf("  3. Lock data zone with ./chip_lock_data\n");

    atcab_release();
    return 0;
}
