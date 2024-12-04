from flask import Flask, render_template, request, redirect, url_for, session, send_file, flash, jsonify
from flask_socketio import SocketIO, emit
import pyotp
import qrcode
import hashlib
from io import BytesIO
import base64
import os
import sqlite3
import random
import string
from webauthn import WebAuthnServer, WebAuthnCredential
from webauthn.helpers import get_attestation_object, get_authentication_object
import json

app = Flask(__name__)
app.secret_key = os.urandom(32)
socketio = SocketIO(app)

pending_approvals = {}

# Initialize WebAuthn server and configuration
webauthn_server = WebAuthnServer(
    rp_name="Flask WebAuthn",
    rp_id="localhost",
    origin="http://localhost:8080"
)

def init_db():
    with sqlite3.connect('users.db') as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE,
                password TEXT DEFAULT NULL,
                security_key_hash TEXT,
                login_key TEXT,
                webauthn_credential_id TEXT
            )
        """)
        # Check if 'login_key' column exists and add it if not
        cursor.execute("PRAGMA table_info(users)")
        columns = [column[1] for column in cursor.fetchall()]
        if "login_key" not in columns:
            cursor.execute("ALTER TABLE users ADD COLUMN login_key TEXT DEFAULT NULL")
        conn.commit()

        # Example dynamic update of login_key for a user (dynamic username needed here)
        cursor.execute("UPDATE users SET login_key = ? WHERE username = ?", ("test_key", "123"))
        conn.commit()

        @app.route('/',methods=["GET"])
        def welcome():
            return render_template('welcome.html')

# User Login
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        # Check credentials
        connection = sqlite3.connect("users.db")
        cursor = connection.cursor()
        cursor.execute("SELECT * FROM users WHERE username = ? AND password = ?", (username, password))
        user = cursor.fetchone()
        connection.close()

        if user:
            session["username"] = username
            return redirect(url_for("add_device"))  # Redirect to 'add_device' page
        else:
            flash("Invalid username or password.", "error")

    return render_template("login.html")

@app.route("/add_device", methods=["GET"])
def add_device():
    if "username" not in session:
        return redirect(url_for("login"))
    return render_template("adddevice.html")

@app.route('/qr_login')
def qr_login():
    login_key = ''.join(random.choices(string.ascii_uppercase + string.digits, k=10))

    # Store the login key in the database (make this dynamic)
    with sqlite3.connect('users.db') as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET login_key = ? WHERE username = ?", (login_key, "example_user"))
        conn.commit()

    # Generate the QR code
    qr = qrcode.QRCode(version=1, error_correction=qrcode.constants.ERROR_CORRECT_L, box_size=10, border=4)
    qr.add_data(login_key)
    qr.make(fit=True)

    img = qr.make_image(fill_color="black", back_color="white")
    img_io = io.BytesIO()
    img.save(img_io, 'PNG')
    img_io.seek(0)
    qr_base64 = base64.b64encode(img_io.read()).decode('utf-8')

    return render_template('qr_login.html', qr_img=qr_base64)


# CryptKey Authentication
@app.route("/cryptkey", methods=["GET", "POST"])
def cryptkey():
    if "username" not in session:
        return redirect(url_for("login"))

    username = session["username"]

    if request.method == "POST":
        # Handle approval or denial from the CryptKey app
        approval_status = pending_approvals.get(username)
        if approval_status == "approved":
            pending_approvals.pop(username, None)
            return redirect(url_for("dashboard"))
        elif approval_status == "denied":
            pending_approvals.pop(username, None)
            flash("Login denied.", "error")
        else:
            flash("Waiting for approval...", "info")
        return render_template("cryptkey_waiting.html")

    # Simulate sending a notification
    pending_approvals[username] = None
    flash("Notification sent. Please approve on your CryptKey app.", "info")
    return render_template("cryptkey.html")

# CryptKey Response
@socketio.on("auth_response")
def handle_auth_response(data):
    username = data.get("username")
    response = data.get("response")

    if username in pending_approvals:
        pending_approvals[username] = response
        emit("auth_status", {"username": username, "response": response}, broadcast=True)

# Security Key
@app.route("/security_key", methods=["GET", "POST"])
def security_key():
    if request.method == "POST":
        key = request.form.get("security_key")
        username = session.get("username")

        connection = sqlite3.connect("users.db")
        cursor = connection.cursor()
        cursor.execute("SELECT totp_secret FROM users WHERE username = ?", (username,))
        user = cursor.fetchone()
        connection.close()

        if not user:
            flash("User not found.", "error")
            return redirect(url_for("security_key"))

        totp = pyotp.TOTP(user[0])
        if totp.verify(key):
            return redirect(url_for("dashboard"))
        else:
            flash("Invalid security key.", "error")

    return render_template("security_key.html")

@app.route('/validate_security_key', methods=['POST'])
def validate_security_key():
    try:
        data = request.get_json()
        print("Incoming data for Security Key validation:", data)  # Debugging log

        if not data or 'username' not in data or 'security_key' not in data:
            return jsonify({"error": "Invalid request format"}), 400

        username = data['username']
        security_key = data['security_key']

        # Validate the security key
        conn = sqlite3.connect('users.db')
        cursor = conn.cursor()
        cursor.execute("SELECT security_key_hash FROM users WHERE username = ?", (username,))
        result = cursor.fetchone()
        conn.close()

        if result:
            stored_hash = result[0]
            entered_hash = hashlib.sha256(security_key.encode()).hexdigest()
            if entered_hash == stored_hash:
                return jsonify({"message": "Validation successful", "redirect_url": "/dashboard"}), 200
            else:
                return jsonify({"error": "Invalid security key"}), 401
        else:
            return jsonify({"error": "User not found"}), 404
    except Exception as e:
        print("Exception occurred in /validate_security_key:", e)
        return jsonify({"error": "An unexpected server error occurred"}), 500
@app.route('/generate_qr', methods=['POST'])
def generate_qr():
    data = request.get_json()
    username = data.get('username')
    if not username:
        return jsonify({"error": "Username is required"}), 400

    # Generate a random login key
    login_key = pyotp.random_base32()
    print("Generated login_key:", login_key)

    conn = sqlite3.connect('users.db')
    cursor = conn.cursor()
    try:
        # Check if user exists
        cursor.execute("SELECT username FROM users WHERE username = ?", (username,))
        user = cursor.fetchone()
        if not user:
            print("User not found:", username)
            return jsonify({"error": "User not found"}), 404

        # Update the login key for the user
        cursor.execute("UPDATE users SET login_key = ? WHERE username = ?", (login_key, username))
        conn.commit()
        print("Database updated with new login_key for user:", username)
    except sqlite3.Error as e:
        print("Database Error:", e)
        return jsonify({"error": "Database error occurred"}), 500
    finally:
        conn.close()

    # Generate the QR code
    qr = qrcode.QRCode()
    qr.add_data(login_key)
    qr.make(fit=True)
    img = qr.make_image(fill='black', back_color='white')

    # Convert the QR code to base64
    buffered = io.BytesIO()
    img.save(buffered, format="PNG")
    qr_img_base64 = base64.b64encode(buffered.getvalue()).decode()

    return jsonify({"qr_img": qr_img_base64, "login_key": login_key}), 200

@app.route('/validate_qr', methods=['POST'])
def validate_qr():
    data = request.get_json()
    print(f"Incoming data for QR validation: {data}")  # Debugging log

    if not data or 'username' not in data or 'login_key' not in data:
        return jsonify({"error": "Invalid request format"}), 400

    username = data['username']
    login_key = data['login_key']

    conn = sqlite3.connect('users.db')
    cursor = conn.cursor()
    cursor.execute("SELECT login_key FROM users WHERE username = ?", (username,))
    result = cursor.fetchone()
    conn.close()

    print(f"Database value for login_key: {result}")  # Debugging log

    if result and result[0] == login_key:
        return jsonify({"message": "Login successful", "redirect_url": "http://127.0.0.1:8080/dashboard"}), 200
    else:
        return jsonify({"error": "Invalid login key"}), 401

@app.route('/phone_number', methods=['GET', 'POST'])
def phone_number():
    if "username" not in session:
        return redirect(url_for("login"))
    if request.method == "POST":
        # Handle phone number 2FA logic here
        phone_code = request.form.get("phone_code")  # Example for verification code
        # Add validation logic here
    return render_template('phone_number.html')
@app.route('/touchid', methods=['GET', 'POST'])
def touchid():
    if "username" not in session:
        return redirect(url_for("login"))
    if request.method == "POST":
        # Handle Touch ID 2FA logic here
        touchid_code = request.form.get("touchid_code")  # Example for verification code
        # Add validation logic here
        if touchid_code == "123456":  # Replace with real validation
            return redirect(url_for("dashboard"))
        else:
            flash("Invalid Touch ID verification.", "error")
    return render_template('touchid.html')



# User Registration
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        confirm_password = request.form.get("confirm_password")

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return render_template("register.html")

        totp_secret = pyotp.random_base32()
        try:
            with sqlite3.connect("users.db") as connection:
                cursor = connection.cursor()
                cursor.execute(
                    "INSERT INTO users (username, password, totp_secret) VALUES (?, ?, ?)",
                    (username, password, totp_secret),
                )
                connection.commit()
            flash("Registration successful! Please log in.", "success")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("Username already exists.", "error")
            return render_template("register.html")

    return render_template("register.html")

# WebAuthn Registration (Create Credential)
@app.route("/webauthn/register", methods=["GET", "POST"])
def webauthn_register():
    if request.method == "POST":
        username = request.form["username"]
        user = get_user_by_username(username)

        if not user:
            flash("User not found.", "error")
            return redirect(url_for("login"))

        # Create WebAuthn registration options
        challenge = webauthn_server.start_registration(
            user_id=user['id'],
            username=username
        )
        session["challenge"] = challenge
        return render_template("webauthn_register.html", challenge=challenge)

    return render_template("webauthn_register.html")

# WebAuthn Credential Creation
@app.route("/webauthn/register/finish", methods=["POST"])
def webauthn_register_finish():
    data = request.form
    challenge = session.get("challenge")

    if not challenge:
        flash("No WebAuthn challenge found.", "error")
        return redirect(url_for("webauthn_register"))

    # Verify the credential response from the client
    credential = webauthn_server.finish_registration(
        challenge=challenge,
        credential_data=json.loads(data["credential_data"])
    )

    # Save WebAuthn credential to database
    with sqlite3.connect('users.db') as conn:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE users SET webauthn_credential_id = ? WHERE username = ?",
            (credential.id, data["username"])
        )
        conn.commit()

    flash("WebAuthn registration successful!", "success")
    return redirect(url_for("login"))

# WebAuthn Authentication (Start)
@app.route("/webauthn/authenticate", methods=["GET", "POST"])
def webauthn_authenticate():
    if request.method == "POST":
        username = request.form["username"]
        user = get_user_by_username(username)

        if not user:
            flash("User not found.", "error")
            return redirect(url_for("login"))

        # Start WebAuthn authentication process
        challenge = webauthn_server.start_authentication(user_id=user['id'], username=username)
        session["challenge"] = challenge
        return render_template("webauthn_authenticate.html", challenge=challenge)

    return render_template("webauthn_authenticate.html")

# WebAuthn Authentication (Finish)
@app.route("/webauthn/authenticate/finish", methods=["POST"])
def webauthn_authenticate_finish():
    data = request.form
    challenge = session.get("challenge")

    if not challenge:
        flash("No WebAuthn challenge found.", "error")
        return redirect(url_for("webauthn_authenticate"))

    # Verify authentication response
    user = get_user_by_username(data["username"])

    if not user:
        flash("User not found.", "error")
        return redirect(url_for("login"))

    credential = webauthn_server.finish_authentication(
        challenge=challenge,
        credential_data=json.loads(data["credential_data"]),
        user_id=user['id']
    )

    flash("WebAuthn authentication successful!", "success")
    return redirect(url_for("dashboard"))

# Helper to get user from database
def get_user_by_username(username):
    with sqlite3.connect("users.db") as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
        user = cursor.fetchone()
        if user:
            return {
                'id': user[0],
                'username': user[1]
            }
        return None

# Dashboard
@app.route("/dashboard", methods=["GET"])
def dashboard():
    if "username" not in session:
        return redirect(url_for("login"))
    return "<h1>Welcome to your dashboard! WebAuthn authentication was successful.</h1>"

# Logout
@app.route("/logout")
def logout():
    session.pop("username", None)
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))

# Initialize Database and WebAuthn
if __name__ == "__main__":
    init_db()
    socketio.run(app, port=8080, debug=True)
