// chip_pubkey_to_pem.c
#include <stdio.h>
#include <string.h>
#include "cryptoauthlib.h"

// ASN.1 header for P256 uncompressed public key
static const uint8_t ec_pubkey_asn1_header[] = {
    0x30, 0x59,  // SEQUENCE
    0x30, 0x13,  // SEQUENCE
    0x06, 0x07,  // OID ecPublicKey
    0x2a, 0x86, 0x48, 0xce, 0x3d, 0x02, 0x01,
    0x06, 0x08,  // OID prime256v1
    0x2a, 0x86, 0x48, 0xce, 0x3d, 0x03, 0x01, 0x07,
    0x03, 0x42, 0x00,  // BIT STRING
    0x04             // uncompressed point
};

void write_pubkey_pem(const char *filename, uint8_t *pubkey) {
    // Build DER: header + 04 + X + Y
    uint8_t der[91];
    memcpy(der, ec_pubkey_asn1_header, sizeof(ec_pubkey_asn1_header));
    memcpy(der + sizeof(ec_pubkey_asn1_header), pubkey, 64);

    // Base64 encode
    FILE *f = fopen(filename, "w");
    if (!f) {
        printf("Failed to open %s\n", filename);
        return;
    }

    fprintf(f, "-----BEGIN PUBLIC KEY-----\n");

    // Simple base64 encoding
    const char b64[] =
        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    int len = sizeof(der);
    int line = 0;
    for (int i = 0; i < len; i += 3) {
        uint32_t val = der[i] << 16;
        if (i+1 < len) val |= der[i+1] << 8;
        if (i+2 < len) val |= der[i+2];

        fputc(b64[(val >> 18) & 0x3F], f);
        fputc(b64[(val >> 12) & 0x3F], f);
        fputc(i+1 < len ? b64[(val >> 6) & 0x3F] : '=', f);
        fputc(i+2 < len ? b64[val & 0x3F] : '=', f);

        line += 4;
        if (line >= 64) { fputc('\n', f); line = 0; }
    }
    if (line > 0) fputc('\n', f);
    fprintf(f, "-----END PUBLIC KEY-----\n");
    fclose(f);
    printf("Written: %s\n", filename);
}

int main() {
    ATCAIfaceCfg cfg = cfg_ateccx08a_i2c_default;
    cfg.atcai2c.address = 0xC0;
    cfg.atcai2c.bus = 1;

    atcab_init(&cfg);

    const char *names[] = {"pi_server", "iot_ca", "flask_ca"};

    for (int slot = 0; slot < 3; slot++) {
        uint8_t pubkey[64];
        ATCA_STATUS status = atcab_get_pubkey(slot, pubkey);
        if (status != ATCA_SUCCESS) {
            printf("Failed to get pubkey slot %d: %d\n", slot, status);
            continue;
        }

        char filename[64];
        snprintf(filename, sizeof(filename), "slot%d_%s_pub.pem",
            slot, names[slot]);
        write_pubkey_pem(filename, pubkey);
    }

    atcab_release();
    return 0;
}
