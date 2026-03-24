"""
Script de configuration initiale pour l'accès Gmail OAuth2.
Lance le flux d'authentification et sauvegarde le token.
"""

import os
from dotenv import load_dotenv
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials

load_dotenv()

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.compose",
    "https://www.googleapis.com/auth/gmail.modify",
]

TOKEN_FILE = "token.json"


def setup():
    credentials_file = os.getenv("GMAIL_CREDENTIALS_FILE", "credentials.json")

    if not os.path.exists(credentials_file):
        print(f"Erreur : fichier '{credentials_file}' introuvable.")
        print("Téléchargez-le depuis Google Cloud Console (OAuth 2.0 Client ID).")
        return

    creds = None
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(credentials_file, SCOPES)
            creds = flow.run_local_server(port=0)

        with open(TOKEN_FILE, "w") as token:
            token.write(creds.to_json())

    print("Authentification Gmail réussie ! Token sauvegardé dans", TOKEN_FILE)


if __name__ == "__main__":
    setup()
