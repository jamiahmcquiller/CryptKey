import sys
import sqlite3
import pyotp
import qrcode
import hashlib
import requests
import webbrowser
import socketio
from flask import Flask, request, render_template, flash, redirect, url_for, session
from tkinter import Toplevel, Button, Tk, Frame  # Added Frame for consistency
from tkhtmlview import HTMLLabel
from pyzbar.pyzbar import decode, ZBarSymbol
import cv2
from PyQt5.QtCore import Qt
from PyQt5 import QtWidgets, QtGui, QtCore
from PyQt5.QtWidgets import (
    QLabel, QVBoxLayout, QPushButton, QWidget, QMessageBox, QLineEdit, QTextBrowser
)
from PyQt5.QtCore import QTimer


class CryptKeyApp(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("CryptKey 2FA Dashboard")
        self.setGeometry(100, 100, 400, 400)
        self.sio = socketio.Client()
        try:
            self.sio.connect("http://127.0.0.1:8080")  # Connect to the Flask-SocketIO server
            print("Connected to SocketIO server")
        except Exception as e:
            print(f"SocketIO connection failed: {e}")
        self.sio.on("auth_request", self.handle_auth_request)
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

         # Manual Button
        self.manual_button = QPushButton("Open App Manual")
        self.manual_button.clicked.connect(self.open_manual)
        self.layout.addWidget(self.manual_button)

        self.setLayout(self.layout)
         # Instruction Label
        self.info_label = QLabel("Please enter the email and verification code.")
        self.info_label.setAlignment(Qt.AlignCenter)
        self.layout.addWidget(self.info_label)

        # Email Input
        self.email_label = QLabel("Email:")
        self.email_input = QLineEdit()
        self.email_input.setPlaceholderText("example@example.com")
        self.email_input.setAlignment(Qt.AlignCenter)

        # Code Input
        self.code_label = QLabel("Verification Code:")
        self.code_input = QLineEdit()
        self.code_input.setPlaceholderText("Enter 6-digit code")
        self.code_input.setAlignment(Qt.AlignCenter)

        # Submit Button
        self.submit_button = QPushButton("Validate Code")
        self.submit_button.clicked.connect(self.validate_code)

        # Security Key Section
        self.security_key_label = QLabel("Your Security Key:")
        self.security_key_label.setAlignment(QtCore.Qt.AlignCenter)
        self.layout.addWidget(self.security_key_label)

        self.security_key_display = QLineEdit(self)
        self.security_key_display.setReadOnly(True)
        self.security_key_display.setAlignment(QtCore.Qt.AlignCenter)
        self.layout.addWidget(self.security_key_display)

        self.copy_key_button = QPushButton("Copy Security Key")
        self.copy_key_button.clicked.connect(self.copy_security_key)
        self.layout.addWidget(self.copy_key_button)

        self.generate_key_button = QPushButton("Generate Security Key")
        self.generate_key_button.clicked.connect(self.handle_generate_key)
        self.layout.addWidget(self.generate_key_button)

        # Display for Scanned QR Code
        self.scanned_code_label = QLabel("Scanned QR Code:")
        self.scanned_code_label.setAlignment(QtCore.Qt.AlignCenter)
        self.layout.addWidget(self.scanned_code_label)

        self.scanned_code_display = QLineEdit(self)
        self.scanned_code_display.setReadOnly(True)
        self.scanned_code_display.setAlignment(QtCore.Qt.AlignCenter)
        self.layout.addWidget(self.scanned_code_display)

        self.copy_code_button = QPushButton("Copy Scanned Code")
        self.copy_code_button.clicked.connect(self.copy_scanned_code)
        self.layout.addWidget(self.copy_code_button)

        # QR Scanner Button
        self.scan_qr_button = QPushButton("Scan QR Code")
        self.scan_qr_button.clicked.connect(self.start_camera_qr_scan)
        self.layout.addWidget(self.scan_qr_button)

        # Username and Security Key Validation Section
        self.username_input = QLineEdit(self)
        self.username_input.setPlaceholderText("Enter username")
        self.layout.addWidget(self.username_input)

        self.entered_key_input = QLineEdit(self)
        self.entered_key_input.setPlaceholderText("Enter security key")
        self.layout.addWidget(self.entered_key_input)

        self.validate_key_button = QPushButton("Validate Security Key")
        self.validate_key_button.clicked.connect(self.handle_validate_login_key)
        self.layout.addWidget(self.validate_key_button)

        self.layout.addWidget(self.email_label)
        self.layout.addWidget(self.email_input)
        self.layout.addWidget(self.code_label)
        self.layout.addWidget(self.code_input)
        self.layout.addWidget(self.submit_button)

        # Set layout
        self.setLayout(self.layout)

    def init_db(self):
        self.conn = sqlite3.connect("users.db")
        self.cursor = self.conn.cursor()

        # Create the users table if it doesn't exist
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE,
                password TEXT DEFAULT NULL,
                security_key_hash TEXT,
                login_key TEXT
            )
        """)

        # Check if 'login_key' column exists and add it if missing
        self.cursor.execute("PRAGMA table_info(users)")
        columns = [column[1] for column in self.cursor.fetchall()]

        if "login_key" not in columns:
            self.cursor.execute("ALTER TABLE users ADD COLUMN login_key TEXT DEFAULT NULL")

        self.conn.commit()
    def open_manual(self):
        """Opens the manual window inside the app."""
        self.manual_window = QWidget()
        self.manual_window.setWindowTitle("CryptKey Manual")
        self.manual_window.setGeometry(200, 200, 600, 400)

        # Layout for the manual
        manual_layout = QVBoxLayout()

        # Manual Content
        self.manual_content = QTextBrowser()
        self.manual_content.setHtml("""
        <h1>CryptKey App Manual</h1>
        <p>Welcome to the CryptKey App! This guide explains the features and how to use the app effectively.</p>
        <h2>1. Connecting to the Server</h2>
        <p>Ensure the server is running at <code>http://127.0.0.1:8080</code>. The app will notify you upon successful connection.</p>
        <h2>2. CryptKey Login Approval Requests</h2>
        <p>When logging in, a notification will appear. You can approve or deny the login request. However you must first enter your username to verify your account.</p>
        <h2>3. Managing Security Keys</h2>
        <ul>
            <li>Generate Security Keys: Use this feature to create a new key.</li>
            <li>Validate Security Keys: Validate the key to proceed to the dashboard.*Username must be entered to validate Security Key*</li>
            <li>Once Security Key is validated, go back to your broswer and login with Security Key.</li>
        </ul>
        <h2>4. Scanning QR Codes</h2>
        <p>Scan QR codes for login validation</p>
        <p>Once QR code is scanned the app will tell you what your login key is.</p>
        <p>You must then validate that code like you did for the Security Key option *See Managing Security Keys section for more information*</p>
        <p>You will automatically open up another tab in your browser containing your dashboard.</p>
        <h2>5. Email Verification</h2>
        <p>Email verification allows you to verify your identity using a verification code sent to your email address.</p>
        <p>Enter your email address in the browser when prompted.</p>
        <p>A 6-digit verification code will be sent to your email.</p>
        <p>Open the CryptKey App and enter the email address and the verification code.</p>
        <p>Once validated, the app will open the dashboard in your browser.</p>
        <h2>6. TouchID Authentication</h2>
        <p>Use TouchID to securely authenticate into your account.</p>
        <p>For further assistance, contact the administrator.</p>
        """)

        manual_layout.addWidget(self.manual_content)

        # Back Button
        back_button = QPushButton("Back to Dashboard")
        back_button.clicked.connect(self.manual_window.close)
        manual_layout.addWidget(back_button)

        self.manual_window.setLayout(manual_layout)
        self.manual_window.show()
    def validate_code(self):
        email = self.email_input.text().strip().lower()
        code = self.code_input.text().strip()

        if not email or not code:
            QMessageBox.warning(self, "Input Error", "Both email and verification code are required.")
            return

        try:
            # Send POST request to the Flask server
            payload = {"email": email, "code": code}
            print(f"DEBUG: Sending payload: {payload}")  # Debugging log
            response = requests.post("http://127.0.0.1:8080/check_verification_status", json=payload)

            print(f"DEBUG: Response Status Code: {response.status_code}, Response Text: {response.text}")

            if response.status_code == 200:
                QMessageBox.information(self, "Success", "Verification successful! Redirecting to dashboard...")
                webbrowser.open("http://127.0.0.1:8080/dashboard")
                self.close()
            elif response.status_code == 400:
                QMessageBox.warning(self, "Error", "Invalid verification code. Please try again.")
            else:
                error_message = response.json().get("error", "Unknown error occurred.")
                QMessageBox.critical(self, "Error", f"Failed to verify code: {error_message}")
        except Exception as e:
            print(f"DEBUG: Exception: {e}")
            QMessageBox.critical(self, "Error", f"An error occurred: {e}")

    def handle_auth_request(self, data):
        print("Auth request received:", data)  # Debugging log
        username = data.get("username")
        self.notification_label.setText(f"Login request from: {username}")
        self.approve_button.setEnabled(True)
        self.deny_button.setEnabled(True)
    def approve_request(self):
        """Sends approval response to the server."""
        username = self.username_input.text()  # Get username for identification
        if not username:
            QMessageBox.warning(self, "Input Error", "Username is missing.")
            return

        response_data = {"username": username, "response": "approved"}
        try:
            requests.post("http://127.0.0.1:8080/cryptkey_response", json=response_data)
            QMessageBox.information(self, "Login Approved", "You approved the login request.")
            self.reset_ui()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to send response: {e}")

    def deny_request(self):
        """Sends denial response to the server."""
        username = self.username_input.text()
        if not username:
            QMessageBox.warning(self, "Input Error", "Username is missing.")
            return

        response_data = {"username": username, "response": "denied"}
        try:
            requests.post("http://127.0.0.1:8080/cryptkey_response", json=response_data)
            QMessageBox.warning(self, "Login Denied", "You denied the login request.")
            self.reset_ui()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to send response: {e}")


    def reset_auth_ui(self):
        self.notification_label.setText("No login requests at the moment.")
        self.approve_button.setEnabled(False)
        self.deny_button.setEnabled(False)
    def generate_security_key(self, username):
        security_key = pyotp.random_base32()  # Generate a random base32 key
        security_key_hash = hashlib.sha256(security_key.encode()).hexdigest()

        try:
            self.cursor.execute(
                "REPLACE INTO users (username, password, security_key_hash) VALUES (?, ?, ?)",
                (username, "default_password", security_key_hash)
            )
            self.conn.commit()
            self.security_key_display.setText(security_key)  # Display the plain key to the user
            QMessageBox.information(self, "Security Key Generated", f"Your security key is: {security_key}")
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Database Error", f"Failed to save security key: {e}")


    def handle_generate_key(self):
        username = self.username_input.text()
        if username:
            self.generate_security_key(username)
        else:
            QMessageBox.warning(self, "Input Error", "Please enter a username.")

    def validate_security_key(self):
        """Send the security key to the server for validation."""
        username = self.username_input.text()
        security_key = hashlib.sha256(username.encode()).hexdigest()  # Generate the security key

        payload = {"username": username, "security_key": security_key}
        try:
            response = requests.post("http://127.0.0.1:8080/validate_security_key", json=payload)
            if response.status_code == 200:
                QMessageBox.information(self, "Success", "Security key validated successfully!")
            else:
                QMessageBox.warning(self, "Failed", "Invalid security key. Please try again.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to validate security key: {e}")


    def validate_login_key(self, username, login_key):
        try:
            payload = {"username": username, "login_key": login_key}
            response = requests.post("http://127.0.0.1:8080/validate_qr", json=payload)

            if response.status_code == 200:
                result = response.json()
                if result.get("redirect_url"):
                    webbrowser.open(result["redirect_url"])  # Redirect to the provided dashboard URL
                else:
                    QMessageBox.information(self, "Validation Success", "QR code validated successfully, but no dashboard URL provided.")
            else:
                self._handle_server_error(response)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"An unexpected error occurred: {e}")

    def _handle_server_error(self, response):
        try:
            result = response.json()
            error_message = result.get("error", "Validation failed")
            QMessageBox.warning(self, "Validation Failed", error_message)
        except ValueError:  # If JSON parsing fails
            QMessageBox.critical(self, "Error", f"Invalid server response: {response.text}")

    def switch_to_qr_validation(self):
        self.validate_key_button.setText("Validate QR Code")
        self.validate_key_button.clicked.disconnect()
        self.validate_key_button.clicked.connect(self.handle_validate_login_key)
    def handle_validate_login_key(self):
        username = self.username_input.text()
        entered_key = self.entered_key_input.text().strip()  # Security key input
        scanned_key = self.scanned_code_display.text().strip()  # QR key input

        if not username:
            QMessageBox.warning(self, "Input Error", "Please enter your username before validating.")
            return

        # Clear inactive fields to avoid conflicts
        if scanned_key:  # QR validation
            self.entered_key_input.clear()  # Clear the security key field
        elif entered_key:  # Security key validation
            self.scanned_code_display.clear()  # Clear the QR code field

        # Determine which validation to use
        if scanned_key:
            print(f"Validating QR Code for user: {username}")  # Debug log
            self.validate_login_key(username, scanned_key)
        elif entered_key:
            print(f"Validating Security Key for user: {username}")  # Debug log
            self.validate_security_key(username, entered_key)
        else:
            QMessageBox.warning(self, "Input Error", "Please provide a key (security key or scan a QR code).")

    def switch_to_security_key_validation(self):
        self.validate_key_button.setText("Validate Security Key")
        self.validate_key_button.clicked.disconnect()
        self.validate_key_button.clicked.connect(self.handle_validate_login_key)

    def copy_security_key(self):
        clipboard = QtWidgets.QApplication.clipboard()
        clipboard.setText(self.security_key_display.text())
        QMessageBox.information(self, "Copied", "Security key copied to clipboard!")
    def validate_security_key(self, username, entered_key):
        try:
            print(f"Validating security key for username: {username}")  # Debugging log
            payload = {
                "type": "security_key",
                "username": username,
                "security_key": entered_key
            }
            print(f"Payload: {payload}")  # Debugging log
            response = requests.post("http://127.0.0.1:8080/validate_security_key", json=payload)
            print(f"Response Status: {response.status_code}, Response Text: {response.text}")  # Debugging log

            if response.status_code == 200:
                result = response.json()
                QMessageBox.information(self, "Validation Success", result.get("message", "Validation successful!"))
            else:
                try:
                    result = response.json()
                    error_message = result.get("error", "Validation failed")
                    QMessageBox.warning(self, "Validation Failed", error_message)
                except ValueError:
                    QMessageBox.critical(self, "Error", f"Invalid server response: {response.text}")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"An unexpected error occurred: {e}")

    def save_login_key(self, username, login_key):
        try:
            # Update the login key for the user in the database
            self.cursor.execute(
                "UPDATE users SET login_key = ? WHERE username = ?",
                (login_key, username)
            )
            self.conn.commit()
            print(f"Login key '{login_key}' saved for user '{username}'")  # Debug log
            QMessageBox.information(self, "Login Key Saved", f"Login key saved successfully for user: {username}")
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Database Error", f"Failed to save login key: {e}")

    def start_camera_qr_scan(self):
        username = self.username_input.text()
        if not username:
            QMessageBox.warning(self, "Input Error", "Please enter your username before scanning.")
            return

        cap = cv2.VideoCapture(0)
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            decoded_objects = decode(frame, symbols=[ZBarSymbol.QRCODE])
            for obj in decoded_objects:
                qr_data = obj.data.decode("utf-8")
                self.scanned_code_display.setText(qr_data)
                QMessageBox.information(self, "QR Code Scanned", f"Scanned Login Key: {qr_data}")

                # Save the login key for the user
                self.save_login_key(username, qr_data)

                # Dynamically update the UI for login key validation
                self.update_ui_for_login_key(qr_data)

                cap.release()
                cv2.destroyAllWindows()
                return
            cv2.imshow("QR Scanner", frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
        cap.release()
        cv2.destroyAllWindows()
        QMessageBox.warning(self, "QR Scanner", "No QR code detected.")

    def validate_login_key(self, username, login_key):
        try:
            payload = {
                "username": username,
                "login_key": login_key
            }
            print(f"Validating login key for username: {username}")  # Debugging log
            print(f"Payload: {payload}")  # Debugging log

            response = requests.post("http://127.0.0.1:8080/validate_qr", json=payload)
            print(f"Response Status: {response.status_code}, Response Text: {response.text}")  # Debugging log

            if response.status_code == 200:
                result = response.json()
                QMessageBox.information(self, "Validation Success", result.get("message", "Login key validated successfully!"))
                # Redirect to the dashboard if the server provides a URL
                if "redirect_url" in result:
                    import webbrowser
                    webbrowser.open(result["redirect_url"])
            else:
                try:
                    result = response.json()
                    error_message = result.get("error", "Validation failed")
                    QMessageBox.warning(self, "Validation Failed", error_message)
                except ValueError:
                    QMessageBox.critical(self, "Error", f"Invalid server response: {response.text}")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"An unexpected error occurred: {e}")



    def handle_validate_login_key(self):
        username = self.username_input.text()
        entered_key = self.entered_key_input.text().strip()  # Security key input
        scanned_key = self.scanned_code_display.text().strip()  # QR key input

        if not username:
            QMessageBox.warning(self, "Input Error", "Please enter your username before validating.")
            return

        # Clear inactive fields to avoid conflicts
        if scanned_key:  # QR validation
            self.entered_key_input.clear()  # Clear the security key field
        elif entered_key:  # Security key validation
            self.scanned_code_display.clear()  # Clear the QR code field

        # Determine which validation to use
        if scanned_key:
            print(f"Validating QR Code for user: {username}")  # Debug log
            self.validate_login_key(username, scanned_key)
        elif entered_key:
            print(f"Validating Security Key for user: {username}")  # Debug log
            self.validate_security_key(username, entered_key)
        else:
            QMessageBox.warning(self, "Input Error", "Please provide a key (security key or scan a QR code).")

    def update_ui_for_login_key(self, login_key):
        """
        Updates the UI for login key validation after a QR code is scanned.
        """
        self.scanned_code_display.setText(login_key)  # Display the scanned login key
        self.validate_key_button.setText("Validate QR Code")  # Update button text
        self.validate_key_button.clicked.disconnect()  # Disconnect any previous actions
        self.validate_key_button.clicked.connect(self.handle_validate_login_key)  # Connect to login key validation

    def copy_scanned_code(self):
        clipboard = QtWidgets.QApplication.clipboard()
        text_to_copy = self.scanned_code_display.text()
        if text_to_copy:
            clipboard.setText(text_to_copy)
            QMessageBox.information(self, "Copied", "Scanned QR code copied to clipboard!")
        else:
            QMessageBox.warning(self, "Error", "No QR code data to copy.")
    def reset_to_security_key_validation(self):
        """
        Reset the UI and functionality back to security key validation.
        """
        # Reset labels and inputs
        self.security_key_label.setText("Your Security Key:")
        self.security_key_display.setText("Generate a security key.")
        self.scanned_code_label.setText("Scanned Login Key:")
        self.scanned_code_display.clear()
        self.username_input.clear()
        self.entered_key_input.clear()

        # Enable security key-related buttons
        self.generate_key_button.setEnabled(True)
        self.copy_key_button.setEnabled(True)
        self.validate_key_button.setText("Validate Security Key")
        self.validate_key_button.clicked.disconnect()  # Disconnect any previous actions
        self.validate_key_button.clicked.connect(self.handle_validate_key)  # Connect to security key validation

        # Clear any temporary login key
        self.current_login_key = None
        QMessageBox.information(self, "Reset", "Reset to security key validation.")

    # Add a reset button to the UI
        self.reset_button = QPushButton("Reset to Security Key Validation")
        self.reset_button.clicked.connect(self.reset_to_security_key_validation)
        self.layout.addWidget(self.reset_button)

    def reset_ui(self):
        """Resets the UI after responding to an auth request."""
        self.notification_label.setText("No login requests at the moment.")
        self.approve_button.setEnabled(False)
        self.deny_button.setEnabled(False)
        self.username_input.clear()


    def closeEvent(self, event):
        try:
            if hasattr(self, 'cap') and self.cap.isOpened():
                self.cap.release()
            cv2.destroyAllWindows()
        except AttributeError:
            pass

if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    window = CryptKeyApp()
    window.show()
    sys.exit(app.exec())
