import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from dnslib import DNSRecord, QTYPE, RR, A

# ==========================================
#              CONFIGURATION
# ==========================================

# Your Hotspot IP (The Boss)
# This is the standard Windows Hotspot Gateway IP.
SERVER_IP = "192.168.137.1" 

# Apps to Block
BLACKLIST = {
    "roblox.com",
    "minecraft.net",
    "discord.com",
    "twitch.tv",
    "epicgames.com",
    "fortnite.com",
    "steampowered.com",
    "tiktok.com"
    # Note: facebook.com is removed so Instagram works.
}

# The "System Lock" Page (Red Screen)
BLOCK_PAGE_HTML = """
<!DOCTYPE html>
<html style="background: #000; font-family: monospace; color: red; text-align: center;">
<head><title>SYSTEM LOCK</title></head>
<body style="display: flex; flex-direction: column; justify-content: center; align-items: center; height: 100vh; margin: 0;">
    <div style="border: 4px solid red; padding: 40px; background: #111; max-width: 600px;">
        <h1 style="font-size: 60px; margin: 0;">🚫 SYSTEM LOCK</h1>
        <hr style="border-color: red; width: 100%;">
        <h2>UNAUTHORIZED TRAFFIC DETECTED</h2>
        <p style="font-size: 18px; color: #fff;">Access to this resource is administratively blocked.</p>
        <p style="color: #666;">Incident ID: #BLOCK-992</p>
    </div>
</body>
</html>
""".encode('utf-8')

# ==========================================
#        SERVICE 1: THE WEB JAIL (TCP 80)
# ==========================================
class BlockHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-type', 'text/html')
        self.end_headers()
        self.wfile.write(BLOCK_PAGE_HTML)
    
    # Hide logs to keep terminal clean
    def log_message(self, format, *args):
        return

def start_web_server():
    try:
        # Listen on ALL interfaces (0.0.0.0) to avoid binding errors
        server = HTTPServer(('0.0.0.0', 80), BlockHandler)
        print(f"✅ Web Jail active on http://{SERVER_IP}:80")
        server.serve_forever()
    except PermissionError:
        print("❌ CRITICAL ERROR: You must run CMD as Administrator!")
    except Exception as e:
        print(f"❌ Web Server Error: {e}")

# ==========================================
#      SERVICE 2: THE DNS FILTER (UDP 53)
# ==========================================
def start_dns_server():
    udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        # Bind to 0.0.0.0 to catch requests from any adapter
        udp_sock.bind(('0.0.0.0', 53))
        print(f"✅ DNS Filter active on {SERVER_IP}:53")
    except PermissionError:
        print("❌ CRITICAL ERROR: Port 53 blocked. Run CMD as Administrator!")
        return

    print("\n" + "="*50)
    print(f"👉 STUDENT PC SETUP INSTRUCTIONS:")
    print(f"   1. Connect Student PC to your Hotspot.")
    print(f"   2. Go to IPv4 Properties on Student PC.")
    print(f"   3. Select 'Obtain an IP address automatically'.")
    print(f"   4. Select 'Use the following DNS server addresses':")
    print(f"      Preferred DNS:  {SERVER_IP}")
    print(f"      Alternate DNS:  (Leave Empty)")
    print("="*50 + "\n")

    while True:
        try:
            data, addr = udp_sock.recvfrom(512)
            request = DNSRecord.parse(data)
            qname = str(request.q.qname).lower().rstrip('.')

            # Check if domain is in Blacklist
            is_banned = False
            for banned in BLACKLIST:
                if qname.endswith(banned):
                    is_banned = True
                    break
            
            reply = request.reply()
            
            if is_banned:
                print(f"🚫 BLOCKED: {qname} from {addr[0]}")
                # Redirect to our Web Jail
                reply.add_answer(RR(rname=request.q.qname, rtype=QTYPE.A, rclass=1, ttl=60, rdata=A(SERVER_IP)))
                udp_sock.sendto(reply.pack(), addr)
                
            else:
                # Forward legitimate traffic to Cloudflare (1.1.1.1)
                try:
                    proxy = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                    proxy.settimeout(4) # 4s timeout to fix Instagram/Slow Apps
                    proxy.sendto(data, ("1.1.1.1", 53))
                    upstream_data, _ = proxy.recvfrom(512)
                    udp_sock.sendto(upstream_data, addr)
                except:
                    pass # Drop packet if internet fails

        except Exception as e:
            print(f"Error: {e}")

# ==========================================
#              MAIN EXECUTION
# ==========================================
if __name__ == "__main__":
    # Start Web Server in background
    t1 = threading.Thread(target=start_web_server)
    t1.daemon = True
    t1.start()
    
    # Start DNS Server in foreground
    start_dns_server()
