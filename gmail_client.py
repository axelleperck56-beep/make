"""
Client Gmail : lecture des emails et création de brouillons.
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

    def get_unread_emails(self, max_results=10, label="INBOX"):
        """Récupère les emails non lus."""
        results = self.service.users().messages().list(
            userId="me",
            labelIds=[label],
            q="is:unread",
            maxResults=max_results,
        ).execute()

        messages = results.get("messages", [])
        emails = []

        for msg_info in messages:
            msg = self.service.users().messages().get(
                userId="me", id=msg_info["id"], format="full"
            ).execute()
            emails.append(self._parse_email(msg))

        return emails

    def _parse_email(self, msg):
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
        }

    def _extract_body(self, payload):
        """Extrait le corps texte d'un email (gère le multipart)."""
        if payload.get("body", {}).get("data"):
            return base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8", errors="replace")

        parts = payload.get("parts", [])
        for part in parts:
            if part.get("mimeType") == "text/plain" and part.get("body", {}).get("data"):
                return base64.urlsafe_b64decode(part["body"]["data"]).decode("utf-8", errors="replace")

        # Fallback : chercher dans les sous-parties
        for part in parts:
            if part.get("parts"):
                result = self._extract_body(part)
                if result:
                    return result

        return ""

    def create_draft(self, to, subject, body, thread_id=None, in_reply_to=None):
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

    def mark_as_read(self, message_id):
        """Marque un email comme lu."""
        self.service.users().messages().modify(
            userId="me",
            id=message_id,
            body={"removeLabelIds": ["UNREAD"]},
        ).execute()
