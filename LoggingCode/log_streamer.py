from systemd import journal
from datetime import datetime
import sqlite3
import requests
import time
import threading
from queue import Queue
import re

DB_PATH = '/mnt/usb_storage/logs/log_database.db'
FLASK_URL = 'https://192.168.10.100:5000/send_logs'
FLASK_CA = "/etc/cryptoauthlib/flask_ca.crt"
GATEWAY_CERT = "/home/gateway/GatewayProject/CryptKeys/flaskCerts/gateway_flask.crt"
GATEWAY_KEY = "/home/gateway/GatewayProject/CryptKeys/flaskCerts/gateway_flask.key"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS logs (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp   TEXT NOT NULL,
            source      TEXT NOT NULL,  
            message     TEXT NOT NULL,
            priority    INTEGER,
            mac         TEXT,
            ip          TEXT
        )
    ''')
    conn.commit()
    conn.close()

def flush_logs(batch):
    print(batch)
    """
    # 1. Gem til lokal database (SQLite)
    try:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.executemany("INSERT INTO logs (timestamp, source, message, priority, mac, ip) VALUES (?, ?, ?, ?, ?, ?)", batch)
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"DB Error: {e}")

    """
    # 2. Send til Flask (Remote)
    print("Sending log-batch to Flask site")
    try:
        response = requests.post(
            FLASK_URL,
            json=batch,
            cert=(GATEWAY_CERT, GATEWAY_KEY),
            verify=FLASK_CA,
            timeout=5
        )
    except Exception as e:
        print("FLASK ERROR", e)


IP_PATTERN = r'(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'
MAC_PATTERN = r'([0-9a-fA-F]{2}(?::[0-9a-fA-F]{2}){5})'

FILTERS = {
    'hostapd.service':   ['associated', 'deauth', 'WPA', 'AP-ENABLED'],
    'dnsmasq.service':   ['DHCPACK', 'DHCPDISCOVER', 'DHCPNAK'],
    'mosquitto.service': ['error', 'denied', 'TLS', 'connection'],
    'kernel': ['[UFW BLOCK]', '[UFW LIMIT]']
}

j = journal.Reader()
j.seek_tail()
j.get_previous()

for unit in ['hostapd.service', 'dnsmasq.service', 'mosquitto.service']:
    j.add_match(_SYSTEMD_UNIT=unit)
    j.add_disjunction()  
j.add_match(_TRANSPORT='kernel')
j.add_disjunction()

init_db()
log_queue = Queue()

def extract_mac_and_ip(msg):
    m_ip = re.search(IP_PATTERN, msg)
    m_mac = re.search(MAC_PATTERN, msg)

    ip = m_ip.group(0) if m_ip else None
    mac = m_mac.group(0) if m_mac else None
    return (mac, ip)

def log_shipper():
    while True:
        time.sleep(5)
        batch = []
        while not log_queue.empty():
            batch.append(log_queue.get())
        if batch:
            flush_logs(batch)

def log_collector():
    while True:
        j.wait()
        for entry in j:
            priority  = entry.get('PRIORITY', '')
            unit = entry.get('_SYSTEMD_UNIT') or entry.get('SYSLOG_IDENTIFIER') or 'unknown'
            msg  = entry.get('MESSAGE', '')
            if unit in FILTERS:
                keywords = FILTERS[unit]
                if any(kw.lower() in msg.lower() for kw in keywords):
                    ts = entry.get('__REALTIME_TIMESTAMP', time.time())
                    ts_str = ts.isoformat()
                    mac, ip = extract_mac_and_ip(msg)
                    print(f"[{unit}] {ts} — {msg} - {priority} - {mac} - {ip}")
                    log_queue.put((ts_str, unit, msg, priority, mac, ip))

threading.Thread(target=log_collector, daemon=True).start()
log_shipper()

