CryptKey: Secure Multi-Factor Authentication with Enhanced Usability

##Overview
CryptKey is a multi-factor authentication (MFA) application developed as a secure and modular solution for enhancing user authentication processes. Inspired by Duo Security's architecture, CryptKey integrates multiple authentication methods, such as push notifications, QR code-based TOTP, security keys, and email verification, to provide robust protection against unauthorized access.
The project prioritizes usability, security, and adaptability, delivering a seamless experience for developers and end-users.

##Features
- Push Notifications
    -Allows users to authenticate by approving a notification on a registered device.
- QR Code-Based TOTP Setup
    -Secure Time-based One-Time Passwords (TOTP) are generated after scanning a dynamically created QR code.
-Hardware Security Key Integration
    -Supports TOTP generation via security keys (e.g., YubiKey) for an additional layer of secure, physical verification.
-Email Verification
    -Verification codes are sent securely to a user’s email for step-based authentication.
-Session Management
    -Secure user sessions using Flask-Session and encrypted session cookies.
-Modular Backend Architecture
    -Developed in Python with Flask, allowing seamless integration into existing infrastructures.
-Scalability
    -Optimized session management and resource-efficient design ensure reliable performance under high load.

##Technical Stack
- Programming Language: Python
- Web Framework: Flask
- Database: SQLite (for local development and user data management)
- Libraries:
    pyotp for TOTP implementation
    bcrypt for password hashing
    Flask-Session for session management
    SMTP for email verification
-Security Enhancements:
    HMAC-based OTP generation
    Dynamic QR code creation
    
##Installation
Prerequisites
    Python 3.9+
    Required Libraries:
    Install the dependencies via pip:
        pip install flask pyotp bcrypt Flask-Session
Setup Instructions
    Clone the Repository
        git clone https://github.com/jamiahmcquiller/CryptKey.git
    cd cryptkey
Run the Flask Server
    python app.py
Access the Application
    Open a browser and navigate to: http://localhost:8080
Run CryptKey application
    python cryptkey_app.py

##Usage
User Registration
    Register a user account with username and password.
Login Process
    Enter login credentials (username and password).
    Authenticate via any supported method:
        Push Notification
        QR-based TOTP
        Security Key
        Email Verification
Admin Features
    Log and monitor user activity.
    Manage registered devices and authentication methods.

##Challenges Faced
- SSL Certificate Issues: Incomplete HTTPS implementation due to dynamic DNS constraints.
- Domain Management: Limited reliability using free domain services (No-IP, DuckDNS).
- Resource Constraints: Developed by only two team members within a semester timeframe.
- Encryption Limitations: No robust encryption for stored data.
- Real-Time Socket Integration: Partial implementation of live authentication workflows.

##Future Work
- Robust Encryption: Implement end-to-end encryption and secure password storage using PyCryptodome or Argon2.
- Mobile Application: Develop native apps for Android and iOS for better accessibility.
- Machine Learning: Add anomaly detection to identify unusual login behaviors.
- Production-Ready HTTPS: Use Let’s Encrypt for SSL/TLS certificates.
- Expanded 2FA Methods: Include SMS-based OTPs and voice verification.
- Scalability Enhancements: Replace SQLite with PostgreSQL for production environments.

##Authors
Laci Parker: Developed the QR code system, security key verification, push notification integration, and interface manuals.
Miah McQuiller: Integrated TouchID API and contributed to the system architecture.

##Acknowledgments
This project was developed as part of Cybersecurity 326: Principles of Secure Software Development.