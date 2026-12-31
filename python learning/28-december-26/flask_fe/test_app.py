import os
import shutil
import tempfile
import pytest
import add_user
import flask_fe

@pytest.fixture
def temp_data_dir():
    # Set up a temporary directory for data storage during tests
    temp_dir = tempfile.mkdtemp()
    
    # Store original values
    orig_app_data_dir = flask_fe.DATA_DIR
    orig_app_users_file = flask_fe.USERS_FILE
    orig_add_user_data_dir = add_user.DATA_DIR
    orig_add_user_users_file = add_user.USERS_FILE
    
    # Apply monkeypatches
    flask_fe.DATA_DIR = temp_dir
    flask_fe.USERS_FILE = os.path.join(temp_dir, "users.json")
    add_user.DATA_DIR = temp_dir
    add_user.USERS_FILE = os.path.join(temp_dir, "users.json")
    
    yield temp_dir
    
    # Restore original values
    flask_fe.DATA_DIR = orig_app_data_dir
    flask_fe.USERS_FILE = orig_app_users_file
    add_user.DATA_DIR = orig_add_user_data_dir
    add_user.USERS_FILE = orig_add_user_users_file
    
    # Clean up directory
    shutil.rmtree(temp_dir, ignore_errors=True)

@pytest.fixture
def client():
    # Configure app for testing
    flask_fe.app.config["TESTING"] = True
    with flask_fe.app.test_client() as client:
        yield client

def test_add_user_cli(temp_data_dir):
    # Test that a user can be successfully added and their hash is stored
    username = "teststudent"
    password = "securepassword123"
    
    add_user.add_or_update_user(username, password)
    
    # Verify the file was created and contains the correct hashed password
    assert os.path.exists(flask_fe.USERS_FILE)
    with open(flask_fe.USERS_FILE, "r") as f:
        import json
        users = json.load(f)
        assert username in users
        assert users[username] == flask_fe.hash_password(password)

def test_login_failed(temp_data_dir, client):
    # Test logging in when user doesn't exist or password is wrong
    
    # Try logging in when no user is present in system
    response = client.post("/login", data={"username": "alice", "password": "wrongpassword"})
    assert b"Invalid username or password" in response.data
    
    # Create a user
    add_user.add_or_update_user("alice", "password123")
    
    # Try logging in with wrong password
    response = client.post("/login", data={"username": "alice", "password": "wrongpassword"})
    assert b"Invalid username or password" in response.data

def test_login_success_and_logout(temp_data_dir, client):
    # Create user
    username = "bob"
    password = "bobspassword"
    add_user.add_or_update_user(username, password)
    
    # Post credentials
    response = client.post("/login", data={"username": username, "password": password})
    
    # Successful login redirects to index
    assert response.status_code == 302
    assert response.headers["Location"] == "/"
    
    # Check that session cookie exists
    cookie_header = response.headers.get("Set-Cookie")
    assert "session_id=" in cookie_header
    
    # Extract session_id
    import re
    match = re.search(r"session_id=([^;]+)", cookie_header)
    assert match is not None
    session_id = match.group(1)
    
    # Verify cookie JSON file exists in data folder
    session_file_path = os.path.join(temp_data_dir, f"cookie_{session_id}.json")
    assert os.path.exists(session_file_path)
    
    with open(session_file_path, "r") as f:
        import json
        sess_data = json.load(f)
        assert sess_data["username"] == username
        
    # Get index page using the cookie
    client.set_cookie("session_id", session_id)
    index_response = client.get("/")
    assert index_response.status_code == 200
    assert b"Welcome, <strong>bob</strong>" in index_response.data
    
    # Logout
    logout_response = client.get("/logout")
    assert logout_response.status_code == 302
    assert logout_response.headers["Location"] == "/login"
    
    # Verify cookie JSON file is deleted
    assert not os.path.exists(session_file_path)

def test_unauthenticated_redirect(temp_data_dir, client):
    # Getting root page without a cookie redirects to login
    response = client.get("/")
    assert response.status_code == 302
    assert response.headers["Location"] == "/login"

def test_submit_message(temp_data_dir, client, caplog):
    # Log in a user
    username = "charlie"
    add_user.add_or_update_user(username, "pass")
    
    response = client.post("/login", data={"username": username, "password": "pass"})
    cookie_header = response.headers.get("Set-Cookie")
    import re
    match = re.search(r"session_id=([^;]+)", cookie_header)
    session_id = match.group(1)
    client.set_cookie("session_id", session_id)
    
    # Post a message
    with caplog.at_level("INFO"):
        post_response = client.post("/", data={"to_user": "Dave", "message": "Hello Dave!"})
        
    assert post_response.status_code == 200
    assert b"Message sent successfully!" in post_response.data
    
    # Verify log output was written
    assert any(
        f"ACTION_LOG: User 'charlie' sent message to 'Dave': Hello Dave!" in record.message
        for record in caplog.records
    )

def test_alive_unauthenticated(temp_data_dir, client):
    # Polling without login should return 401 Unauthorized
    response = client.get("/alive")
    assert response.status_code == 401

def test_alive_authenticated(temp_data_dir, client):
    # Log in a user
    username = "david"
    add_user.add_or_update_user(username, "pwd")
    
    response = client.post("/login", data={"username": username, "password": "pwd"})
    cookie_header = response.headers.get("Set-Cookie")
    import re
    match = re.search(r"session_id=([^;]+)", cookie_header)
    session_id = match.group(1)
    client.set_cookie("session_id", session_id)
    
    # Polling should return 'no messages' with 200 OK
    alive_response = client.get("/alive")
    assert alive_response.status_code == 200
    assert alive_response.data == b"no messages"
