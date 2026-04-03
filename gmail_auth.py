"""
Gmail OAuth2 authentication and email sending.
"""
from __future__ import annotations
import os
import base64
import json
from pathlib import Path
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

DATA = Path(__file__).parent / "data"
DATA.mkdir(exist_ok=True)
TOKEN_FILE = DATA / "gmail_token.json"

SCOPES = [
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.readonly",
]

REDIRECT_URI = "http://localhost:8001/auth/callback"


def get_credentials() -> Credentials | None:
    """Load saved credentials, refresh if expired."""
    if not TOKEN_FILE.exists():
        return None
    creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            TOKEN_FILE.write_text(creds.to_json())
        except Exception:
            TOKEN_FILE.unlink(missing_ok=True)
            return None
    return creds if creds and creds.valid else None


def save_credentials(creds: Credentials):
    TOKEN_FILE.write_text(creds.to_json())


def get_auth_url(client_id: str, client_secret: str) -> str:
    """Generate OAuth2 authorization URL."""
    flow = Flow.from_client_config(
        {
            "web": {
                "client_id": client_id,
                "client_secret": client_secret,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "redirect_uris": [REDIRECT_URI],
            }
        },
        scopes=SCOPES,
        redirect_uri=REDIRECT_URI,
    )
    auth_url, _ = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
    )
    # Save flow state for callback
    (DATA / "oauth_flow.json").write_text(json.dumps({
        "client_id": client_id,
        "client_secret": client_secret,
    }))
    return auth_url


def handle_callback(code: str) -> bool:
    """Exchange auth code for tokens and save."""
    flow_data_path = DATA / "oauth_flow.json"
    if not flow_data_path.exists():
        return False
    flow_data = json.loads(flow_data_path.read_text())

    flow = Flow.from_client_config(
        {
            "web": {
                "client_id": flow_data["client_id"],
                "client_secret": flow_data["client_secret"],
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "redirect_uris": [REDIRECT_URI],
            }
        },
        scopes=SCOPES,
        redirect_uri=REDIRECT_URI,
    )
    flow.fetch_token(code=code)
    save_credentials(flow.credentials)
    flow_data_path.unlink(missing_ok=True)
    return True


def get_gmail_service():
    creds = get_credentials()
    if not creds:
        raise Exception("Gmail not connected. Please authorize at http://localhost:8001/auth")
    return build("gmail", "v1", credentials=creds)


def send_email(to: str, subject: str, body: str, html: bool = False) -> dict:
    """Send an email via Gmail API."""
    service = get_gmail_service()

    msg = MIMEMultipart("alternative")
    msg["To"] = to
    msg["Subject"] = subject
    if html:
        msg.attach(MIMEText(body, "html"))
    else:
        msg.attach(MIMEText(body, "plain"))

    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    result = service.users().messages().send(userId="me", body={"raw": raw}).execute()
    return {"message_id": result["id"], "status": "sent", "to": to, "subject": subject}


def get_profile() -> dict:
    """Get the authenticated Gmail user's profile."""
    service = get_gmail_service()
    return service.users().getProfile(userId="me").execute()


def is_connected() -> bool:
    return get_credentials() is not None
