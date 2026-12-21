import time
import base64
import requests
from pubkey import RSA1024
import struct

ROUTER_URL = "http://localhost:8080"


def make_user(nick, name, phone):
    key = RSA1024.generate()
    key_b64 = base64.b64encode(key.public_bytes()).decode("utf-8")
    key_bytes = key.public_bytes()
    key_id = struct.unpack("!I", key_bytes[:4])[0]
    return {"key": key, "key_b64": key_b64, "nick": nick, "name": name, "phone": phone , "key_id": key_id}


def send_alive(user):
    details_str = f"{user['nick']}:{user['name']}:{user['phone']}"
    details_bytes = details_str.encode("utf-8")
    details = bytes([len(details_bytes)]) + details_bytes
    details_signed = user["key"].decrypt(details)
    details_b64 = base64.b64encode(details_signed).decode("utf-8")
    data = {"key_b64": user["key_b64"], "details_b64": details_b64}
    r = requests.post(ROUTER_URL + "/alive" ,  json=data)
    if r.json()["status"] != "OK":
        print(f"alive {user['nick']} FAILED: {r.json()}")
        return
    messages = r.json()["messages"]
    if messages:
        print(f"{user['nick']} got {len(messages)} messages: {messages}")

def send_plain(sender, to, text):
    text_bytes = text.encode("utf-8")
    header = struct.pack("BBB", 1, 0, len(text_bytes))
    plain2 = header+text_bytes
    plain2_b64 = base64.b64encode(plain2).decode("utf-8")
    r = requests.post(ROUTER_URL + "/plain",json={"plain2_b64": plain2_b64, "sender": sender, "to": to})
    if r.json()["status"] != "OK":
        print(f"plain from {sender} FAILED: {r.json()}")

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
        where = "local" if u["is_local"] else "radio"
        print(f"  {u['key_id']:08x}  {u['nick']:10}  {where}")


def main():
    my_users = [
        make_user("yonatan", "Yonatan", "050-1111111"),
        make_user("guy", "Guy" , "053-0876542"),
        make_user("nehorai", "Nehorai", "052-6767676"),
    ]
    while True:
        for user in my_users:
            send_alive(user)
        print_users()
        try:
            user = my_users[0]
            for user1 in my_users:
                if user != user1:
                    send_plain(user["key_id"],user1["key_id"],"hello")
                    time.sleep(1)
        except (IndexError):
            pass
        time.sleep(5)


if __name__ == "__main__":
    main()