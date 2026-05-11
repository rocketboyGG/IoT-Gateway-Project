#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "cryptoauthlib.h"

void hex_to_bytes(const char *hex, uint8_t *bytes, int len) {
    for (int i = 0; i < len; i++)
        sscanf(hex + 2*i, "%02hhx", &bytes[i]);
}

int main(int argc, char *argv[]) {
    if (argc != 3) {
        fprintf(stderr, "Usage: chip_sign_helper <slot> <digest_hex>\n");
        return 1;
    }

    int slot = atoi(argv[1]);
    const char *digest_hex = argv[2];

    if (strlen(digest_hex) != 64) {
        fprintf(stderr, "Digest must be 64 hex chars\n");
        return 1;
    }

    ATCAIfaceCfg cfg = cfg_ateccx08a_i2c_default;
    cfg.atcai2c.address = 0xC0;
    cfg.atcai2c.bus = 1;

    if (atcab_init(&cfg) != ATCA_SUCCESS) {
        fprintf(stderr, "Init failed\n");
        return 1;
    }

    uint8_t digest[32];
    hex_to_bytes(digest_hex, digest, 32);

    uint8_t signature[64];
    ATCA_STATUS status = atcab_sign(slot, digest, signature);
    if (status != ATCA_SUCCESS) {
        fprintf(stderr, "Sign failed: %d\n", status);
        atcab_release();
        return 1;
    }

    for (int i = 0; i < 64; i++) printf("%02x", signature[i]);
    printf("\n");

    atcab_release();
    return 0;
}
