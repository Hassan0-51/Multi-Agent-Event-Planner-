import json
import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow

load_dotenv()

SCOPES = [
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/calendar.events",
]

TOKEN_PATH = Path(os.getenv("GOOGLE_TOKEN_PATH", "credentials/token.json"))
OAUTH_STATE_PATH = Path(os.getenv("GOOGLE_OAUTH_STATE_PATH", "credentials/oauth_state.json"))


def _client_config() -> dict:
    client_id = os.getenv("GMAIL_CLIENT_ID") or os.getenv("GOOGLE_CALENDAR_CLIENT_ID")
    client_secret = os.getenv("GMAIL_CLIENT_SECRET") or os.getenv("GOOGLE_CALENDAR_CLIENT_SECRET")
    redirect_uri = get_redirect_uri()
    if not client_id or not client_secret:
        raise ValueError("Google OAuth client ID/secret not configured in .env")
    return {
        "web": {
            "client_id": client_id,
            "client_secret": client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [redirect_uri],
        }
    }


def get_redirect_uri() -> str:
    return os.getenv("GMAIL_REDIRECT_URI") or os.getenv(
        "GOOGLE_CALENDAR_REDIRECT_URI", "http://localhost:8000/oauth2callback"
    )


def is_authenticated() -> bool:
    return get_credentials() is not None


def get_credentials() -> Optional[Credentials]:
    creds = None
    if TOKEN_PATH.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_PATH), SCOPES)
    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            TOKEN_PATH.parent.mkdir(parents=True, exist_ok=True)
            TOKEN_PATH.write_text(creds.to_json(), encoding="utf-8")
        except Exception:
            return None
    if creds and creds.valid:
        return creds
    return None


def _save_oauth_state(state: str, code_verifier: Optional[str]) -> None:
    TOKEN_PATH.parent.mkdir(parents=True, exist_ok=True)
    OAUTH_STATE_PATH.write_text(
        json.dumps({"state": state, "code_verifier": code_verifier}),
        encoding="utf-8",
    )


def _load_oauth_state() -> dict:
    if not OAUTH_STATE_PATH.exists():
        return {}
    try:
        return json.loads(OAUTH_STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def build_auth_url() -> str:
    TOKEN_PATH.parent.mkdir(parents=True, exist_ok=True)
    flow = Flow.from_client_config(
        _client_config(),
        scopes=SCOPES,
        redirect_uri=get_redirect_uri(),
        autogenerate_code_verifier=True,
    )
    auth_url, state = flow.authorization_url(
        prompt="consent",
        access_type="offline",
        include_granted_scopes="true",
    )
    _save_oauth_state(state=state, code_verifier=getattr(flow, "code_verifier", None))
    return auth_url


def exchange_code(code: str, state: Optional[str] = None) -> Credentials:
    saved = _load_oauth_state()
    code_verifier = saved.get("code_verifier")
    if not code_verifier:
        raise ValueError(
            "Missing OAuth code verifier. Start login again from /api/google/connect "
            "(do not reuse an old Google redirect link)."
        )

    flow = Flow.from_client_config(
        _client_config(),
        scopes=SCOPES,
        redirect_uri=get_redirect_uri(),
        state=state or saved.get("state"),
        autogenerate_code_verifier=False,
    )
    flow.code_verifier = code_verifier
    flow.fetch_token(code=code)

    creds = flow.credentials
    TOKEN_PATH.parent.mkdir(parents=True, exist_ok=True)
    TOKEN_PATH.write_text(creds.to_json(), encoding="utf-8")
    if OAUTH_STATE_PATH.exists():
        OAUTH_STATE_PATH.unlink()
    return creds
