from flask import Flask, render_template, request, redirect, url_for, session, send_file, flash, jsonify
from flask_socketio import SocketIO, emit
import pyotp
import qrcode
import hashlib
from io import BytesIO
import os
import sqlite3
import random
import string

app = Flask(__name__)
app.secret_key = os.urandom(32)
socketio = SocketIO(app)

pending_approvals = {}

def init_db():
    """Initialize the database and create tables if they don't exist."""
    connection = sqlite3.connect("users.db")
    cursor = connection.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            totp_secret TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    connection.commit()
    connection.close()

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
            connection = sqlite3.connect("users.db")
            cursor = connection.cursor()
            cursor.execute(
                "INSERT INTO users (username, password, totp_secret) VALUES (?, ?, ?)",
                (username, password, totp_secret),
            )
            connection.commit()
            connection.close()
            flash("Registration successful! Please log in.", "success")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("Username already exists.", "error")
            return render_template("register.html")

    return render_template("register.html")

# User Login
@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        connection = sqlite3.connect("users.db")
        cursor = connection.cursor()
        cursor.execute("SELECT * FROM users WHERE username = ? AND password = ?", (username, password))
        user = cursor.fetchone()
        connection.close()

        if user:
            session["username"] = username
            return redirect(url_for("add_device"))
        else:
            flash("Invalid username or password.", "error")

    return render_template("login.html")

# Add Device
@app.route("/add_device", methods=["GET"])
def add_device():
    if "username" not in session:
        return redirect(url_for("login"))
    return render_template("adddevice.html")

# QR Code Login
@app.route("/qr_login", methods=["GET", "POST"])
def qr_login():
    if "username" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":
        otp = request.form.get("otp")
        username = session["username"]

        connection = sqlite3.connect("users.db")
        cursor = connection.cursor()
        cursor.execute("SELECT totp_secret FROM users WHERE username = ?", (username,))
        user = cursor.fetchone()
        connection.close()

        if not user:
            flash("User not found.", "error")
            return redirect(url_for("qr_login"))

        totp = pyotp.TOTP(user[0])
        if totp.verify(otp):
            flash("QR Code validated successfully!", "success")
            return redirect(url_for("dashboard"))
        else:
            flash("Invalid code. Please try again.", "error")

    # Generate a QR token for the browser
    username = session["username"]
    connection = sqlite3.connect("users.db")
    cursor = connection.cursor()
    cursor.execute("SELECT totp_secret FROM users WHERE username = ?", (username,))
    user = cursor.fetchone()
    connection.close()

    if not user:
        return "User not found", 404

    totp_secret = user[0]
    totp = pyotp.TOTP(totp_secret)
    uri = totp.provisioning_uri(name=username, issuer_name="CryptKey")

    qr = qrcode.make(uri)
    qr_img = BytesIO()
    qr.save(qr_img, "PNG")
    qr_img.seek(0)
    return render_template("qr_login.html", qr_img=qr_img)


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

# Generate QR Code for TOTP
@app.route("/generate_qr")
def generate_qr():
    if "username" not in session:
        return redirect(url_for("login"))

    username = session["username"]
    connection = sqlite3.connect("users.db")
    cursor = connection.cursor()
    cursor.execute("SELECT totp_secret FROM users WHERE username = ?", (username,))
    user = cursor.fetchone()
    connection.close()

    if not user:
        return "User not found", 404

    totp_secret = user[0]
    totp = pyotp.TOTP(totp_secret)
    uri = totp.provisioning_uri(name=username, issuer_name="CryptKey")

    qr = qrcode.make(uri)
    qr_img = BytesIO()
    qr.save(qr_img, "PNG")
    qr_img.seek(0)
    return send_file(qr_img, mimetype="image/png")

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

@app.route('/validate_key', methods=['POST'])
def validate_key():
    data = request.get_json()
    if not data or 'username' not in data or 'security_key' not in data:
        return jsonify({"error": "Invalid request format"}), 400

    username = data['username']
    security_key = data['security_key']

    # Database connection and validation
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


# Dashboard
@app.route("/dashboard", methods=["GET"])
def dashboard():
    if "username" not in session:
        return redirect(url_for("login"))
    return "<h1>Welcome to your dashboard! 2FA was successful.</h1>"

# Logout
@app.route("/logout")
def logout():
    session.pop("username", None)
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))

if __name__ == "__main__":
    init_db()
    socketio.run(app, port=8080, debug=True)
