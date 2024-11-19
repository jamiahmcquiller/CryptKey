import sys
import sqlite3
import pyotp
import qrcode
import hashlib
import requests
import webbrowser
from pyzbar.pyzbar import decode, ZBarSymbol
import cv2
from PyQt5 import QtWidgets, QtGui, QtCore
from PyQt5.QtWidgets import QLabel, QVBoxLayout, QPushButton, QWidget, QMessageBox, QLineEdit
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

    def validate_security_key(self, username, security_key):
        try:
            payload = {
                "type": "security_key",
                "username": username,
                "security_key": security_key
            }
            print("Request Payload:", payload)  # Debugging log

            response = requests.post("http://127.0.0.1:8080/validate_security_key", json=payload)
            print("Response Status Code:", response.status_code)
            print("Response Text:", response.text)  # Log raw response

            if response.status_code == 200:
                result = response.json()
                QMessageBox.information(self, "Validation Success", result.get("message", "Validation successful!"))
            else:
                # Handle error response
                try:
                    result = response.json()
                    error_message = result.get("error", "Validation failed")
                    QMessageBox.warning(self, "Validation Failed", error_message)
                except ValueError:  # If JSON parsing fails
                    QMessageBox.critical(self, "Error", f"Invalid server response: {response.text}")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"An unexpected error occurred: {e}")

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
                QMessageBox.information(self, "Validation Success", "Login key validated successfully! You can now log in using the same code in the browser.")
            else:
                try:
                    result = response.json()
                    error_message = result.get("error", "Validation failed")
                    QMessageBox.warning(self, "Validation Failed", error_message)
                except ValueError:
                    QMessageBox.critical(self, "Error", f"Invalid server response: {response.text}")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"An unexpected error occurred: {e}")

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
        login_key = self.scanned_code_display.text()
        if not username:
            QMessageBox.warning(self, "Input Error", "Please enter your username before validating.")
            return
        if not login_key:
            QMessageBox.warning(self, "Input Error", "Please scan a QR code before validating.")
            return

        self.validate_login_key(username, login_key)



    def update_ui_for_login_key(self, login_key):
    # Update the label and input field for login key validation
        self.security_key_label.setText("Enter Login Key:")
        self.entered_key_input.setPlaceholderText("Enter login key")
        self.entered_key_input.setText(login_key)  # Pre-fill the login key for validation (optional)

        # Change the validation button behavior
        self.validate_key_button.setText("Validate Login Key")
        self.validate_key_button.clicked.disconnect()  # Disconnect existing action
        self.validate_key_button.clicked.connect(self.handle_validate_login_key)  # Connect to login key validation

    def copy_scanned_code(self):
        clipboard = QtWidgets.QApplication.clipboard()
        text_to_copy = self.scanned_code_display.text()
        if text_to_copy:
            clipboard.setText(text_to_copy)
            QMessageBox.information(self, "Copied", "Scanned QR code copied to clipboard!")
        else:
            QMessageBox.warning(self, "Error", "No QR code data to copy.")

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
