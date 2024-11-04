import argparse
import json
import os
import traceback

from flask import Flask, request, redirect, session, render_template
from duo_universal.client import Client, DuoException
import config  # Import config.py directly

app = Flask(__name__)
app.secret_key = os.urandom(32)

# Initialize Duo client directly from config.py values
try:
    duo_client = Client(
        client_id=config.CLIENT_ID,
        client_secret=config.CLIENT_SECRET,
        host=config.API_HOSTNAME,
        redirect_uri=config.REDIRECT_URI,
        duo_certs=config.DUO_CERTS,
        http_proxy=config.HTTP_PROXY,
    )
except DuoException as e:
    print("*** Duo config error. Verify the values in config.py are correct ***")
    raise e

duo_failmode = config.FAILMODE

@app.route("/", methods=['GET'])
def login():
    return render_template("login.html", message="Welcome to CryptKey!")

@app.route("/", methods=['POST'])
def login_post():
    username = request.form.get('username')
    password = request.form.get('password')

    if password is None or password == "":
        return render_template("login.html", message="Missing password")

    try:
        duo_client.health_check()
    except DuoException:
        traceback.print_exc()
        if duo_failmode.upper() == "OPEN":
            return render_template("success.html", message="Login 'Successful', but 2FA Not Performed.")
        else:
            return render_template("login.html", message="2FA Unavailable.")

    state = duo_client.generate_state()
    session['state'] = state
    session['username'] = username
    prompt_uri = duo_client.create_auth_url(username, state)
    return redirect(prompt_uri)

@app.route("/duo-callback")
def duo_callback():
    state = request.args.get('state')
    code = request.args.get('duo_code')

    if 'state' in session and 'username' in session:
        saved_state = session['state']
        username = session['username']
    else:
        return render_template("login.html", message="No saved state, please log in again")

    if state != saved_state:
        return render_template("login.html", message="Duo state does not match saved state")

    decoded_token = duo_client.exchange_authorization_code_for_2fa_result(code, username)
    return render_template("success.html", message=json.dumps(decoded_token, indent=2, sort_keys=True))

if __name__ == '__main__':
    app.run(host="localhost", port=8080, debug=True)