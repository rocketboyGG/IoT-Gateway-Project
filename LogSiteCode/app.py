from flask import Flask
import ssl
from flask import Flask, request, jsonify, render_template, redirect, url_for
import sqlite3

app = Flask(__name__)

DB_PATH = 'logs.db'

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

@app.route('/')
def overview():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row  # Makes rows accessible like dicts
    c = conn.cursor()
    
    c.execute('''
        SELECT * FROM logs
        ORDER BY timestamp DESC
        LIMIT 500
    ''')
    
    logs = c.fetchall()
    conn.close()
    return render_template("overview.html", logs=logs)

@app.route('/send_logs', methods=['POST'])
def send_logs():
    data = request.get_json()
    print(data)
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    for entry in data:
        c.execute('''
            INSERT INTO logs (timestamp, source, message)
            VALUES (?, ?, ?)
        ''', (entry[0], entry[1], entry[2]))
    conn.commit()
    conn.close()
    return jsonify({'received': len(data)}), 200


if __name__ == '__main__':
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.verify_mode = ssl.CERT_REQUIRED
    context.load_cert_chain(
        r'certs\server.crt',
        r'certs\server.key'
    )
    context.load_verify_locations(r'certs\ca.crt')
    print("Starting Flask on https://0.0.0.0:5000")
    #init_db()
    app.run(host='0.0.0.0', port=5000, ssl_context=context)