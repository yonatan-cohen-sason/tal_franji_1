import time
import base64
import requests
from pubkey import RSA1024
import struct

ROUTER_URL = "http://localhost:8080"

seq_counters = {}


def make_user(nick, name, phone):
    key = RSA1024.generate()
    key_bytes = key.public_bytes()
    key_b64 = base64.b64encode(key_bytes).decode("utf-8")
    key_id = struct.unpack("!I", key_bytes[:4])[0]
    return {"key": key, "key_b64": key_b64, "nick": nick, "name": name, "phone": phone, "key_id": key_id, "seen": []}


def next_seq(sender_id, to_id):
    seq = seq_counters.get((sender_id, to_id), 0) + 1
    if seq > 255:
        seq = 1
    seq_counters[(sender_id, to_id)] = seq
    return seq


def build_payload(sender, to, text):
    text_bytes = text.encode("utf-8")
    seq = next_seq(sender["key_id"], to["key_id"])
    return struct.pack("BBB", seq, 0, len(text_bytes)) + text_bytes


def get_router_users():
    r = requests.get(ROUTER_URL + "/users")
    router_users = {}
    for u in r.json()["users"]:
        router_users[u["key_id"]] = u
    return router_users


def read_message(me, msg, router_users):
    if "plain2_b64" in msg:
        payload = base64.b64decode(msg["plain2_b64"])
    elif "crypt2_b64" in msg:
        if msg["sender"] not in router_users:
            return None
        sender_key_bytes = base64.b64decode(router_users[msg["sender"]]["key_b64"])
        sender_pub = RSA1024.from_public_bytes(sender_key_bytes)
        crypt2 = base64.b64decode(msg["crypt2_b64"])
        try:
            unsigned = sender_pub.encrypt(crypt2)
            payload = me["key"].decrypt(unsigned)
        except ValueError:
            return None
    else:
        return None

    if len(payload) < 3:
        return None
    seq, ack_seq, text_len = struct.unpack("BBB", payload[:3])
    if len(payload) != 3 + text_len:
        return None
    try:
        return payload[3:].decode("utf-8")
    except UnicodeDecodeError:
        return None


def send_alive(user):
    details_str = f"{user['nick']}:{user['name']}:{user['phone']}"
    details_bytes = details_str.encode("utf-8")
    details = bytes([len(details_bytes)]) + details_bytes
    details_signed = user["key"].decrypt(details)
    details_b64 = base64.b64encode(details_signed).decode("utf-8")
    data = {"key_b64": user["key_b64"], "details_b64": details_b64}
    r = requests.post(ROUTER_URL + "/alive", json=data)
    if r.json()["status"] != "OK":
        print(f"alive {user['nick']} FAILED: {r.json()}")
        return []
    return r.json()["messages"]


def show_new_messages(user, messages, router_users):
    for msg in messages:
        if msg in user["seen"]:
            continue
        user["seen"].append(msg)
        text = read_message(user, msg, router_users)
        if text is None:
            continue
        kind = "text" if "crypt2_b64" in msg else "plain"
        sender_nick = router_users[msg["sender"]]["nick"] if msg["sender"] in router_users else msg["sender"]
        print(f"{user['nick']} got {kind} from {sender_nick}: {text}")


def send_plain(sender, to, text):
    plain2 = build_payload(sender, to, text)
    plain2_b64 = base64.b64encode(plain2).decode("utf-8")
    r = requests.post(ROUTER_URL + "/plain", json={"plain2_b64": plain2_b64, "sender": sender["key_id"], "to": to["key_id"]})
    if r.json()["status"] != "OK":
        print(f"plain from {sender['nick']} FAILED: {r.json()}")

<<<<<<< HEAD

def send_txt(sender, to, text):
    to_pub = RSA1024.from_public_bytes(base64.b64decode(to["key_b64"]))
    signed = None
    for attempt in range(5):
        payload = build_payload(sender, to, text)
        try:
            encrypted = to_pub.encrypt(payload)
            signed = sender["key"].decrypt(encrypted)
            break
        except ValueError:
            pass
    if signed is None:
        print(f"text from {sender['nick']} FAILED: could not encrypt")
        return
    crypt2 = signed.rjust(128, b"\x00")
    crypt2_b64 = base64.b64encode(crypt2).decode("utf-8")
    r = requests.post(ROUTER_URL + "/text", json={"crypt2_b64": crypt2_b64, "sender": sender["key_id"], "to": to["key_id"]})
    if r.json()["status"] != "OK":
        print(f"text from {sender['nick']} FAILED: {r.json()}")


def print_users(router_users):
    print(f"--- router knows {len(router_users)} users ---")
    for u in router_users.values():
=======
def send_txt(sender,to,text,key_bytes):
    text_bytes = text.encode("utf-8")
    encrypt_text = RSA1024.from_public_bytes(key_bytes).encrypt(text_bytes)


    header = struct.pack("BBB", 1, 0, len(encrypt_text))
    crypt2 = header+encrypt_text
    crypt2_b64 = base64.b64encode(crypt2).decode("utf-8")
    r = requests.post(ROUTER_URL + "/plain",json={"crypt2_b64": crypt2_b64, "sender": sender, "to": to})
    if r.json()["status"] != "OK":
        print(f"plain from {sender} FAILED: {r.json()}")

def print_users():
    r = requests.get(ROUTER_URL + "/users")
    users = r.json()["users"]
    print(f"--- router knows {len(users)} users ---")
    for u in users:
>>>>>>> e9f941f943c133b1a126af81131d051e3399dda1
        where = "local" if u["is_local"] else "radio"
        print(f"  {u['key_id']:08x}  {u['nick']:10}  {where}")


def main():
    my_users = [
        make_user("yonatan", "Yonatan", "050-1111111"),
        make_user("guy", "Guy", "053-0876542"),
        make_user("nehorai", "Nehorai", "052-6767676"),
    ]
    while True:
        all_messages = {}
        for user in my_users:
            all_messages[user["key_id"]] = send_alive(user)
        router_users = get_router_users()
        print_users(router_users)
        for user in my_users:
            show_new_messages(user, all_messages[user["key_id"]], router_users)

        sender = my_users[0]
        for to in my_users[1:]:
            send_plain(sender, to, "hello (plain)")
            send_txt(sender, to, "hello (encrypted)")
            time.sleep(1)
        time.sleep(5)


if __name__ == "__main__":
    main()