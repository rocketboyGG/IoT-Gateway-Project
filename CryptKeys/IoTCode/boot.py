from lib.firmware_updater import FirmwareUpdater
from mqtt import MQTT
import ntptime
import time

ntptime.host = "192.168.4.1"
def sync_time():
    try:
        ntptime.settime()
        print("Time synced:", time.localtime())
    except Exception as e:
        print("NTP sync failed:", e)
        
mqtt = MQTT()
sync_time()
updater = FirmwareUpdater()
updater.check_and_update()
updater.check_if_certs_expired()
