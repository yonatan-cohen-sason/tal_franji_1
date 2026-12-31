import os
import re
import uuid
import json
import hashlib
import logging
import portalocker
from flask import Flask, request, redirect, url_for, make_response, render_template_string

# Set up basic logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("fe_sample")

app = Flask(__name__)

CONSTANT_SALT = "LoRaTextConstantSalt"
DATA_DIR = "data"
USERS_FILE = os.path.join(DATA_DIR, "users.json")
RECIPIENTS = ["Alice", "Bob", "Charlie", "Dave"]

def hash_password(password):
    hasher = hashlib.md5()
    hasher.update((password + CONSTANT_SALT).encode("utf-8"))
    return hasher.hexdigest()

def verify_user(username, password):
    if not os.path.exists(USERS_FILE):
        return False
    
    try:
        with portalocker.Lock(USERS_FILE, mode="r", flags=portalocker.LOCK_SH) as f:
            users = json.load(f)
    except (json.JSONDecodeError, ValueError, Exception):
        users = {}
            
    stored_hash = users.get(username)
    if not stored_hash:
        return False
    
    return stored_hash == hash_password(password)

def read_session(session_id):
    if not session_id:
        return None
    # Sanitize session_id to prevent directory traversal using regex
    session_id_clean = re.sub(r"[^a-zA-Z0-9-]", "", session_id)
    session_file = os.path.join(DATA_DIR, f"cookie_{session_id_clean}.json")
    if not os.path.exists(session_file):
        return None
    
    try:
        with portalocker.Lock(session_file, mode="r", flags=portalocker.LOCK_SH) as f:
            return json.load(f)
    except (json.JSONDecodeError, ValueError, Exception):
        return None

def write_session(session_id, data):
    os.makedirs(DATA_DIR, exist_ok=True)
    session_id_clean = re.sub(r"[^a-zA-Z0-9-]", "", session_id)
    session_file = os.path.join(DATA_DIR, f"cookie_{session_id_clean}.json")
    try:
        with portalocker.Lock(session_file, mode="w", flags=portalocker.LOCK_EX) as f:
            json.dump(data, f, indent=4)
    except Exception:
        pass

def delete_session_file(session_id):
    if not session_id:
        return
    session_id_clean = re.sub(r"[^a-zA-Z0-9-]", "", session_id)
    session_file = os.path.join(DATA_DIR, f"cookie_{session_id_clean}.json")
    if os.path.exists(session_file):
        try:
            os.remove(session_file)
        except OSError:
            pass

# Inline HTML Templates
LOGIN_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>LoRaText - Login</title>
    <style>
        body {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            background-color: #f5f7fb;
            color: #333;
            display: flex;
            align-items: center;
            justify-content: center;
            height: 100vh;
            margin: 0;
        }
        .card {
            background: #ffffff;
            padding: 2.5rem;
            border-radius: 8px;
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
            width: 100%;
            max-width: 400px;
        }
        h2 {
            margin-top: 0;
            margin-bottom: 1.5rem;
            color: #1a1a1a;
            font-weight: 600;
            text-align: center;
        }
        .form-group {
            margin-bottom: 1.25rem;
        }
        label {
            display: block;
            margin-bottom: 0.5rem;
            font-weight: 500;
            font-size: 0.9rem;
            color: #555;
        }
        input[type="text"], input[type="password"] {
            width: 100%;
            padding: 0.75rem;
            border: 1px solid #ddd;
            border-radius: 4px;
            font-size: 1rem;
            box-sizing: border-box;
            transition: border-color 0.2s;
        }
        input[type="text"]:focus, input[type="password"]:focus {
            border-color: #0066cc;
            outline: none;
        }
        button {
            width: 100%;
            padding: 0.75rem;
            background-color: #0066cc;
            color: #fff;
            border: none;
            border-radius: 4px;
            font-size: 1rem;
            font-weight: 600;
            cursor: pointer;
            transition: background-color 0.2s;
            margin-top: 0.5rem;
        }
        button:hover {
            background-color: #0052a3;
        }
        .error {
            background-color: #ffeef0;
            color: #d73a49;
            padding: 0.75rem;
            border-radius: 4px;
            margin-bottom: 1.25rem;
            font-size: 0.9rem;
            border: 1px solid #ffd8dc;
            text-align: center;
        }
    </style>
</head>
<body>
    <div class="card">
        <h2>LoRaText Login</h2>
        {% if error %}
            <div class="error">{{ error }}</div>
        {% endif %}
        <form method="POST">
            <div class="form-group">
                <label for="username">Username</label>
                <input type="text" id="username" name="username" required autofocus>
            </div>
            <div class="form-group">
                <label for="password">Password</label>
                <input type="password" id="password" name="password" required>
            </div>
            <button type="submit">Sign In</button>
        </form>
    </div>
</body>
</html>
"""

DASHBOARD_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>LoRaText - Send Message</title>
    <style>
        body {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            background-color: #f5f7fb;
            color: #333;
            display: flex;
            align-items: center;
            justify-content: center;
            height: 100vh;
            margin: 0;
        }
        .card {
            background: #ffffff;
            padding: 2.5rem;
            border-radius: 8px;
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
            width: 100%;
            max-width: 500px;
        }
        .header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 1px solid #eee;
            padding-bottom: 1rem;
            margin-bottom: 1.5rem;
        }
        h2 {
            margin: 0;
            color: #1a1a1a;
            font-weight: 600;
            font-size: 1.25rem;
        }
        .logout-btn {
            font-size: 0.9rem;
            color: #0066cc;
            text-decoration: none;
            font-weight: 500;
        }
        .logout-btn:hover {
            text-decoration: underline;
        }
        .form-group {
            margin-bottom: 1.25rem;
        }
        label {
            display: block;
            margin-bottom: 0.5rem;
            font-weight: 500;
            font-size: 0.9rem;
            color: #555;
        }
        select, input[type="text"] {
            width: 100%;
            padding: 0.75rem;
            border: 1px solid #ddd;
            border-radius: 4px;
            font-size: 1rem;
            box-sizing: border-box;
            background-color: #fff;
            transition: border-color 0.2s;
        }
        select:focus, input[type="text"]:focus {
            border-color: #0066cc;
            outline: none;
        }
        button {
            width: 100%;
            padding: 0.75rem;
            background-color: #28a745;
            color: #fff;
            border: none;
            border-radius: 4px;
            font-size: 1rem;
            font-weight: 600;
            cursor: pointer;
            transition: background-color 0.2s;
            margin-top: 0.5rem;
        }
        button:hover {
            background-color: #218838;
        }
        .success-msg {
            background-color: #d4edda;
            color: #155724;
            padding: 0.75rem;
            border-radius: 4px;
            margin-bottom: 1.25rem;
            font-size: 0.9rem;
            border: 1px solid #c3e6cb;
            text-align: center;
        }
        .notifications {
            background-color: #e9ecef;
            color: #495057;
            padding: 0.75rem;
            border-radius: 4px;
            margin-bottom: 1.25rem;
            font-size: 0.9rem;
            border: 1px solid #ced4da;
            font-weight: 500;
        }
        #notification-text {
            font-weight: 600;
            color: #0066cc;
        }
    </style>
</head>
<body>
    <div class="card">
        <div class="header">
            <h2>Welcome, <strong>{{ username }}</strong></h2>
            <a href="/logout" class="logout-btn">Log Out</a>
        </div>
        
        {% if success %}
            <div class="success-msg">Message sent successfully!</div>
        {% endif %}

        <div class="notifications">
            Notifications: <span id="notification-text">Checking...</span>
        </div>

        <form method="POST">
            <div class="form-group">
                <label for="to_user">To:</label>
                <select id="to_user" name="to_user" required>
                    {% for recipient in recipients %}
                        <option value="{{ recipient }}">{{ recipient }}</option>
                    {% endfor %}
                </select>
            </div>
            <div class="form-group">
                <label for="message">Message:</label>
                <input type="text" id="message" name="message" placeholder="Type your message here..." required autofocus>
            </div>
            <button type="submit">Send Message</button>
        </form>
    </div>

    <script>
        function checkAlive() {
            fetch('/alive')
                .then(response => {
                    if (response.status === 401) {
                        // Session expired or invalid - redirect to login
                        window.location.href = '/login';
                        return;
                    }
                    return response.text();
                })
                .then(text => {
                    if (text) {
                        document.getElementById('notification-text').innerText = text;
                    }
                })
                .catch(err => {
                    console.error('Error fetching alive status:', err);
                    document.getElementById('notification-text').innerText = 'Connection error';
                });
        }
        
        // Check immediately on load, then poll every 30 seconds
        checkAlive();
        setInterval(checkAlive, 30000);
    </script>
</body>
</html>
"""

@app.route("/", methods=["GET", "POST"])
def index():
    session_id = request.cookies.get("session_id")
    session_data = read_session(session_id)
    
    if not session_data:
        # Not logged in - redirect to login
        return redirect(url_for("login"))
    
    username = session_data.get("username")
    success = False
    
    if request.method == "POST":
        recipient = request.form.get("to_user")
        message_body = request.form.get("message")
        
        # Log the message action
        logger.info(f"ACTION_LOG: User '{username}' sent message to '{recipient}': {message_body}")
        print(f"ACTION_LOG: User '{username}' sent message to '{recipient}': {message_body}", flush=True)
        success = True
        
    return render_template_string(
        DASHBOARD_TEMPLATE,
        username=username,
        recipients=RECIPIENTS,
        success=success
    )

@app.route("/alive")
def alive():
    session_id = request.cookies.get("session_id")
    session_data = read_session(session_id)
    if not session_data:
        return "Unauthorized", 401
    return "no messages"

@app.route("/login", methods=["GET", "POST"])
def login():
    # If already logged in, redirect to index
    session_id = request.cookies.get("session_id")
    if read_session(session_id):
        return redirect(url_for("index"))
        
    error = None
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        
        if verify_user(username, password):
            # Create session
            new_session_id = str(uuid.uuid4())
            write_session(new_session_id, {"username": username})
            
            # Redirect to home with cookie set
            response = make_response(redirect(url_for("index")))
            # Using standard session cookie (session duration)
            response.set_cookie("session_id", new_session_id, httponly=True)
            return response
        else:
            error = "Invalid username or password"
            
    return render_template_string(LOGIN_TEMPLATE, error=error)

@app.route("/logout")
def logout():
    session_id = request.cookies.get("session_id")
    if session_id:
        delete_session_file(session_id)
    response = make_response(redirect(url_for("login")))
    response.delete_cookie("session_id")
    return response

if __name__ == "__main__":
    # Ensure data dir exists
    os.makedirs(DATA_DIR, exist_ok=True)
    app.run(host="0.0.0.0", port=9090, debug=True)
