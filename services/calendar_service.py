import os
from typing import Dict, List, Optional

from googleapiclient.discovery import build

from services.google_auth import get_credentials


def create_calendar_event(
    summary: str,
    description: str,
    start_time: str,
    end_time: str,
    attendees: List[str],
    location: str = "Online",
) -> Dict:
    creds = get_credentials()
    if not creds:
        return {
            "created": False,
            "error": "Google account not connected. Visit http://localhost:8000/api/google/auth",
        }

    timezone = os.getenv("CALENDAR_TIMEZONE", "Asia/Karachi")
    attendee_emails = [{"email": a} for a in attendees if "@" in a]

    event_body = {
        "summary": summary,
        "description": description,
        "location": location,
        "start": {"dateTime": start_time, "timeZone": timezone},
        "end": {"dateTime": end_time, "timeZone": timezone},
        "attendees": attendee_emails,
        "conferenceData": {
            "createRequest": {
                "requestId": f"meet-{start_time.replace(':', '').replace('-', '')}",
                "conferenceSolutionKey": {"type": "hangoutsMeet"},
            }
        },
    }

    try:
        service = build("calendar", "v3", credentials=creds)
        event = (
            service.events()
            .insert(
                calendarId="primary",
                body=event_body,
                conferenceDataVersion=1,
                sendUpdates="all" if attendee_emails else "none",
            )
            .execute()
        )
        meet_link = ""
        if event.get("conferenceData", {}).get("entryPoints"):
            for ep in event["conferenceData"]["entryPoints"]:
                if ep.get("entryPointType") == "video":
                    meet_link = ep.get("uri", "")
                    break

        return {
            "created": True,
            "event_id": event.get("id"),
            "html_link": event.get("htmlLink"),
            "meet_link": meet_link,
        }
    except Exception as exc:
        return {"created": False, "error": str(exc)}
