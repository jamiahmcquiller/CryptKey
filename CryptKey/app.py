from flask import Flask, render_template, request, redirect, url_for, session, send_file, flash
import pyotp
import qrcode
from io import BytesIO
import os
import sqlite3

app = Flask(__name__)
app.secret_key = os.urandom(32)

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

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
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

@app.route("/add_device", methods=["GET"])
def add_device():
    if "username" not in session:
        return redirect(url_for("login"))
    return render_template("adddevice.html")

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

@app.route("/verify_2fa", methods=["GET", "POST"])
def verify_2fa():
    if request.method == "POST":
        username = session.get("username")
        if not username:
            return redirect(url_for("login"))

        verification_code = request.form.get("verification_code")

        connection = sqlite3.connect("users.db")
        cursor = connection.cursor()
        cursor.execute("SELECT totp_secret FROM users WHERE username = ?", (username,))
        user = cursor.fetchone()
        connection.close()

        if not user:
            return "User not found", 404

        totp_secret = user[0]
        totp = pyotp.TOTP(totp_secret)

        if totp.verify(verification_code):
            return redirect(url_for("dashboard"))
        else:
            flash("Invalid verification code.", "error")

    return render_template("verify_2fa.html")

@app.route("/dashboard", methods=["GET"])
def dashboard():
    if "username" not in session:
        return redirect(url_for("login"))
    return "<h1>Welcome to your dashboard! 2FA was successful.</h1>"

@app.route("/logout")
def logout():
    session.pop("username", None)
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))

if __name__ == "__main__":
    init_db()
    app.run(port=8080, debug=True)
