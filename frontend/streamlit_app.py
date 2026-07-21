import streamlit as st
import requests
import os
from pathlib import Path

API_BASE = os.getenv("API_BASE", "http://localhost:8000/api")

st.set_page_config(
    page_title="Smart Meeting Planner",
    page_icon="📅",
    layout="wide",
    initial_sidebar_state="expanded",
)

def init_session_state():
    if "meetings" not in st.session_state:
        st.session_state.meetings = []
    if "current_meeting" not in st.session_state:
        st.session_state.current_meeting = None
    if "pending_approval" not in st.session_state:
        st.session_state.pending_approval = None

def load_meetings():
    try:
        response = requests.get(f"{API_BASE}/meetings", timeout=10)
        if response.status_code == 200:
            return response.json().get("meetings", [])
    except Exception as e:
        st.error(f"Failed to load meetings: {e}")
    return []

def create_meeting(payload: dict):
    try:
        response = requests.post(
            f"{API_BASE}/meetings",
            json=payload,
            timeout=180
        )
        if response.status_code >= 400:
            return {"error": response.text}
        return response.json()
    except Exception as e:
        return {"error": str(e)}

def approve_step(meeting_id: int, approved: bool):
    try:
        response = requests.post(
            f"{API_BASE}/meetings/{meeting_id}/approve",
            json={"meeting_id": meeting_id, "approved": approved},
            timeout=180
        )
        return response.json()
    except Exception as e:
        return {"error": str(e)}

def check_google_connection():
    try:
        response = requests.get(f"{API_BASE}/google/status", timeout=5)
        if response.status_code == 200:
            return response.json()
    except Exception:
        pass
    return {"connected": False}

def main():
    init_session_state()
    
    st.title("📅 Smart Meeting Planner")
    st.markdown("Multi-agent AI system for planning, scheduling, and managing meetings")
    
    with st.sidebar:
        st.header("Navigation")
        page = st.radio("Go to", ["Create Meeting", "My Meetings", "About"])
        
        st.divider()
        google_status = check_google_connection()
        if google_status.get("connected"):
            st.success("Google connected")
        else:
            st.warning("Google not connected")
            st.link_button("Open Google Setup Page", "http://localhost:8000/api/google/connect")
            st.caption("Start API first: python app.py")
        
        st.divider()
        st.caption("Built with LangGraph, FastAPI, Gemini, SQLite, Streamlit")
    
    if page == "Create Meeting":
        create_meeting_page()
    elif page == "My Meetings":
        my_meetings_page()
    else:
        about_page()

def create_meeting_page():
    st.header("Create New Meeting")
    st.markdown("Describe your meeting in natural language. The AI will parse the details and create a plan.")
    
    example_requests = [
        "Schedule a meeting with Ali tomorrow at 3 PM for 1 hour",
        "Set up a project review meeting with the team on Friday at 10 AM",
        "Book a call with Sarah for next Monday at 2 PM for 30 minutes",
    ]
    
    with st.expander("💡 Example requests"):
        for ex in example_requests:
            st.code(ex)
    
    user_message = st.text_area(
        "Meeting Request",
        placeholder="e.g., Schedule a meeting with Ali tomorrow at 3 PM for 1 hour",
        height=100,
    )
    uploaded = st.file_uploader("Upload optional document", type=["txt", "md", "csv", "json"])
    send_summary = st.checkbox("Summarize uploaded document and include in email", value=True)
    send_attachment = st.checkbox("Attach full uploaded document in email", value=False)
    separate_recipients = st.text_input("Separate email recipients (comma-separated, optional)")
    
    col1, col2 = st.columns([1, 4])
    with col1:
        if st.button("🚀 Plan Meeting", type="primary", use_container_width=True):
            if user_message.strip():
                with st.spinner("AI agents are planning your meeting..."):
                    payload = {"message": user_message}
                    upload_path = None
                    if uploaded:
                        uploads_dir = Path("uploads")
                        uploads_dir.mkdir(exist_ok=True)
                        upload_path = uploads_dir / uploaded.name
                        upload_path.write_bytes(uploaded.getbuffer())
                        payload["uploaded_file_path"] = str(upload_path.resolve())
                    payload["send_document_summary"] = bool(send_summary)
                    payload["send_document_as_attachment"] = bool(send_attachment)
                    payload["separate_email_recipients"] = [x.strip() for x in separate_recipients.split(",") if x.strip()]
                    payload["auto_approve"] = False
                    result = create_meeting(payload)
                    st.session_state.current_meeting = result
                    
                    if result.get("error"):
                        st.error(f"Error: {result['error']}")
                    else:
                        st.session_state.meetings = load_meetings()
                        st.success("Meeting planned successfully!")
                        st.rerun()
            else:
                st.warning("Please enter a meeting request")
    
    if st.session_state.current_meeting:
        display_meeting_result(st.session_state.current_meeting)

def display_meeting_result(result: dict):
    st.divider()
    st.subheader("Meeting Plan")
    
    meeting_plan = result.get("meeting_plan", {})
    email_packets = result.get("email_packets", [])
    calendar_event = result.get("calendar_event", {})
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("**Meeting Details**")
        st.info(f"**Title:** {meeting_plan.get('title', 'N/A')}")
        st.info(f"**Date:** {meeting_plan.get('date', 'N/A')}")
        st.info(f"**Time:** {meeting_plan.get('time', 'N/A')}")
        duration = meeting_plan.get("duration") or f"{meeting_plan.get('duration_minutes', 60)} minutes"
        st.info(f"**Duration:** {duration}")
        st.info(f"**Location:** {meeting_plan.get('location', 'Online')}")
        st.info(f"**Participants:** {', '.join(meeting_plan.get('participants', []))}")
        if not any("@" in p for p in meeting_plan.get("participants", [])):
            st.warning("Add a valid email address (e.g. name@gmail.com) to send invitations.")
        
        if meeting_plan.get("agenda"):
            st.markdown("**Agenda:**")
            for item in meeting_plan["agenda"]:
                st.write(f"• {item}")
    
    with col2:
        if email_packets:
            st.markdown("**Email Drafts**")
            with st.container(border=True):
                for idx, packet in enumerate(email_packets):
                    packet_type = packet.get("type", f"email_{idx}")
                    st.text_input(
                        "Subject",
                        value=packet.get("subject", ""),
                        disabled=True,
                        key=f"email_subject_{packet_type}_{idx}",
                    )
                    st.text_area(
                        "Body",
                        value=packet.get("body", ""),
                        height=160,
                        disabled=True,
                        key=f"email_body_{packet_type}_{idx}",
                    )
                    st.caption(f"Type: {packet.get('type')} | To: {', '.join(packet.get('to', []))}")
        
        if calendar_event:
            st.markdown("**Calendar Event**")
            with st.container(border=True):
                st.text_input("Summary", value=calendar_event.get("summary", ""), disabled=True, key="cal_summary")
                st.text_input("Start", value=calendar_event.get("start_time", ""), disabled=True, key="cal_start")
                st.text_input("End", value=calendar_event.get("end_time", ""), disabled=True, key="cal_end")
    
    if result.get("meeting_id"):
        st.success(f"Meeting saved to database (ID: {result['meeting_id']})")
    
    if result.get("calendar_created"):
        st.success("Calendar event created")
        meet_link = calendar_event.get("meet_link")
        if meet_link:
            st.markdown(f"**Google Meet:** {meet_link}")
    if result.get("email_sent"):
        st.success("Email sent to recipients")

    execution = result.get("execution_result", {})
    if execution.get("details"):
        with st.expander("Execution details"):
            st.json(execution["details"])

    if result.get("errors"):
        for err in result["errors"]:
            st.error(err)

    if result.get("approval_status") == "pending":
        st.warning("⏳ Waiting for approval")
        handle_approval_ui(result)

def handle_approval_ui(result: dict):
    prompt = result.get("approval_prompt", "")
    st.markdown("### Approval Required")
    st.warning(prompt)
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("✅ Approve", type="primary", use_container_width=True, key="approve_btn"):
            meeting_id = result.get("meeting_id")
            if meeting_id:
                response = approve_step(meeting_id, True)
                st.session_state.current_meeting = response
                st.session_state.meetings = load_meetings()
                st.success("Approved")
                st.rerun()
    with col2:
        if st.button("❌ Reject", use_container_width=True, key="reject_btn"):
            meeting_id = result.get("meeting_id")
            if meeting_id:
                response = approve_step(meeting_id, False)
                st.session_state.current_meeting = response
                st.session_state.meetings = load_meetings()
                st.error("Rejected")
                st.rerun()

def my_meetings_page():
    st.header("My Meetings")
    
    col1, col2 = st.columns([3, 1])
    with col2:
        if st.button("🔄 Refresh", use_container_width=True):
            st.rerun()
    
    meetings = load_meetings()
    st.session_state.meetings = meetings
    
    if not meetings:
        st.info("No meetings yet. Create your first meeting!")
        return
    
    for meeting in meetings:
        with st.expander(f"📌 {meeting['title']} - {meeting['date']} at {meeting['time']}"):
            col1, col2 = st.columns(2)
            with col1:
                st.write(f"**Status:** {meeting['status']}")
                st.write(f"**Participants:** {meeting['participants']}")
                st.write(f"**Duration:** {meeting['duration']}")
                st.write(f"**Location:** {meeting.get('location', 'Online')}")
            with col2:
                if meeting.get("calendar_event_id"):
                    st.write(f"**Calendar:** {meeting['calendar_event_id']}")
                if meeting.get("email_text"):
                    st.write("**Email:** Prepared")
            
            if st.button(f"Delete", key=f"delete_{meeting['id']}"):
                try:
                    requests.delete(f"{API_BASE}/meetings/{meeting['id']}")
                    st.session_state.meetings = load_meetings()
                    st.rerun()
                except Exception as e:
                    st.error(f"Failed to delete: {e}")

def about_page():
    st.header("About Smart Meeting Planner")
    
    st.markdown("""
    ### Architecture
    This is a multi-agent AI system built with:
    - **LangGraph** - Multi-agent workflow orchestration
    - **FastAPI** - REST API backend
    - **Google Gemini** - LLM for natural language processing
    - **SQLite** - Local database storage
    - **Streamlit** - Interactive frontend
    
    ### Agents
    1. **Supervisor Agent** - Analyzes user requests and routes to appropriate agents
    2. **Planner Agent** - Extracts meeting details from natural language
    3. **Database Agent** - Stores meeting information
    4. **Calendar Agent** - Creates calendar events (simulated)
    5. **Email Agent** - Generates professional meeting invitation emails
    6. **Approval Agent** - Human-in-the-loop approval for sensitive actions
    
    ### Workflow
    ```
    User Request
       ↓
    Supervisor
       ↓
    Planner → Database → Calendar → Approval → Email → Approval → Done
    ```
    
    ### Features
    ✅ Natural language meeting planning  
    ✅ Multi-agent collaboration  
    ✅ Human-in-the-loop approvals  
    ✅ Database persistence  
    ✅ Calendar event generation  
    ✅ Professional email drafting  
    ✅ REST API + Web UI  
    
    ### Setup
    1. Set `GEMINI_API_KEY` in environment variables
    2. Install dependencies: `pip install -r requirements.txt`
    3. Run API: `python app.py`
    4. Run UI: `streamlit run frontend/streamlit_app.py`
    """)

if __name__ == "__main__":
    main()