import cv2
from pyzbar.pyzbar import decode
import pyotp

def scan_qr_code():
    cap = cv2.VideoCapture(0)
    print("Align the QR code within the camera view. Press 'q' to quit.")

    while True:
        ret, frame = cap.read()
        if not ret:
            break
        decoded_objects = decode(frame)
        for obj in decoded_objects:
            qr_data = obj.data.decode("utf-8")
            print(f"QR Code Data: {qr_data}")
            if qr_data.startswith("otpauth://totp/"):
                totp = pyotp.parse_uri(qr_data)
                print(f"TOTP Secret: {totp.secret}")
                cap.release()
                cv2.destroyAllWindows()
                return totp
        cv2.imshow("QR Code Scanner", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
    cap.release()
    cv2.destroyAllWindows()
    return None

# Example usage
totp_instance = scan_qr_code()
if totp_instance:
    print("Current TOTP Code:", totp_instance.now())
