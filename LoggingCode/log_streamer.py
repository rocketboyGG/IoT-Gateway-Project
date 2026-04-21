import subprocess
import threading
import requests
import time

#FLASK_URL = "https://your-flask-site.com/api/logs"
#API_KEY = "your_secret_key" # Security!

def stream_log(filename, log_type):
    """Watches a file and sends new lines to a shared buffer."""
    # 'tail -F' follows the file even if it gets rotated/deleted
    process = subprocess.Popen(['tail', '-F', filename], 
                     stdout=subprocess.PIPE, 
                     stderr=subprocess.PIPE, 
                     text=True)
    
    for line in iter(process.stdout.readline, ''):
        if line:
            clean_line = line.strip()
            payload = {
                "timestamp": time.time(),
                "type": log_type,
                "message": clean_line
            }
            send_to_flask(payload)

def send_to_flask(data):
    print(data)

"""
def send_to_flask(data):
    try:
        # We use a small timeout so the script doesn't hang if the site is down
        requests.post(FLASK_URL, json=data, headers={"X-API-KEY": API_KEY}, timeout=2)
    except Exception as e:
        print(f"Failed to stream log: {e}")
"""

# Start two threads: one for Mosquitto, one for Firewall
threading.Thread(target=stream_log, args=("/var/log/mosquitto/mosquitto.log", "MQTT"), daemon=True).start()
threading.Thread(target=stream_log, args=("/var/log/ufw.log", "UFW"), daemon=True).start()

print("Log streamer is active...")
while True:
    time.sleep(5)
