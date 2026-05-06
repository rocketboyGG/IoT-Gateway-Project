from flask import Flask
import ssl

app = Flask(__name__)

CA_CERT = "/home/gateway/GatewayProject/CryptKeys/certs/my_ca_cert.pem"
SERVER_CERT = "/home/gateway/GatewayProject/CryptKeys/broker_signed_new.pem"
SERVER_KEY = "/home/gateway/GatewayProject/CryptKeys/mock_private_key.pem"

@app.route("/ota/version")
def version():
    return {"version": CURRENT_VERSION}

if __name__ == "__main__":
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.verify_mode = ssl.CERT_REQUIRED
    ctx.load_verify_locations(CA_CERT)
    ctx.load_cert_chain(SERVER_CERT, SERVER_KEY)
    app.run(host="192.168.4.1", port=5001, ssl_context=ctx)
