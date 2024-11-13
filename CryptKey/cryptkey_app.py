import sys
import pyotp
import cv2
from pyzbar.pyzbar import decode
from PyQt5 import QtWidgets, QtGui, QtCore
from PyQt5.QtWidgets import QLabel, QVBoxLayout, QPushButton, QWidget, QMessageBox
from PyQt5.QtGui import QPixmap, QImage
from PyQt5.QtCore import QTimer


class CryptKeyApp(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("CryptKey 2FA App")
        self.setGeometry(200, 200, 400, 300)

        # Initialize TOTP secret and timer for QR scanning
        self.totp = None
        self.timer = QTimer()
        self.timer.timeout.connect(self.scan_qr_code)

        # Set up the UI layout
        self.layout = QVBoxLayout()

        # Label to show QR code scanning or TOTP codes
        self.label = QLabel("Press 'Start QR Scan' to begin")
        self.label.setAlignment(QtCore.Qt.AlignCenter)
        self.layout.addWidget(self.label)

        # Button to start QR code scanning
        self.scan_button = QPushButton("Start QR Scan")
        self.scan_button.clicked.connect(self.start_qr_scan)
        self.layout.addWidget(self.scan_button)

        # Button to show the TOTP code
        self.show_totp_button = QPushButton("Show TOTP Code")
        self.show_totp_button.clicked.connect(self.show_totp_code)
        self.show_totp_button.setEnabled(False)
        self.layout.addWidget(self.show_totp_button)

        self.setLayout(self.layout)

    def start_qr_scan(self):
        self.cap = cv2.VideoCapture(0)
        self.timer.start(30)  # Start the timer to capture frames every 30ms

    def scan_qr_code(self):
        ret, frame = self.cap.read()
        if not ret:
            self.label.setText("Failed to access the camera.")
            return

        # Convert frame to a format PyQt can display
        rgb_image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        height, width, channel = rgb_image.shape
        bytes_per_line = 3 * width
        qt_image = QImage(rgb_image.data, width, height, bytes_per_line, QImage.Format_RGB888)
        self.label.setPixmap(QPixmap.fromImage(qt_image))

        # Decode QR code from the frame
        decoded_objects = decode(frame)
        for obj in decoded_objects:
            qr_data = obj.data.decode("utf-8")
            if qr_data.startswith("otpauth://totp/"):
                # Stop the timer and release the camera once we have a valid QR code
                self.timer.stop()
                self.cap.release()
                self.label.setText("QR Code scanned successfully!")

                # Parse the TOTP URI
                self.totp = pyotp.parse_uri(qr_data)
                self.show_totp_button.setEnabled(True)
                return

    def show_totp_code(self):
        if self.totp:
            current_code = self.totp.now()
            QMessageBox.information(self, "Your TOTP Code", f"Current TOTP Code: {current_code}")
        else:
            QMessageBox.warning(self, "Error", "TOTP not set up. Please scan a QR code first.")

    def closeEvent(self, event):
        # Release the camera if it's open when the window is closed
        if hasattr(self, 'cap') and self.cap.isOpened():
            self.cap.release()
        event.accept()


# Run the application
app = QtWidgets.QApplication(sys.argv)
window = CryptKeyApp()
window.show()
sys.exit(app.exec_())
