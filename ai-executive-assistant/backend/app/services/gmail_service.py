from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from app.core.config import settings
from app.core.security import decrypt_google_tokens
import base64
import email as email_lib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import List, Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)


def get_gmail_service(google_tokens_json: str):
    """Build Gmail API service from stored user tokens."""
    tokens = decrypt_google_tokens(google_tokens_json)
    creds = Credentials(
        token=tokens.get("access_token"),
        refresh_token=tokens.get("refresh_token"),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=settings.GOOGLE_CLIENT_ID,
        client_secret=settings.GOOGLE_CLIENT_SECRET,
        scopes=settings.GOOGLE_SCOPES,
    )
    return build("gmail", "v1", credentials=creds)


def get_people_service(google_tokens_json: str):
    """Build Google People API service."""
    tokens = decrypt_google_tokens(google_tokens_json)
    creds = Credentials(
        token=tokens.get("access_token"),
        refresh_token=tokens.get("refresh_token"),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=settings.GOOGLE_CLIENT_ID,
        client_secret=settings.GOOGLE_CLIENT_SECRET,
        scopes=settings.GOOGLE_SCOPES,
    )
    return build("people", "v1", credentials=creds)


async def fetch_emails(
    google_tokens_json: str,
    max_results: int = 50,
    label_ids: Optional[List[str]] = None,
    query: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Fetch emails from Gmail API."""
    try:
        service = get_gmail_service(google_tokens_json)
        params = {
            "userId": "me",
            "maxResults": max_results,
        }
        if label_ids:
            params["labelIds"] = label_ids
        if query:
            params["q"] = query

        result = service.users().messages().list(**params).execute()
        messages = result.get("messages", [])
        emails = []

        for msg in messages:
            try:
                msg_detail = service.users().messages().get(
                    userId="me", id=msg["id"], format="full"
                ).execute()
                emails.append(parse_email_message(msg_detail))
            except HttpError as e:
                logger.error(f"Error fetching email {msg['id']}: {e}")

        return emails
    except Exception as e:
        logger.error(f"Gmail fetch error: {e}")
        return []


def parse_email_message(msg: dict) -> Dict[str, Any]:
    """Parse Gmail API message into structured format."""
    headers = {h["name"].lower(): h["value"] for h in msg.get("payload", {}).get("headers", [])}
    
    body_text = ""
    body_html = ""
    
    def extract_body(payload):
        nonlocal body_text, body_html
        mime_type = payload.get("mimeType", "")
        
        if "parts" in payload:
            for part in payload["parts"]:
                extract_body(part)
        else:
            data = payload.get("body", {}).get("data", "")
            if data:
                decoded = base64.urlsafe_b64decode(data + "==").decode("utf-8", errors="ignore")
                if mime_type == "text/plain":
                    body_text = decoded
                elif mime_type == "text/html":
                    body_html = decoded

    extract_body(msg.get("payload", {}))

    return {
        "gmail_id": msg["id"],
        "thread_id": msg.get("threadId"),
        "subject": headers.get("subject", "(No Subject)"),
        "sender": headers.get("from", ""),
        "recipients": headers.get("to", "").split(","),
        "body_text": body_text,
        "body_html": body_html,
        "snippet": msg.get("snippet", ""),
        "labels": msg.get("labelIds", []),
        "has_attachments": any(
            p.get("filename") for p in msg.get("payload", {}).get("parts", [])
        ),
        "received_at": int(msg.get("internalDate", 0)) / 1000,
    }


async def send_email(
    google_tokens_json: str,
    to: str,
    subject: str,
    body: str,
    thread_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Send an email via Gmail API."""
    service = get_gmail_service(google_tokens_json)
    
    message = MIMEText(body, "html")
    message["to"] = to
    message["subject"] = subject
    
    raw = base64.urlsafe_b64encode(message.as_bytes()).decode()
    body_payload = {"raw": raw}
    if thread_id:
        body_payload["threadId"] = thread_id
    
    sent = service.users().messages().send(userId="me", body=body_payload).execute()
    return {"id": sent["id"], "threadId": sent.get("threadId")}


async def mark_as_read(google_tokens_json: str, message_id: str) -> bool:
    """Mark a Gmail message as read."""
    try:
        service = get_gmail_service(google_tokens_json)
        service.users().messages().modify(
            userId="me",
            id=message_id,
            body={"removeLabelIds": ["UNREAD"]},
        ).execute()
        return True
    except Exception as e:
        logger.error(f"Mark as read error: {e}")
        return False


async def setup_gmail_watch(google_tokens_json: str, webhook_url: str) -> Dict:
    """Setup Gmail push notifications (webhook)."""
    service = get_gmail_service(google_tokens_json)
    request = {
        "labelIds": ["INBOX"],
        "topicName": f"projects/{settings.GOOGLE_CLIENT_ID.split('-')[0]}/topics/gmail-notifications",
    }
    response = service.users().watch(userId="me", body=request).execute()
    return response


async def fetch_contacts(google_tokens_json: str, max_results: int = 500) -> List[Dict]:
    """Fetch contacts from Google People API."""
    try:
        service = get_people_service(google_tokens_json)
        results = service.people().connections().list(
            resourceName="people/me",
            pageSize=max_results,
            personFields="names,emailAddresses,phoneNumbers,organizations,photos",
        ).execute()
        
        contacts = []
        for person in results.get("connections", []):
            names = person.get("names", [{}])
            emails = person.get("emailAddresses", [{}])
            phones = person.get("phoneNumbers", [{}])
            orgs = person.get("organizations", [{}])
            photos = person.get("photos", [{}])
            
            contacts.append({
                "google_contact_id": person.get("resourceName"),
                "name": names[0].get("displayName", "") if names else "",
                "email": emails[0].get("value", "") if emails else "",
                "phone": phones[0].get("value", "") if phones else "",
                "company": orgs[0].get("name", "") if orgs else "",
                "position": orgs[0].get("title", "") if orgs else "",
                "photo_url": photos[0].get("url", "") if photos else "",
            })
        return contacts
    except Exception as e:
        logger.error(f"Contacts fetch error: {e}")
        return []
