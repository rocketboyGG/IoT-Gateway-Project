#!/bin/bash

CA_CERT="/home/gateway/GatewayProject/crypt_keys/my_ca_cert.pem"
CA_KEY="/home/gateway/GatewayProject/crypt_keys/my_ca_key.pem"
OUTPUT_DIR="./new_devices"

if [ -z "$1" ]; then
    echo "Brug: $0 <enheds_navn>"
    exit 1
fi

DEVICE_NAME=$1
mkdir -p $OUTPUT_DIR

echo "--- Genererer certifikater for: $DEVICE_NAME ---"

# 1. Generer privat nøgle til ESP32
openssl genrsa -out "$OUTPUT_DIR/${DEVICE_NAME}_key.pem" 2048

# 2. Lav en Certificate Signing Request (CSR)
# Vi sætter Common Name (CN) til enhedens navn. 
# Mosquitto kan bruge dette som brugernavn (use_identity_as_username true).
openssl req -new -key "$OUTPUT_DIR/${DEVICE_NAME}_key.pem" \
    -out "$OUTPUT_DIR/${DEVICE_NAME}.csr" \
    -subj "/CN=$DEVICE_NAME"

# 3. Signér certifikatet med din Gateways CA
openssl x509 -req -in "$OUTPUT_DIR/${DEVICE_NAME}.csr" \
    -CA "$CA_CERT" -CAkey "$CA_KEY" \
    -CAcreateserial -out "$OUTPUT_DIR/${DEVICE_NAME}_cert.pem" \
    -days 365 -sha256

# 4. Ryd op (fjern CSR da den ikke skal bruges mere)
rm "$OUTPUT_DIR/${DEVICE_NAME}.csr"

# 5. Sæt rettigheder (kun læsbare for ejeren)
chmod 600 "$OUTPUT_DIR/${DEVICE_NAME}_key.pem"
chmod 644 "$OUTPUT_DIR/${DEVICE_NAME}_cert.pem"

echo "------------------------------------------------"
echo "Færdig! Filerne ligger i $OUTPUT_DIR/:"
echo "  - ${DEVICE_NAME}_key.pem  (Privat nøgle - hold den hemmelig)"
echo "  - ${DEVICE_NAME}_cert.pem (Signeret certifikat)"
echo "Husk også at kopiere din 'my_ca_cert.pem' til enheden.
