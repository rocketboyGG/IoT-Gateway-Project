#include <stdio.h>
#include <string.h>
#include "cryptoauthlib.h"

int main() {
    ATCAIfaceCfg cfg = cfg_ateccx08a_i2c_default;
    cfg.atcai2c.address = 0xC0;
    cfg.atcai2c.bus = 1;

    atcab_init(&cfg);

    bool config_locked, data_locked;
    atcab_is_locked(LOCK_ZONE_CONFIG, &config_locked);
    atcab_is_locked(LOCK_ZONE_DATA, &data_locked);

    printf("Config locked: %s\n", config_locked ? "YES" : "no");
    printf("Data locked: %s\n", data_locked ? "YES" : "no");

    if (!config_locked) {
        printf("ERROR: Config must be locked first\n");
        atcab_release();
        return 1;
    }

    if (data_locked) {
        printf("Data zone already locked\n");
        atcab_release();
        return 0;
    }

    // Verify keys exist by reading public keys
    printf("\nVerifying keys exist in slots 0-2...\n");
    for (int slot = 0; slot < 3; slot++) {
        uint8_t pubkey[64];
        ATCA_STATUS status = atcab_get_pubkey(slot, pubkey);
        if (status != ATCA_SUCCESS) {
            printf("ERROR: Slot %d has no key — do NOT lock\n", slot);
            atcab_release();
            return 1;
        }
        printf("  Slot %d: key present (%02x%02x...)\n",
            slot, pubkey[0], pubkey[1]);
    }

    printf("\nWARNING: Locking data zone is PERMANENT\n");
    printf("Keys in slots 0-2 will be sealed forever\n");
    printf("Type 'LOCK' to confirm: ");

    char input[10];
    scanf("%9s", input);

    if (strcmp(input, "LOCK") != 0) {
        printf("Aborted\n");
        atcab_release();
        return 0;
    }

    ATCA_STATUS status = atcab_lock_data_zone();
    if (status == ATCA_SUCCESS) {
        printf("Data zone locked successfully!\n");

        atcab_is_locked(LOCK_ZONE_DATA, &data_locked);
        printf("Confirmed: %s\n", data_locked ? "YES — chip fully provisioned" : "no");
    } else {
        printf("Lock failed: %d\n", status);
    }

    atcab_release();
    return 0;
}
