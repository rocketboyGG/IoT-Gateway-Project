import paho.mqtt.client as mqtt
import threading
import ssl
from random import randint
from time import sleep
import json
import queue

BROKER_ADDR = "localhost"
PORT = 8883

LOCAL_TOPIC = "sensors/+/data"
LOCAL_CMD = "sensors/{}/cmd"
TB_TELEMETRY = "v1/gateway/telemetry" 
TB_RPC = "v1/gateway/rpc"    
TB_CONNECT = "v1/gateway/connect"     
TB_DISCONNECT = "v1/gateway/disconnect"

CA_CERT = "/home/gateway/GatewayProject/CryptKeys/certs/my_ca_cert.pem"
CLIENT_CERT = "/home/gateway/GatewayProject/CryptKeys/broker_signed_new.pem"
CLIENT_KEY = "/home/gateway/GatewayProject/CryptKeys/mock_private_key.pem"

THINGSBOARD_CERT = "/home/gateway/GatewayProject/CryptKeys/tb-cloud-root-ca.pem"
THINGSBOARD_HOST = "mqtt.thingsboard.cloud"
ACCESS_TOKEN = "dV5sfkUM2LbSZTsPnbrt" 

RESERVED_KEYS = {"device_id", "timestamp"}
cmd_queue = queue.Queue()

def on_tb_connect(client, userdata, flags, rc):
    if rc == 0:
        print("Connected to ThingsBoard Gateway")
        client.subscribe(TB_RPC)
    else:
        print(f"TB connection failed, code: {rc}")

def on_tb_message(client, userdata, msg):
    try:
        rpc = json.loads(msg.payload.decode("utf-8"))
        print("RPC msg received from TB: ", rpc)

        target     = rpc.get("device")
        data       = rpc.get("data", {})
        request_id = data.get("id")
        method     = data.get("method")
        params     = data.get("params")

        cmd_queue.put({
            "target":     target,
            "command":    json.dumps({"method": method, "params": params}),
            "request_id": request_id
        })

        print(f"RPC queued — {target}: {method}({params})")

    except Exception as e:
        print(f"RPC error: {e}")

tb_client = mqtt.Client()
tb_client.username_pw_set(ACCESS_TOKEN)
# Aktiver TLS for ThingsBoard
tb_client.tls_set(ca_certs="tb-cloud-root-ca.pem", tls_version=ssl.PROTOCOL_TLSv1_2)

tb_client.on_connect = on_tb_connect
tb_client.on_message = on_tb_message
tb_client.connect(THINGSBOARD_HOST, PORT, keepalive=60)
tb_client.loop_start()

# ---------------------------------------------------------------------------

connected_devices = set()
def ensure_device_connected(device_id):
    if device_id not in connected_devices:
        tb_client.publish(TB_CONNECT, json.dumps({"device": device_id}))
        connected_devices.add(device_id)
        print(f"Registered {device_id} with ThingsBoard gateway")

def on_local_connect(client, userdata, flags, rc):
    if rc == 0:
        print("Connected to local broker")
        client.subscribe(LOCAL_TOPIC)
    else:
        print(f"Local broker connection failed, code: {rc}")

def on_local_message(client, userdata, msg):
    try:
        payload   = json.loads(msg.payload.decode("utf-8"))
        device_id = payload.get("device_id", "unknown")
        #timestamp = payload.get("timestamp", 0)
        values    = {k: v for k, v in payload.items() if k not in RESERVED_KEYS}

        ensure_device_connected(device_id)
    
        telemetry = {
            device_id: [{"ts": int(time.time() * 1000), "values": values}]
        }

        tb_client.publish(TB_TELEMETRY, json.dumps(telemetry))
        print(f"[{device_id}] → TB Gateway: {values}")

    except (json.JSONDecodeError, KeyError) as e:
        print(f"Bad message: {e} — raw: {msg.payload}")

def command_worker():
    while True:
        try:
            item = cmd_queue.get(timeout=2)

            topic = LOCAL_CMD.format(item["target"])
            gateway_client.publish(topic, item["command"])

            # Acknowledge ThingsBoard gateway RPC
            response = json.dumps({
                "device": item["target"],
                "id":     item["request_id"],
                "data":   {"success": True}
            })
            tb_client.publish(TB_RPC, response)
            print(f"CMD sent to {item['target']}, RPC ack'd")

        except queue.Empty:
            continue
        except Exception as e:
            print(f"Worker error: {e}")

worker = threading.Thread(target=command_worker, daemon=True)
worker.start()

gateway_client = mqtt.Client()
# SSL Opsætning
gateway_client.tls_set(
    ca_certs=CA_CERT,
    certfile=CLIENT_CERT,
    keyfile=CLIENT_KEY,
    tls_version=ssl.PROTOCOL_TLSv1_2
)
gateway_client.tls_insecure_set(True)
gateway_client.on_connect = on_local_connect
gateway_client.on_message = on_local_message
gateway_client.connect(BROKER_ADDR, PORT)

try:
    gateway_client.loop_forever()
except KeyboardInterrupt:
    for device_id in connected_devices:
        tb_client.publish(TB_DISCONNECT, json.dumps({"device": device_id}))
    tb_client.disconnect()
    print("Disconnected devices and tb_client from thingsboard")

