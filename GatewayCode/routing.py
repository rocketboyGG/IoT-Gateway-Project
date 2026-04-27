import paho.mqtt.client as mqtt
import ssl
from random import randint
from time import sleep
import json

# Indstillinger
BROKER_ADDR = "localhost"
PORT = 8883
TOPIC = "sensors/#"

CA_CERT = "/home/gateway/GatewayProject/crypt_keys/my_ca_cert.pem"
CLIENT_CERT = "/home/gateway/GatewayProject/crypt_keys/broker_signed.pem" # Eller et dedikeret 'gateway' cert
CLIENT_KEY = "/home/gateway/GatewayProject/crypt_keys/mock_private_key.pem"

THINGSBOARD_CERT = "/home/gateway/GatewayProject/crypt_keys/tb-cloud-root-ca.pem"
THINGSBOARD_HOST = "mqtt.thingsboard.cloud"
ACCESS_TOKEN = "EP4f4WuTGJdDqf2wV13C"  # Hent fra ThingsBoard Device siden

tb_client = mqtt.Client()
gateway_client = mqtt.Client()
tb_client.username_pw_set(ACCESS_TOKEN)
# Aktiver TLS for ThingsBoard
tb_client.tls_set(ca_certs="tb-cloud-root-ca.pem", tls_version=ssl.PROTOCOL_TLSv1_2)

# SSL Opsætning
gateway_client.tls_set(
    ca_certs=CA_CERT,
    certfile=CLIENT_CERT,
    keyfile=CLIENT_KEY,
    tls_version=ssl.PROTOCOL_TLSv1_2
)
# Deaktiver hostname tjek hvis du bruger 'localhost' eller IP
gateway_client.tls_insecure_set(True)


def on_connect(client, userdata, flags, rc):
    if rc == 0:
        print("Forbundet til mTLS Broker!")
        client.subscribe(TOPIC)
    else:
        print(f"Forbindelse fejlede med kode {rc}")

def connect_tb():
    try:
        tb_client.connect(THINGSBOARD_HOST, 8883, 60)
        tb_client.subscribe("v1/devices/me/rpc/request/+")
        tb_client.loop_start()
        print("Forbundet til ThingsBoard via TLS")
    except Exception as e:
        print(f"Kunne ikke forbinde til ThingsBoard: {e}")

def on_message(client, userdata, msg):
    global tb_client
    try:
        payload = json.loads(msg.payload.decode("utf-8"))

        device_id   = payload["device_id"]
        tele_name = f"temperature{device_id}"
        temperature = payload["temperature"]
        telemetry = {
            tele_name : temperature
        }

        result = tb_client.publish("v1/devices/me/telemetry", json.dumps(telemetry))
        print(f"Forwarded → ThingsBoard: {telemetry}")

    except (json.JSONDecodeError, KeyError) as e:
            print(f"Bad message: {e} — raw: {msg.payload}")

def on_message_tb(client, userdata, msg):
    global gateway_client
    try:
        parts = msg.topic.split('/')
        request_id = parts[-1]
        payload = msg.payload.decode()
        payload_json = json.loads(payload)
        method = payload_json.get("method")
        device_id = "".join(filter(str.isdigit, method))
        print(f"Besked modtaget fra ThingsBoard: {msg.topic} -> {payload}")

        sending_topic = f"iot/{device_id}"
        print(f"Sending to IoT device Topic: {sending_topic} {msg.payload}")
        gateway_client.publish(sending_topic, msg.payload)

        response_topic = f"v1/devices/me/rpc/response/{request_id}"
        response_payload = json.dumps({"status": "success", "result": True})
        client.publish(response_topic, response_payload)
        print(f"Svar sendt til {response_topic}")

    except Exception as e:
        print(f"Der skete en fejl: {e}")

tb_client.on_message = on_message_tb

# Konfigurer klienten
gateway_client.on_connect = on_connect
gateway_client.on_message = on_message

# Forbind
connect_tb()
gateway_client.connect(BROKER_ADDR, PORT)
gateway_client.loop_start()

while True:
    #print("send test to thingsboard")
    #ran = randint(1,30)
    #msg = f"{{temperature:{ran}}}"
    #tb_client.publish("v1/devices/me/telemetry", msg)
    #msg = b'{"method":"setState","params":true}'
    #gateway_client.publish("iot/2",msg)
    sleep(10)