import paho.mqtt.client as mqtt
import ssl

# Indstillinger
BROKER_ADDR = "localhost"
PORT = 8883
TOPIC = "sensors/data"

CA_CERT = "/home/gateway/GatewayProject/crypt_keys/my_ca_cert.pem"
CLIENT_CERT = "/home/gateway/GatewayProject/crypt_keys/broker_signed.pem" # Eller et dedikeret 'gateway' cert
CLIENT_KEY = "/home/gateway/GatewayProject/crypt_keys/mock_private_key.pem"

THINGSBOARD_CERT = "/home/gateway/GatewayProject/crypt_keys/tb-cloud-root-ca.pem"
THINGSBOARD_HOST = "thingsboard.cloud"
ACCESS_TOKEN = "EP4f4WuTGJdDqf2wV13C"  # Hent fra ThingsBoard Device siden

def on_connect(client, userdata, flags, rc):
    if rc == 0:
        print("Forbundet til mTLS Broker!")
        client.subscribe(TOPIC)
    else:
        print(f"Forbindelse fejlede med kode {rc}")

def on_message(client, userdata, msg):
    print(f"Modtaget data på {msg.topic}: {msg.payload.decode()}")

# Konfigurer klienten
client = mqtt.Client()
client.on_connect = on_connect
client.on_message = on_message

tb_client = mqtt.Client()
tb_client.username_pw_set(ACCESS_TOKEN)
# Aktiver TLS for ThingsBoard
tb_client.tls_set(ca_certs="thingsboard_ca.pem", tls_version=ssl.PROTOCOL_TLSv1_2)

def connect_tb():
    try:
        tb_client.connect(THINGSBOARD_HOST, 8883, 60)
        tb_client.loop_start()
        print("Forbundet til ThingsBoard via TLS")
    except Exception as e:
        print(f"Kunne ikke forbinde til ThingsBoard: {e}")

# --- 2. LOKAL MODTAGELSE (MTLS) ---
def on_message_tb(client, userdata, msg):
    payload = msg.payload.decode()
    print(f"Modtaget fra ESP32: {payload}")
    # Videresend til ThingsBoard
    tb_client.publish("v1/devices/me/telemetry", payload)

local_client = mqtt.Client()
local_client.on_message = on_message_tb


# SSL Opsætning
client.tls_set(
    ca_certs=CA_CERT,
    certfile=CLIENT_CERT,
    keyfile=CLIENT_KEY,
    tls_version=ssl.PROTOCOL_TLSv1_2
)
# Deaktiver hostname tjek hvis du bruger 'localhost' eller IP
client.tls_insecure_set(True)

# Forbind
client.connect(BROKER_ADDR, PORT)
client.loop_forever()
