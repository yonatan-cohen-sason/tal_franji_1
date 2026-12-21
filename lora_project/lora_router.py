import base64
import struct
import time
from loramodem import LoRaModem
from pubkey import RSA1024
import threading
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from queue import Queue

users = {}
users_lock = threading.Lock()
users_fields = ["key_id", "key_b64", "nick", "name", "phone", "delay_secs", "is_local"]
USERS_FILE = "users.json"
mail = {}
mail_lock = threading.Lock()
MAX_MAIL = 10
counters = {"new_local_users": 0,"key_publish": 0,"new_packets": 0,"ignores_packet": 0,"new_radio_users": 0, "plain_sent":0, "plain_received":0, "txt_sent" : 0, "txt_recived":0,}
messages_queue = Queue()

class RouterHandler(BaseHTTPRequestHandler):

    def do_GET(self):
        if self.path == "/status":
            response = counters.copy()
            response["status"] = "OK"

        elif self.path == "/users":
            with users_lock:
                response = {"status": "OK", "users" : [user_to_json(i) for i in users.values()]}
        else:
            response = {"status": "error"}

        response_data = json.dumps(response)
        self.send_response(200)
        self.send_header("Content-type", "application/json")
        self.end_headers()
        self.wfile.write(response_data.encode("utf-8"))

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length)
        try:
            request = json.loads(body)
        except ValueError:
            request = None

        if request is None:
            response = {"status": "error", "error": "Invalid JSON"}
        elif self.path == "/alive":
            response = handle_alive(request)
        elif self.path == "/plain":
            response = handle_plain(request)
        elif self.path == "/text":
            response = handle_txt(request)
        else:
            response = {"status": "error"}

        response_data = json.dumps(response)
        self.send_response(200)
        self.send_header("Content-type", "application/json")
        self.end_headers()
        self.wfile.write(response_data.encode("utf-8"))

def handle_txt(request):
    try:
        utime = request.get("utime",int(time.time()))
        crypt2_b64 = request["crypt2_b64"]
        crypt2 = base64.b64decode(crypt2_b64, validate=True)
        sender = request["sender"]
        to = request["to"]
        if len(crypt2) != 128:
            return {"status": "error", "error": "Invalid crypt2_b64"}
        packet = struct.pack("!BBIII",0xAE ,3 , utime, sender, to)+ crypt2
        print(packet.hex())
        messages_queue.put(packet)
        if is_local_user(to):
            add_to_mail(utime, sender, to, crypt2,"crypt2_b64")
        return {"status": "OK"}
    except (KeyError, TypeError, ValueError,struct.error):
        return {"status": "error", "error": "Invalid crypt2_b64"}

def user_to_json(user):
    fixed = {}
    for field in users_fields:
        fixed[field] = user[field]
    return fixed

def save_users():
    with open(USERS_FILE, "w") as f:
        json.dump(list(users.values()), f)


def build_key_publish(key_b64):
    key_bytes = base64.b64decode(key_b64)
    return struct.pack("!BBI128s", 0xAE, 1, int(time.time()), key_bytes)

def handle_alive(request):
    try:
        key_b64 = request["key_b64"]
        key_bytes = base64.b64decode(key_b64, validate=True)
    except (KeyError, TypeError, ValueError):
        return {"status": "error", "error": "Invalid key_b64"}
    if len(key_bytes) != 128:
        return {"status": "error", "error": "Invalid key_b64"}

    details = None
    if "details_b64" in request:
        try:
            signed_bytes = base64.b64decode(request["details_b64"], validate=True)
            details_bytes = RSA1024.from_public_bytes(key_bytes).encrypt(signed_bytes)
            text_len = details_bytes[0]
            if text_len != len(details_bytes) - 1:
                return {"status": "error", "error": "Invalid details_b64"}
            text = details_bytes[1:1 + text_len].decode("utf-8")
        except (TypeError, ValueError, IndexError):
            return {"status": "error", "error": "Invalid details_b64"}
        parts = text.split(":")
        while len(parts) < 3:
            parts.append("")
        details = parts

    key_id = struct.unpack("!I", key_bytes[:4])[0]
    with users_lock:
        if key_id not in users:
            users[key_id] = {
                "key_id": key_id,
                "key_b64": key_b64,
                "nick": "",
                "name": "",
                "phone": "",
                "is_local": True,
                "delay_secs": 0,
                "publish_count": 0,
                "last_published": 0,
            }
            counters["new_local_users"] +=1
            print(f"new user {key_id:08x}")
        user = users[key_id]
        if details is not None:
            user["nick"] = details[0]
            user["name"] = details[1]
            user["phone"] = details[2]
        save_users()
    with mail_lock:
        messages = list(mail.get(key_id, []))
    return {"status": "OK", "messages": messages}


def add_to_mail(utime, sender, to, plain2_or_txt2,type):
    message = {
        "utime": utime,
        "sender": sender,
        "to": to,
        type: base64.b64encode(plain2_or_txt2).decode("utf-8"),
    }
    with mail_lock:
        box = mail.setdefault(to, [])
        box.append(message)
        if len(box) > MAX_MAIL:
            box.pop(0)


def is_local_user(key_id):
    with users_lock:
        user = users.get(key_id)
        return user is not None and user["is_local"]


def handle_plain(request):
    try:
        utime = request.get("utime",int(time.time()))
        plain2_b64 = request["plain2_b64"]
        plain2 = base64.b64decode(plain2_b64, validate=True)
        sender = request["sender"]
        to = request["to"]
        if len(plain2) < 3 or len(plain2) > 128:
            return {"status": "error", "error": "Invalid plain2_b64"}
        packet = struct.pack("!BBIII",0xAE , 5 , utime, sender, to)+ plain2
        print(packet.hex())
        messages_queue.put(packet)
        if is_local_user(to):
            add_to_mail(utime, sender, to, plain2,"plain2_b64")
        return {"status": "OK"}
    except (KeyError, TypeError, ValueError,struct.error):
        return {"status": "error", "error": "Invalid plain2_b64"}
  
def choose_user_to_publish(now, last_send):
    with users_lock:
        local_users = []
        new_users = []
        for user in users.values():
            if user["is_local"]:
                local_users.append(user)
                if user["publish_count"] < 3:
                    new_users.append(user)

        if not local_users:
            return None

        if new_users:
            interval = 60
            candidates = new_users
        else:
            interval = 15*60
            candidates = local_users

        if now - last_send < interval:
            return None

        return min(candidates, key=lambda u: u["last_published"])


def handle_key_publish(packet):
    if len(packet) != 134 or packet[0] != 0xAE or packet[1] != 1:
        print("radio: ignoring packet", packet[:6].hex())
        counters["ignores_packet"] +=1
        return

    ae, kind, utime, key_bytes = struct.unpack("!BBI128s", packet)

    key_id = struct.unpack("!I", key_bytes[:4])[0]
    key_b64 = base64.b64encode(key_bytes).decode("utf-8")

    delay_secs = int(time.time())-utime
    with users_lock:
        if key_id in users and users[key_id]["is_local"]:
            return
        elif key_id not in users:
            counters["new_radio_users"] += 1
            
        users[key_id] = {
            "key_id": key_id,
            "key_b64": key_b64,
            "nick": "",
            "name": "",
            "phone": "",
            "is_local": False,
            "delay_secs": delay_secs,
        }
        print(f"radio: learned user {key_id:08x}, delay {delay_secs}s, now {len(users)} users")
        save_users()

def handle_plain_packet(packet):
    if len(packet) > 142 or len(packet) < 17:
        print("radio: ignoring packet", packet[:6].hex())
        counters["ignores_packet"] +=1
        return
    ae, kind, utime, sender, to = struct.unpack("!BBIII", packet[:14])
    plain2 = packet[14:]
    seq, ack_seq, text_len = struct.unpack("BBB", plain2[:3])
    text_bytes = plain2[3:3 + text_len]
    text = text_bytes.decode("utf-8", errors="replace")

    print(f"radio: got plain packet from {sender} to {to}: {text}")
    counters["plain_received"] +=1
    if is_local_user(to):
        add_to_mail(utime, sender, to, plain2,"plain2_b64")
    

def handle_radio_packet(packet):
    if len(packet) <2 or packet[0] != 0xAE or (packet[1] != 1 and packet[1] !=5 and packet[1] != 3):
        print("radio: ignoring packet", packet[:6].hex())
        counters["ignores_packet"] +=1
        return
    elif packet[1] ==1:
        handle_key_publish(packet)
    elif packet[1] ==5:
        handle_plain_packet(packet)
    elif packet[1] ==3:
        handle_txt_packet(packet)

def handle_txt_packet(packet):
    if len(packet) != 142:
        print("radio: ignoring packet", packet[:6].hex())
        counters["ignores_packet"] +=1
        return
    ae, kind, utime, sender, to = struct.unpack("!BBIII", packet[:14])
    crypt2 = packet[14:]
    
    print(f"radio: got text packet from {sender} to {to}")
    counters["txt_recived"] +=1
    if is_local_user(to):
        add_to_mail(utime, sender, to, crypt2,"crypt2_b64")


def load_users():
    try:
        with open(USERS_FILE) as f:
            saved = json.load(f)
            for user in saved:
                users[user["key_id"]] = user
            print("found saved users")
    except FileNotFoundError:
        print("could not find saved users, starting empty")



def radio_loop():
    with LoRaModem("sim") as modem:           
        modem.configure_packet_mode()          
        print("radio: modem ready")          
        last_send = 0                         
        while True:                                  
            now = time.time()
            user = choose_user_to_publish(now, last_send)
            if user is not None:
                packet = build_key_publish(user["key_b64"])
                modem.write_bytes(packet)
                last_send = now
                with users_lock:
                    user["publish_count"] += 1
                    user["last_published"] = int(now)
                    save_users()
                counters["key_publish"] +=1
                print(f"radio: sent key-publish for {user['key_id']:08x} (time #{user['publish_count']})")
            packet = modem.read_bytes()
            if packet:
                counters["new_packets"] +=1
                handle_radio_packet(packet)
            else:
                time.sleep(1)

            if not messages_queue.empty():
                message = messages_queue.get()
                modem.write_bytes(message)
                if message[1] == 5:
                    counters["plain_sent"] +=1
                if message[1] ==3:
                    counters["txt_sent"] +=1

def main():
    load_users()
    radio_thread = threading.Thread(target = radio_loop, daemon = True )
    radio_thread.start()
    server_address = ("", 8080)  
    httpd = ThreadingHTTPServer(server_address, RouterHandler)
    print("Router listening...")
    httpd.serve_forever()


if __name__ == "__main__":
    main()
