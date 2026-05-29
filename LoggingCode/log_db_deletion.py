import sqlite3

# This code runs every 24 hours as a cronjob
DB_PATH = '/mnt/usb_storage/logs/log_database.db'

def cleanup_old_logs():
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM logs WHERE timestamp < datetime('now', '-24 hours')")
        conn.commit()
        conn.close()
        print("DELETED LOGS 24 HOUR BACK!")
    except Exception as e:
        print(f"DB Error: {e}") 
cleanup_old_logs()

