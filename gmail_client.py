"""
Client Gmail : lecture, recherche, classification et création de brouillons.

Utilise l'API Gmail via OAuth2 pour :
- Lire les emails non lus
- Rechercher des emails par critères
- Créer des brouillons de réponse
- Gérer les labels
- Marquer les emails comme lus
"""

import base64
import os
from email.mime.text import MIMEText

from dotenv import load_dotenv
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

load_dotenv()

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.compose",
    "https://www.googleapis.com/auth/gmail.modify",
]

TOKEN_FILE = "token.json"


class GmailClient:
    def __init__(self):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
        self.service = build("gmail", "v1", credentials=creds)
        self._profile = None

    def get_profile_email(self) -> str:
        """Retourne l'adresse email du compte connecté."""
        if not self._profile:
            self._profile = self.service.users().getProfile(userId="me").execute()
        return self._profile.get("emailAddress", "inconnu")

    def get_unread_emails(self, max_results=10, label="INBOX") -> list:
        """Récupère les emails non lus."""
        return self.search_emails(query="is:unread", max_results=max_results, label=label)

    def search_emails(self, query="", max_results=10, label=None) -> list:
        """Recherche des emails selon un filtre Gmail.

        Exemples de query :
        - "is:unread" : non lus
        - "from:boss@company.com" : d'un expéditeur
        - "subject:facture" : par sujet
        - "has:attachment" : avec pièce jointe
        - "after:2026/03/01" : après une date
        """
        params = {
            "userId": "me",
            "q": query,
            "maxResults": max_results,
        }
        if label:
            params["labelIds"] = [label]

        results = self.service.users().messages().list(**params).execute()
        messages = results.get("messages", [])

        emails = []
        for msg_info in messages:
            msg = self.service.users().messages().get(
                userId="me", id=msg_info["id"], format="full"
            ).execute()
            emails.append(self._parse_email(msg))

        return emails

    def get_thread(self, thread_id: str) -> list:
        """Récupère tous les messages d'un fil de conversation."""
        thread = self.service.users().threads().get(
            userId="me", id=thread_id, format="full"
        ).execute()
        return [self._parse_email(msg) for msg in thread.get("messages", [])]

    def _parse_email(self, msg) -> dict:
        """Extrait les infos utiles d'un email."""
        headers = msg.get("payload", {}).get("headers", [])
        header_map = {h["name"].lower(): h["value"] for h in headers}

        body = self._extract_body(msg.get("payload", {}))

        return {
            "id": msg["id"],
            "thread_id": msg["threadId"],
            "from": header_map.get("from", ""),
            "to": header_map.get("to", ""),
            "subject": header_map.get("subject", "(sans objet)"),
            "date": header_map.get("date", ""),
            "body": body,
            "snippet": msg.get("snippet", ""),
            "labels": msg.get("labelIds", []),
            "message_id": header_map.get("message-id", ""),
        }

    def _extract_body(self, payload) -> str:
        """Extrait le corps texte d'un email (gère le multipart)."""
        if payload.get("body", {}).get("data"):
            return base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8", errors="replace")

        parts = payload.get("parts", [])

        # Chercher d'abord le text/plain
        for part in parts:
            if part.get("mimeType") == "text/plain" and part.get("body", {}).get("data"):
                return base64.urlsafe_b64decode(part["body"]["data"]).decode("utf-8", errors="replace")

        # Fallback : chercher dans les sous-parties (multipart/alternative)
        for part in parts:
            if part.get("parts"):
                result = self._extract_body(part)
                if result:
                    return result

        # Dernier recours : text/html
        for part in parts:
            if part.get("mimeType") == "text/html" and part.get("body", {}).get("data"):
                return base64.urlsafe_b64decode(part["body"]["data"]).decode("utf-8", errors="replace")

        return ""

    def create_draft(self, to, subject, body, thread_id=None, in_reply_to=None) -> dict:
        """Crée un brouillon de réponse."""
        message = MIMEText(body)
        message["to"] = to
        message["subject"] = subject
        if in_reply_to:
            message["In-Reply-To"] = in_reply_to
            message["References"] = in_reply_to

        raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
        draft_body = {"message": {"raw": raw}}
        if thread_id:
            draft_body["message"]["threadId"] = thread_id

        draft = self.service.users().drafts().create(
            userId="me", body=draft_body
        ).execute()

        return draft

    def mark_as_read(self, message_id: str):
        """Marque un email comme lu."""
        self.service.users().messages().modify(
            userId="me",
            id=message_id,
            body={"removeLabelIds": ["UNREAD"]},
        ).execute()

    def add_label(self, message_id: str, label_id: str):
        """Ajoute un label à un email."""
        self.service.users().messages().modify(
            userId="me",
            id=message_id,
            body={"addLabelIds": [label_id]},
        ).execute()

    def remove_label(self, message_id: str, label_id: str):
        """Retire un label d'un email."""
        self.service.users().messages().modify(
            userId="me",
            id=message_id,
            body={"removeLabelIds": [label_id]},
        ).execute()

    def list_labels(self) -> list:
        """Liste tous les labels du compte."""
        results = self.service.users().labels().list(userId="me").execute()
        return results.get("labels", [])
