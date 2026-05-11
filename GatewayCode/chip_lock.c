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
        printf("Config zone already locked\n");
        atcab_release();
        return 0;
    }

    printf("WARNING: This will PERMANENTLY lock the config zone\n");
    printf("Slot 0: Pi server key\n");
    printf("Slot 1: IoT CA key\n");
    printf("Slot 2: Flask CA key\n");
    printf("\nType 'LOCK' to confirm: ");

    char input[10];
    scanf("%9s", input);

    if (strcmp(input, "LOCK") != 0) {
        printf("Aborted\n");
        atcab_release();
        return 0;
    }

    status = atcab_lock_config_zone();
    if (status == ATCA_SUCCESS) {
        printf("Config zone locked successfully!\n");

        // Verify
        atcab_is_locked(LOCK_ZONE_CONFIG, &config_locked);
        printf("Confirmed locked: %s\n", config_locked ? "YES" : "no");
        printf("\nNext step: run ./chip_genkeys\n");
    } else {
        printf("Lock failed: %d\n", status);
    }

    atcab_release();
    return 0;
}
