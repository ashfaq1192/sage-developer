import os
import requests
from sage_client import load_env_file, update_env_tokens


load_env_file()

CLIENT_ID = os.environ["SAGE_CLIENT_ID"]
CLIENT_SECRET = os.environ["SAGE_CLIENT_SECRET"]
REDIRECT_URI = os.environ["SAGE_REDIRECT_URI"]
AUTH_CODE = input("Paste authorization code: ").strip()

resp = requests.post(
    "https://oauth.accounting.sage.com/token",
    headers={
        "Content-Type": "application/x-www-form-urlencoded",
        "Accept": "application/json",
    },
    data={
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "code": AUTH_CODE,
        "grant_type": "authorization_code",
        "redirect_uri": REDIRECT_URI,
    },
    timeout=30,
)
resp.raise_for_status()
tokens = resp.json()
print("Access token expires in (s):", tokens.get("expires_in"))
update_env_tokens(tokens["access_token"], tokens["refresh_token"])
print("Tokens saved to .env.")
