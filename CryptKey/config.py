import os

CLIENT_ID = os.environ.get("CRYPTKEY_DUO_CLIENT_ID", "")
CLIENT_SECRET = os.environ.get("CRYPTKEY_DUO_CLIENT_SECRET", "")
API_HOSTNAME = os.environ.get("CRYPTKEY_DUO_API_HOSTNAME", "")
REDIRECT_URI = os.environ.get("CRYPTKEY_DUO_REDIRECT_URI", "")
DUO_CERTS = None  # Optional: Path to Duo's certs if needed
HTTP_PROXY = None  # Optional: Set HTTP proxy if needed
FAILMODE = 'CLOSED' 
# Flask session management secret key
SECRET_KEY = os.environ.get("CRYPTKEY_SECRET_KEY", "")
