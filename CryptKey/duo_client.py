# duo_client.py
from duo_universal import Client
import config

duo_client = Client(
    client_id=config.CLIENT_ID,
    client_secret=config.CLIENT_SECRET,
    api_hostname=config.API_HOSTNAME,
    redirect_uri=config.REDIRECT_URI
)