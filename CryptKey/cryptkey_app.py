import sys
import sqlite3
import pyotp
import qrcode
import hashlib
import requests
from pyzbar.pyzbar import decode
import cv2
from PyQt5 import QtWidgets, QtGui, QtCore
from PyQt5.QtWidgets import QLabel, QVBoxLayout, QPushButton, QWidget, QMessageBox, QLineEdit
from PyQt5.QtGui import QPixmap, QImage
from PyQt5.QtCore import QTimer

class CryptKeyApp(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("CryptKey 2FA Dashboard")
        self.setGeometry(100, 100, 400, 400)

        # Initialize database
        self.init_db()

        # Main layout
        self.layout = QVBoxLayout()

        # Notification Section
        self.notification_label = QLabel("No login requests at the moment.")
        self.notification_label.setAlignment(QtCore.Qt.AlignCenter)
        self.layout.addWidget(self.notification_label)

        self.approve_button = QPushButton("Approve")
        self.approve_button.clicked.connect(self.approve_request)
        self.approve_button.setEnabled(False)
        self.layout.addWidget(self.approve_button)

        self.deny_button = QPushButton("Deny")
        self.deny_button.clicked.connect(self.deny_request)
        self.deny_button.setEnabled(False)
        self.layout.addWidget(self.deny_button)

        # Security Key Section
        self.security_key_label = QLabel("Your Security Key:")
        self.security_key_label.setAlignment(QtCore.Qt.AlignCenter)
        self.layout.addWidget(self.security_key_label)

        self.security_key_display = QLabel("Generate a security key.")
        self.security_key_display.setAlignment(QtCore.Qt.AlignCenter)
        self.layout.addWidget(self.security_key_display)

        self.copy_key_button = QPushButton("Copy Security Key")
        self.copy_key_button.clicked.connect(self.copy_security_key)
        self.layout.addWidget(self.copy_key_button)

        self.generate_key_button = QPushButton("Generate Security Key")
        self.generate_key_button.clicked.connect(self.handle_generate_key)
        self.layout.addWidget(self.generate_key_button)

        # QR Code Scanner Section
        self.qr_label = QLabel("Scan a QR code to log in.")
        self.qr_label.setAlignment(QtCore.Qt.AlignCenter)
        self.layout.addWidget(self.qr_label)

        self.scan_qr_button = QPushButton("Scan QR Code")
        self.scan_qr_button.clicked.connect(self.scan_qr_code)
        self.layout.addWidget(self.scan_qr_button)

        # Username and Security Key Validation Section
        self.username_input = QLineEdit(self)
        self.username_input.setPlaceholderText("Enter username")
        self.layout.addWidget(self.username_input)

        self.entered_key_input = QLineEdit(self)
        self.entered_key_input.setPlaceholderText("Enter security key")
        self.layout.addWidget(self.entered_key_input)

        self.validate_key_button = QPushButton("Validate Security Key")
        self.validate_key_button.clicked.connect(self.handle_validate_key)
        self.layout.addWidget(self.validate_key_button)

        # Set layout
        self.setLayout(self.layout)

    def init_db(self):
        self.conn = sqlite3.connect("users.db")
        self.cursor = self.conn.cursor()

        # Create table if it doesn't exist
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE,
                password TEXT DEFAULT NULL,
                security_key_hash TEXT
            )
        """)
        self.conn.commit()

    def approve_request(self):
        QMessageBox.information(self, "Login Approved", "You have approved the login request.")
        self.notification_label.setText("No login requests at the moment.")
        self.approve_button.setEnabled(False)
        self.deny_button.setEnabled(False)

        # Notify the web app of approval
        requests.post("http://127.0.0.1:8080/cryptkey_response", json={"response": "approved"})

    def deny_request(self):
        QMessageBox.warning(self, "Login Denied", "You have denied the login request.")
        self.notification_label.setText("No login requests at the moment.")
        self.approve_button.setEnabled(False)
        self.deny_button.setEnabled(False)

        # Notify the web app of denial
        requests.post("http://127.0.0.1:8080/cryptkey_response", json={"response": "denied"})

    def generate_security_key(self, username):
        security_key = pyotp.random_base32()
        security_key_hash = hashlib.sha256(security_key.encode()).hexdigest()

        try:
            self.cursor.execute(
                "REPLACE INTO users (username, password, security_key_hash) VALUES (?, ?, ?)",
                (username, "default_password", security_key_hash)
            )
            self.conn.commit()
            self.security_key_display.setText(security_key)
            QMessageBox.information(self, "Security Key Generated", f"Your security key is: {security_key}")
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Database Error", f"Failed to save security key: {e}")

    def handle_generate_key(self):
        username = self.username_input.text()
        if username:
            self.generate_security_key(username)
        else:
            QMessageBox.warning(self, "Input Error", "Please enter a username.")

    def validate_security_key(self, username, entered_key):
        try:
            self.cursor.execute("SELECT security_key_hash FROM users WHERE username = ?", (username,))
            result = self.cursor.fetchone()

            if result:
                stored_hash = result[0]
                entered_key_hash = hashlib.sha256(entered_key.encode()).hexdigest()

                if entered_key_hash == stored_hash:
                    QMessageBox.information(self, "Validation Success", "Security key validated successfully.")
                    return True
                else:
                    QMessageBox.warning(self, "Validation Failed", "Invalid security key.")
                    return False
            else:
                QMessageBox.warning(self, "User Not Found", "No user found with this username.")
                return False
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Database Error", f"Failed to validate security key: {e}")
            return False

    def handle_validate_key(self):
        username = self.username_input.text()
        entered_key = self.entered_key_input.text()
        if username and entered_key:
            self.validate_security_key(username, entered_key)
        else:
            QMessageBox.warning(self, "Input Error", "Please enter both username and security key.")

    def copy_security_key(self):
        clipboard = QtWidgets.QApplication.clipboard()
        clipboard.setText(self.security_key_display.text())
        QMessageBox.information(self, "Copied", "Security key copied to clipboard!")

    def scan_qr_code(self):
        file_path, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Open QR Code Image", "", "Images (*.png *.jpg *.jpeg)")
        if file_path:
            image = cv2.imread(file_path)
            decoded_objects = decode(image)
            if decoded_objects:
                qr_data = decoded_objects[0].data.decode("utf-8")
                QMessageBox.information(self, "QR Code Scanned", f"Scanned Data: {qr_data}")
                self.send_qr_data(qr_data)
            else:
                QMessageBox.warning(self, "QR Code Error", "No QR code found in the image.")

    def send_qr_data(self, qr_data):
        response = requests.post("http://127.0.0.1:8080/validate_qr", json={"qr_data": qr_data})
        if response.status_code == 200:
            QMessageBox.information(self, "QR Code", "QR code validated successfully.")
        else:
            QMessageBox.warning(self, "QR Code", "QR code validation failed.")

    def receive_login_request(self, method):
        self.notification_label.setText(f"Login request received for {method} authentication.")
        self.approve_button.setEnabled(True)
        self.deny_button.setEnabled(True)

    def closeEvent(self, event):
        self.conn.close()

if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    window = CryptKeyApp()
    window.show()
    sys.exit(app.exec())
