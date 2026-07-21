from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime

from graph.workflow import MeetingWorkflow
from database.database import DatabaseAgent
from services.google_auth import build_auth_url, is_authenticated

api_app = FastAPI(title="Meeting Planner API")

workflow = MeetingWorkflow()
db_agent = DatabaseAgent()
pending_requests: Dict[int, Dict[str, Any]] = {}


class MeetingRequest(BaseModel):
    message: str = Field(..., description="Natural language meeting request")
    uploaded_file_path: Optional[str] = Field(None, description="Path to uploaded document")
    separate_email_recipients: List[str] = Field(default_factory=list)
    send_document_as_attachment: bool = False
    send_document_summary: bool = False
    auto_approve: bool = False


class ApprovalRequest(BaseModel):
    meeting_id: int
    approved: bool


class MeetingListResponse(BaseModel):
    meetings: List[dict]


@api_app.get("/google/auth")
async def google_auth():
    try:
        auth_url = build_auth_url()
        return RedirectResponse(auth_url)
    except Exception as exc:
        return HTMLResponse(
            f"""
            <html><body style="font-family:Arial;max-width:720px;margin:40px auto;padding:20px;">
            <h2>Google connection failed</h2>
            <p><b>Error:</b> {exc}</p>
            <h3>Fix checklist</h3>
            <ol>
              <li>Start API: <code>python app.py</code></li>
              <li>Set <code>GMAIL_CLIENT_ID</code> and <code>GMAIL_CLIENT_SECRET</code> in <code>.env</code></li>
              <li>In Google Cloud Console, add redirect URI:<br>
              <code>http://localhost:8000/oauth2callback</code></li>
              <li>Enable Gmail API and Google Calendar API</li>
            </ol>
            <p><a href="/api/google/connect">Back to setup page</a></p>
            </body></html>
            """,
            status_code=500,
        )


@api_app.get("/google/connect")
async def google_connect_page():
    connected = is_authenticated()
    status = "Connected" if connected else "Not connected"
    status_color = "#1b8a3a" if connected else "#b45309"
    try:
        auth_url = build_auth_url()
        auth_button = f'<a href="{auth_url}" style="background:#1a73e8;color:white;padding:12px 20px;border-radius:8px;text-decoration:none;">Connect Google Account</a>'
    except Exception as exc:
        auth_button = f'<p style="color:#b91c1c;"><b>Cannot start OAuth:</b> {exc}</p>'

    return HTMLResponse(
        f"""
        <html><body style="font-family:Arial;max-width:820px;margin:40px auto;padding:24px;line-height:1.5;">
          <h1>Connect Google (Gmail + Calendar)</h1>
          <p>Status: <b style="color:{status_color};">{status}</b></p>
          <p>This uses <b>localhost OAuth</b>. Your app runs locally, Google login happens on Google servers,
          then Google redirects back to your local app at <code>http://localhost:8000/oauth2callback</code>.</p>
          <p>{auth_button}</p>
          <hr>
          <h3>One-time Google Cloud setup</h3>
          <ol>
            <li>Open Google Cloud Console -> APIs & Services -> Credentials</li>
            <li>Create OAuth Client ID (Web application)</li>
            <li>Add Authorized redirect URI:<br><code>http://localhost:8000/oauth2callback</code></li>
            <li>Enable APIs: Gmail API + Google Calendar API</li>
            <li>Copy Client ID/Secret into <code>.env</code></li>
          </ol>
          <h3>Run servers</h3>
          <pre>python app.py
streamlit run frontend/streamlit_app.py</pre>
          <p>Then open Streamlit and approve a meeting with a real email like <code>name@gmail.com</code>.</p>
        </body></html>
        """
    )


@api_app.get("/google/status")
async def google_status():
    return {"connected": is_authenticated()}


@api_app.post("/meetings")
async def create_meeting(request: MeetingRequest):
    try:
        approved = True if request.auto_approve else None
        result = workflow.run(
            user_message=request.message,
            uploaded_file_path=request.uploaded_file_path,
            separate_email_recipients=request.separate_email_recipients,
            send_document_as_attachment=request.send_document_as_attachment,
            send_document_summary=request.send_document_summary,
            approved=approved,
        )
        if result.get("meeting_id") and result.get("approval_status") == "pending":
            pending_requests[result["meeting_id"]] = request.model_dump()
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@api_app.post("/meetings/{meeting_id}/approve")
async def approve_meeting_step(meeting_id: int, request: ApprovalRequest):
    payload = pending_requests.get(meeting_id)
    if not payload:
        raise HTTPException(status_code=404, detail="Meeting not found")
    result = workflow.run(
        user_message=payload["message"],
        uploaded_file_path=payload.get("uploaded_file_path"),
        separate_email_recipients=payload.get("separate_email_recipients", []),
        send_document_as_attachment=payload.get("send_document_as_attachment", False),
        send_document_summary=payload.get("send_document_summary", False),
        approved=request.approved,
    )
    if request.approved:
        pending_requests.pop(meeting_id, None)
    return result


@api_app.get("/meetings", response_model=MeetingListResponse)
async def list_meetings():
    meetings = db_agent.get_all_meetings()
    return MeetingListResponse(meetings=meetings)


@api_app.get("/meetings/{meeting_id}")
async def get_meeting(meeting_id: int):
    meeting = db_agent.get_meeting(meeting_id)
    if not meeting:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return meeting


@api_app.delete("/meetings/{meeting_id}")
async def delete_meeting(meeting_id: int):
    success = db_agent.delete_meeting(meeting_id)
    if not success:
        raise HTTPException(status_code=404, detail="Meeting not found")
    return {"message": "Meeting deleted successfully"}


@api_app.get("/health")
async def health_check():
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}