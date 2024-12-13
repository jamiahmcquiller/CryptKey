from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from flask_socketio import SocketIO, emit
import pyotp
import qrcode
import hashlib
import os
import sqlite3
import random
import string
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import re
import hmac
from base64 import urlsafe_b64encode
from hashlib import sha256
from io import BytesIO
import base64
from flask import send_from_directory


# App setup
app = Flask(__name__)
app.secret_key = os.urandom(32)
socketio = SocketIO(app, cors_allowed_origins="*")

# SMTP Configuration (Update with your email credentials)
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587
EMAIL_ADDRESS = "cryptkeyauth@gmail.com"  # Your sending email
EMAIL_PASSWORD = "wjdn nsfq jopj iwwm"       # Use App Password if using Gmail


# Constants and globals
HMAC_KEY = os.getenv("HMAC_KEY", os.urandom(32))

# Constants and globals
HMAC_KEY = os.getenv("HMAC_KEY", os.urandom(32))
pending_approvals = {}

# Helper functions
def init_db():
    with sqlite3.connect('users.db') as conn:
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE,
                password TEXT,
                security_key_hash TEXT,
                login_key TEXT,
                totp_secret TEXT,
                email TEXT UNIQUE,  -- Make email UNIQUE
                email_code TEXT,
                verification_code TEXT      )
        """)
        cursor.execute("PRAGMA table_info(users)")
        columns = [column[1] for column in cursor.fetchall()]
        if "verification_code" not in columns:
            cursor.execute("ALTER TABLE users ADD COLUMN verification_code TEXT")
            print("Added 'verification_code' column to 'users' table.")

        if "email" not in columns:
            cursor.execute("ALTER TABLE users ADD COLUMN email TEXT")
            print("Added 'email' column to 'users' table.")

        if "email_code" not in columns:
            cursor.execute("ALTER TABLE users ADD COLUMN email_code TEXT")
            print("Added 'email_code' column to 'users' table.")
# Add phone_verification_code column if it doesn't exist
        try:
            cursor.execute("ALTER TABLE users ADD COLUMN phone_verification_code TEXT")
        except sqlite3.OperationalError:
            pass  # Column already exists, ignore error
        conn.commit()
        
def validate_input(data, pattern):
    return re.match(pattern, data) is not None

def verify_hmac(data, provided_hmac):
    message = str(data).encode('utf-8')
    calculated_hmac = hmac.new(HMAC_KEY, message, sha256).hexdigest()
    return hmac.compare_digest(provided_hmac, calculated_hmac)
# Generate verification code
def generate_verification_code(length=6):
    return ''.join(random.choices("0123456789", k=length))

# Send email
def send_email(recipient_email, code):
    sender_email = "cryptkeyauth@gmail.com"
    sender_password = "T30#SkaF6(VpGpp"  # Replace with a secure password or app-specific password
    subject = "Your CryptKey Verification Code"

    # Email message content
    body = f"Your CryptKey verification code is: {code}. Use this code to verify your login."

    # Email setup
    msg = MIMEMultipart()
    msg['From'] = sender_email
    msg['To'] = recipient_email
    msg['Subject'] = subject
    msg.attach(MIMEText(body, 'plain'))

    try:
        # SMTP server setup (Gmail example)
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(sender_email, sender_password)
        server.sendmail(sender_email, recipient_email, msg.as_string())
        server.quit()
        print("Email sent successfully!")
    except Exception as e:
        print(f"Failed to send email: {e}")

@app.route('/.well-known/pki-validation/<filename>')
def serve_validation_file(filename):
    return send_from_directory('.well-known/pki-validation', filename)


@app.route('/check_verification_status', methods=['POST'])
def check_verification_status():
    try:
        data = request.get_json(force=True)  # Forcefully parse JSON
        print(f"DEBUG: Received Payload: {data}")  # Debugging log

        email = data.get("email")
        code = data.get("code")

        if not email or not code:
            print("DEBUG: Missing email or code")  # Debug log
            return jsonify({"error": "Email and code are required", "verified": False}), 400

        with sqlite3.connect("users.db") as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT verification_code FROM users WHERE email = ?", (email,))
            stored_code = cursor.fetchone()

        if stored_code:
            print(f"DEBUG: Stored Code: {stored_code[0]}")  # Debugging stored code
            if code == stored_code[0]:
                return jsonify({"verified": True}), 200
            else:
                return jsonify({"verified": False, "error": "Invalid code"}), 400
        else:
            return jsonify({"verified": False, "error": "Email not found"}), 404
    except Exception as e:
        print(f"DEBUG: Exception: {e}")
        return jsonify({"error": "Failed to process request"}), 500

# Routes
@app.route('/', methods=["GET"])
def welcome():
    return render_template('welcome.html')

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        confirm_password = request.form.get("confirm_password")

        if not validate_input(username, r'^[a-zA-Z0-9_]{3,20}$'):
            flash("Invalid username format.", "error")
            return render_template("register.html")
        elif password != confirm_password:
            flash("Passwords do not match.", "error")
        else:
            totp_secret = pyotp.random_base32()
        try:
            with sqlite3.connect("users.db") as conn:
                cursor = conn.cursor()
                cursor.execute(
                    "INSERT INTO users (username, password, totp_secret) VALUES (?, ?, ?)",
                    (username, password, totp_secret)
                )
                conn.commit()
            flash("Registration successful! Please log in.", "success")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("Username already exists.", "error")

    return render_template("register.html")

@app.route('/help', methods=["GET"])
def help_page():
    return render_template("help.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        if not validate_input(username, r'^[a-zA-Z0-9_]{3,20}$') or not validate_input(password, r'^.{6,}$'):
            flash("Invalid credentials.", "error")
            return render_template("login.html")

        with sqlite3.connect("users.db") as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM users WHERE username = ? AND password = ?", (username, password))
            user = cursor.fetchone()

        if user:
            session["username"] = username
            print(f"DEBUG: Session created for {username}")  # Debugging session creation
            return redirect(url_for("add_device"))
        flash("Invalid username or password.", "error")

    return render_template("login.html")


@app.route("/add_device", methods=["GET"])
def add_device():
    if "username" not in session:
        return redirect(url_for("login"))
    return render_template("adddevice.html")



@app.route('/validate_email', methods=['GET', 'POST'])
def validate_email():
    if request.method == 'POST':
        username = session.get('verify_user')
        entered_code = request.form.get("code")

        if not username:
            flash("Session expired. Please try again.", "error")
            return redirect(url_for('verify_email'))

        with sqlite3.connect("users.db") as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT email_code FROM users WHERE username = ?", (username,))
            stored_code = cursor.fetchone()

        if stored_code and entered_code == stored_code[0]:
            flash("Email verification successful! You can now access your dashboard.", "success")
            session.pop('verify_user', None)
            return redirect(url_for('dashboard'))
        else:
            flash("Invalid verification code. Please try again.", "error")
    # Generate a random 6-digit verification code
    verification_code = str(random.randint(100000, 999999))

    # Store the code in the database
    with sqlite3.connect("users.db") as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO users (email, verification_code)
            VALUES (?, ?)
            ON CONFLICT(email) DO UPDATE SET verification_code=excluded.verification_code
        """, (email, verification_code))
        conn.commit()

    print(f"Stored verification code for {email}: {verification_code}")  # Debug

    return render_template('validate_email.html')

@app.route('/qr_login')
def qr_login():
    if "username" not in session:
        return redirect(url_for("login"))

    if "username" not in session:
        return redirect(url_for("login"))

    login_key = ''.join(random.choices(string.ascii_uppercase + string.digits, k=10))
    with sqlite3.connect('users.db') as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET login_key = ? WHERE username = ?", (login_key, session["username"]))
        cursor.execute("UPDATE users SET login_key = ? WHERE username = ?", (login_key, session["username"]))
        conn.commit()

    qr = qrcode.QRCode(box_size=10, border=4)
    qr.add_data(login_key)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    img_io = BytesIO()
    img.save(img_io, 'PNG')
    img_io.seek(0)
    qr_base64 = base64.b64encode(img_io.read()).decode('utf-8')

    return render_template('qr_login.html', qr_img=qr_base64)

@app.route('/cryptkey', methods=["GET", "POST"])
def cryptkey():
    """Handles approval request and monitors for approval response."""
    """Handles approval request and monitors for approval response."""
    if "username" not in session:
        return redirect(url_for("login"))

    username = session["username"]

    # Monitor pending approvals
    # Monitor pending approvals
    if request.method == "POST":
        response = pending_approvals.get(username)
        if response == "approved":
            return redirect(url_for("dashboard"))  # Redirect if approved
        elif response == "denied":
            flash("Login denied. Please try again.", "error")
            return redirect(url_for("login"))

    # Initial request triggers the notification
    # Initial request triggers the notification
    pending_approvals[username] = None
    socketio.emit("auth_request", {"username": username})
    flash("Approval request sent. Check your CryptKey app.", "info")
    return render_template("cryptkey.html")


@app.route("/cryptkey_response", methods=["POST"])
def cryptkey_response():
    data = request.json
    username = data.get("username")
    response = data.get("response")

    if not username or not response:
        return jsonify({"error": "Missing username or response"}), 400

    if username in pending_approvals:
        pending_approvals[username] = response
        print(f"Received '{response}' for user '{username}'")
        socketio.emit("auth_status", {"username": username, "response": response})
        return jsonify({"message": f"Response '{response}' received"}), 200

    return jsonify({"error": "User not found"}), 404

@socketio.on("connect")
def handle_connect():
    print("Client connected to SocketIO server.")


@socketio.on("auth_response")
def handle_auth_response(data):
    """Receive the approval/denial response from the CryptKey app."""
    username = data.get("username")
    response = data.get("response")
    print(f"Received response '{response}' for user '{username}'")
    if response in ["approved", "denied"]:
        pending_approvals[username] = response
        socketio.emit("auth_status", {"username": username, "response": response}, broadcast=True)
@app.route("/validate_code", methods=["GET"], endpoint="validate_code")
def validate_code_page():
    return render_template("validate_code.html")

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
    
# Helper: Send Email
def send_verification_email(email, code):
    try:
        subject = "Your CryptKey Verification Code"
        body = f"Your verification code is: {code}. Use it to access your dashboard."
        
        msg = MIMEText(body)
        msg["Subject"] = subject
        msg["From"] = EMAIL_ADDRESS
        msg["To"] = email

        # Connect to SMTP server
        server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
        server.starttls()
        server.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
        server.sendmail(EMAIL_ADDRESS, email, msg.as_string())
        server.quit()
        
        print(f"Verification code sent to {email}")
    except Exception as e:
        print(f"Error sending email: {e}")
        raise

# Route: Email Verification Page
@app.route("/verify_email", methods=["GET", "POST"])
def verify_email():
    if request.method == "POST":
        email = request.form.get("email")  # Fetch the email from the form
        if not email:
            flash("Email is required.", "error")
            return redirect(url_for("verify_email"))
        
        # Generate a random verification code
        verification_code = str(random.randint(100000, 999999))
        
        # Save the code to the database
        with sqlite3.connect("users.db") as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO users (email, verification_code) 
                VALUES (?, ?) 
                ON CONFLICT(email) DO UPDATE SET verification_code=excluded.verification_code
            """, (email, verification_code))
            conn.commit()
        
        # Send the email
        send_verification_email(email, verification_code)
        flash("Verification code sent to your email!", "success")
        
        # Save the email in the session for validation on the next page
        session["email"] = email
        return redirect(url_for("validate_code"))

    return render_template("verify_email.html")

@app.route('/phone_number', methods=['GET', 'POST'])
def phone_number():
    """Handles phone number-based 2FA."""
    """Handles phone number-based 2FA."""
    if "username" not in session:
        return redirect(url_for("login"))

    username = session["username"]


    username = session["username"]

    if request.method == "POST":
        phone_code = request.form.get("phone_code")

        # Simulated code for validation (replace with actual SMS-based validation logic)
        with sqlite3.connect("users.db") as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT phone_verification_code FROM users WHERE username = ?", (username,))
            user = cursor.fetchone()

        if not user:
            flash("User not found.", "error")
            return redirect(url_for("phone_number"))

        stored_code = user[0]  # Retrieve the stored verification code

        if stored_code == phone_code:
            flash("Phone verification successful!", "success")
            return redirect(url_for("dashboard"))
        else:
            flash("Invalid verification code. Please try again.", "error")

    # Simulate sending a verification code to the user's phone
    verification_code = generate_verification_code()
    with sqlite3.connect("users.db") as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET phone_verification_code = ? WHERE username = ?", (verification_code, username))
        conn.commit()

    flash("A verification code has been sent to your registered phone number.", "info")
    phone_code = request.form.get("phone_code")

        # Simulated code for validation (replace with actual SMS-based validation logic)
    with sqlite3.connect("users.db") as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT phone_verification_code FROM users WHERE username = ?", (username,))
        user = cursor.fetchone()

        if not user:
            flash("User not found.", "error")
            return redirect(url_for("phone_number"))

        stored_code = user[0]  # Retrieve the stored verification code

        if stored_code == phone_code:
            flash("Phone verification successful!", "success")
            return redirect(url_for("dashboard"))
        else:
            flash("Invalid verification code. Please try again.", "error")

    # Simulate sending a verification code to the user's phone
    verification_code = generate_verification_code()
    with sqlite3.connect("users.db") as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET phone_verification_code = ? WHERE username = ?", (verification_code, username))
        conn.commit()

    flash("A verification code has been sent to your registered phone number.", "info")
    return render_template('phone_number.html')

def generate_verification_code(length=6):
    """Generates a random numeric verification code."""
    return ''.join(random.choices(string.digits, k=length))

def generate_verification_code(length=6):
    """Generates a random numeric verification code."""
    return ''.join(random.choices(string.digits, k=length))
@app.route('/touchid', methods=['GET', 'POST'])
def touchid():
    if "username" not in session:
        flash("You need to log in first.", "error")
        flash("You need to log in first.", "error")
        return redirect(url_for("login"))


    if request.method == "POST":
        touchid_code = request.form.get("touchid_code")  # Placeholder for a biometric or Touch ID code

        # Simulate validation logic for Touch ID
        if touchid_code == "123456":  # Replace this with actual validation logic
            flash("Touch ID authentication successful!", "success")
        touchid_code = request.form.get("touchid_code")  # Placeholder for a biometric or Touch ID code

        # Simulate validation logic for Touch ID
        if touchid_code == "123456":  # Replace this with actual validation logic
            flash("Touch ID authentication successful!", "success")
            return redirect(url_for("dashboard"))
        else:
            flash("Invalid Touch ID verification.", "error")


    return render_template('touchid.html')


@app.route("/dashboard", methods=["GET"])
def dashboard():
    if "username" not in session:
        return redirect(url_for("login"))
    return "<h1>Welcome to your dashboard! WebAuthn authentication was successful.</h1>"

@app.route("/logout")
def logout():
    session.pop("username", None)
    flash("Logged out successfully.", "success")
    return redirect(url_for("login"))

# Main block
if __name__ == "__main__":
    init_db()
    socketio.run(app, port=8080, debug=True)

