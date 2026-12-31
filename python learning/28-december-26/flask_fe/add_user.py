import os
import sys
import json
import hashlib
import portalocker

CONSTANT_SALT = "LoRaTextConstantSalt"
DATA_DIR = "data"
USERS_FILE = os.path.join(DATA_DIR, "users.json")

def hash_password(password):
    hasher = hashlib.md5()
    hasher.update((password + CONSTANT_SALT).encode("utf-8"))
    return hasher.hexdigest()

def add_or_update_user(username, password):
    os.makedirs(DATA_DIR, exist_ok=True)
    
    # Open 'a+' so that we don't truncate on open, preventing empty reads by others
    with open(USERS_FILE, "a+") as f:
        portalocker.lock(f, portalocker.LOCK_EX)
        try:
            f.seek(0)
            content = f.read().strip()
            if content:
                users = json.loads(content)
            else:
                users = {}
            
            users[username] = hash_password(password)
            
            f.seek(0)
            f.truncate()
            json.dump(users, f, indent=4)
        finally:
            portalocker.unlock(f)

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python add_user.py <username> <password>", file=sys.stderr)
        sys.exit(1)
    
    username_arg = sys.argv[1]
    password_arg = sys.argv[2]
    add_or_update_user(username_arg, password_arg)
    print(f"User '{username_arg}' successfully added/updated.")
