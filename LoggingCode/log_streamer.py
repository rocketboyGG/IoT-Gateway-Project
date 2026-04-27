from systemd import journal
from datetime import datetime
import sqlite3
import requests
import time
import threading
from queue import Queue

DB_PATH = '/mnt/usb_storage/logs/log_database.db'
FLASK_URL = 'https://192.168.10.100:5000/send_logs'

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS logs (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp   TEXT NOT NULL,
            source      TEXT NOT NULL,  -- hostapd, dnsmasq, ufw, mosquitto
            message     TEXT NOT NULL
        )
    ''')
    conn.commit()
    conn.close()

def flush_logs(batch):
    print(batch)
    # 1. Gem til lokal database (SQLite)
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.executemany("INSERT INTO logs (timestamp, source, message) VALUES (?, ?, ?)", batch)
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"DB Error: {e}")

    """
    # 2. Send til Flask (Remote)
    try:
        response = requests.post(
            FLASK_URL,
            json=batch,
            cert=('certs/pi.pem', 'certs/pi.key'),  # Pi identifies itself
            verify='certs/ca.pem',                   # Pi verifies Flask's cert
            timeout=5
        )
    except Exception as e:
        print("FLASK ERROR", e)
    """

j = journal.Reader()
j.seek_tail()
j.get_previous()


# Add måske UFW ALLOW
FILTERS = {
    'hostapd.service':   ['associated', 'deauth', 'WPA', 'AP-ENABLED'],
    'dnsmasq.service':   ['DHCPACK', 'DHCPDISCOVER', 'DHCPNAK'],
    'mosquitto.service': ['error', 'denied', 'TLS', 'connection'],
    'kernel': ['[UFW BLOCK]', '[UFW LIMIT]']
}

# Add each service you care about
for unit in ['hostapd.service', 'dnsmasq.service', 'mosquitto.service']:
    j.add_match(_SYSTEMD_UNIT=unit)
    j.add_disjunction()  # OR between services

#init_db()
log_queue = Queue()

def log_shipper():
    while True:
        time.sleep(5) # Tjek hvert 5. sekund
        batch = []
        while not log_queue.empty():
            batch.append(log_queue.get())
        
        if batch:
            flush_logs(batch)

def log_collector():
    while True:
        j.wait()
        for entry in j:
            unit = entry.get('_SYSTEMD_UNIT') or entry.get('SYSLOG_IDENTIFIER') or 'unknown'
            msg  = entry.get('MESSAGE', '')
            if unit in FILTERS:
                keywords = FILTERS[unit]
                if any(kw.lower() in msg.lower() for kw in keywords):
                    ts = entry.get('__REALTIME_TIMESTAMP', time.time())
                    ts_str = ts.isoformat()
                    print(f"[{unit}] {ts} — {msg}")
                    log_queue.put((ts_str, unit, msg))

threading.Thread(target=log_collector, daemon=True).start()
threading.Thread(target=log_shipper, daemon=True).start()

while True:
    time.sleep(1)