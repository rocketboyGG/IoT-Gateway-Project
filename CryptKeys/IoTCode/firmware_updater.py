import socket
import ssl
import ujson
import uhashlib
import ubinascii
import machine
import os
import time

class FirmwareUpdater:
    def __init__(self):
        self.host = "192.168.4.1"
        self.port = 5001
        self.days_threshold = 5
        
    def make_request(self, request):
        addr = socket.getaddrinfo(self.host, self.port)[0][-1]
        sock = socket.socket()
        sock.connect(addr)
        sock = ssl.wrap_socket(
            sock,
            server_hostname=self.host,
            cert=open("client.crt", "rb").read(),
            key=open("client.key", "rb").read(),
            cadata=open("ca.crt", "rb").read(),
            cert_reqs=ssl.CERT_REQUIRED
        )
        sock.write(request)
        response = b""
        while True:
            chunk = sock.read(1024)
            if not chunk:
                break
            response += chunk
        sock.close()

        headers_raw, body = response.split(b"\r\n\r\n", 1)
        return headers_raw, body

    def get_device_id(self):
        try:
            with open("config.json") as f:
                return ujson.load(f)["device_id"]
        except:
            return None

    def get_current_version(self):
        try:
            with open("version.txt") as f:
                return f.read().strip()
        except:
            return "0.0.0"
    
    def ensure_dir(self, filepath):
        parts = filepath.split("/")
        if len(parts) > 1:
            directory = "/".join(parts[:-1])
            try:
                os.mkdir(directory)
            except OSError:
                pass

    def check_and_update(self):
        device_id = self.get_device_id()
        print(f"Checking updates for {device_id}...")
    
        path = f"/ota/{device_id}/manifest"
        request = f"GET {path} HTTP/1.0\r\nHost: {self.host}\r\nConnection: close\r\n\r\n".encode()
        header, manifest_raw = self.make_request(request)
        manifest = ujson.loads(manifest_raw)

        latest_version = manifest["version"]
        current_version = self.get_current_version()

        print(f"Current: {current_version}, Latest: {latest_version}")

        if latest_version == current_version:
            print("Already up to date")
            return False

        print(f"Update available! Checking files...")

        files_to_update = []
        for file_info in manifest["files"]:
            files_to_update.append(file_info)
            print(file_info["path"])
        
        if not files_to_update:
            with open("version.txt", "w") as f:
                f.write(latest_version)
            return False
        
        # Download and verify each file
        temp_files = []
        for file_info in files_to_update:
            filename = file_info["path"]

            print(f"Downloading {filename}")
            path = f"/ota/{device_id}/file/{filename}"
            request = f"GET {path} HTTP/1.0\r\nHost: {self.host}\r\nConnection: close\r\n\r\n".encode()
            header, content = self.make_request(request)

            # Write to temp file first
            tmp_path = filename + ".tmp"
            self.ensure_dir(filename)
            with open(tmp_path, "wb") as f:
                f.write(content)
            temp_files.append((tmp_path, filename))

        print("Applying update")
        for tmp_path, final_path in temp_files:
            os.rename(tmp_path, final_path)

        # Update local version
        with open("version.txt", "w") as f:
            f.write(latest_version)

        print(f"Update to {latest_version} complete, rebooting...")
        machine.reset()
    
    def expired(self):
        try:
            with open("config.json") as f:
                expiry_date = ujson.load(f)["cert_expiry"]
            year   = expiry_date[0]
            month  = expiry_date[1]
            day    = expiry_date[2]
            hour   = expiry_date[3]
            minute = expiry_date[4]
            second = expiry_date[5]
            now = time.localtime()
            now_days    = now[0] * 365 + now[1] * 30 + now[2]
            expiry_days = expiry_date[0] * 365 + expiry_date[1] * 30 + expiry_date[2]
            days_left   = expiry_days - now_days
        
            print(f"Days left: {days_left}")
            if days_left < 0:
                print("Cert EXPIRED")
                return True
            elif days_left < self.days_threshold:
                print(f"Expiring soon ({days_left} days), renewing")
                return True
            return False
                    
        except:
            return None
            
    def check_if_certs_expired(self):
        if self.expired():
            try:
                device_id = self.get_device_id()
                with open("client.csr", "rb") as f:
                    csr = f.read()
                body = ujson.dumps({
                    "csr": ubinascii.b2a_base64(csr).decode().strip()
                }).encode()
                request = (
                    f"POST /cert/renew/{device_id} HTTP/1.0\r\n"
                    f"Host: {self.host}\r\n"
                    f"Content-Type: application/json\r\n"
                    f"Content-Length: {len(body)}\r\n"
                    f"Connection: close\r\n"
                    f"\r\n"
                ).encode() + body
                header, content = self.make_request(request)
                
                expiry = None
                for line in header.split(b"\r\n"):
                    if line.startswith(b"X-Cert-Expiry:"):
                        expiry = line.split(b":", 1)[1].strip().decode()
                        break
                if expiry:
                    with open("config.json") as f:
                        config = ujson.load(f)
                    config["cert_expiry"] = [int(x) for x in expiry.split(",")]
                    with open("config.json", "w") as f:
                        ujson.dump(config, f)
                        
                # Write cert atomically
                with open("client.crt.tmp", "wb") as f:
                    f.write(content)
                os.rename("client.crt.tmp", "client.crt")
                        
                print("Cert renewed successfully",header, content, expiry)   
            except Exception as e:
                print("No CSR found, cannot renew", e)
                return False
            
