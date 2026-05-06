from pathlib import Path
import re
import argparse

ALLOWED_MACS = Path("/etc/hostapd/allowed_macs")
DNSMASQ_CONF      = Path("/etc/dnsmasq.conf")
ETHERS_FILE = Path("/etc/ethers")

def get_mac(device_id):
    content = ALLOWED_MACS.read_text() 
    pattern = rf"^(?P<mac>([0-9a-fA-F]{{2}}:){{5}}[0-9a-fA-F]{{2}}).*#\s*{re.escape(device_id)}\b"
    match = re.search(pattern, content, re.MULTILINE)

    return match.group("mac") if match else None
    

def remove_static_dhcp(device_id):
    content = DNSMASQ_CONF.read_text() 
    pattern = rf"dhcp-host=\S+,{device_id},(\S+)\n"
    new_content = re.sub(pattern, "", content, flags=re.MULTILINE)
    if len(new_content) != len(content):
        DNSMASQ_CONF.write_text(new_content.strip() + "\n")
        print(f"Static lease removed")
        return True
    
    print(f"No device found: {device_id}")
    return False
    
def remove_mac_hostapd(device_id):
    content = ALLOWED_MACS.read_text() 
    pattern = rf"^[\da-f:]+\s+#\s+{device_id}.*\n"
    new_content = re.sub(pattern, "", content, flags=re.MULTILINE)
    if len(new_content) != len(content):
        ALLOWED_MACS.write_text(new_content.strip() + "\n")
        print(f"Removed from whitelist")
        return True
    
    print(f"No device found: {device_id}")
    return False

def remove_static_arp(mac):
    content = ETHERS_FILE.read_text() if ETHERS_FILE.exists() else ""
    pattern = rf"^{mac} \S+\n"
    new_content = re.sub(pattern, "", content, flags=re.MULTILINE)
    if len(new_content) != len(content):
        ETHERS_FILE.write_text(new_content.strip() + "\n")
        print(f"Removed from static arp")
        return True
    
    print(f"No mac found")
    return False


parser = argparse.ArgumentParser(description="Remove device mac from whitelist, static dhcp entry & static arp")
parser.add_argument("device_id")
args = parser.parse_args()

mac = get_mac(args.device_id)
status1 = remove_static_dhcp(args.device_id)
status2 = remove_mac_hostapd(args.device_id)
status3 = remove_static_arp(mac)
print(f"Removed esp32_01 {status1}, {status2}, {status3}")
