from typing import TypedDict, Optional, List, Dict, Any
from datetime import datetime


class MeetingState(TypedDict):
    user_message: str
    uploaded_file_path: Optional[str]
    separate_email_recipients: List[str]
    send_document_as_attachment: bool
    send_document_summary: bool
    intent: Dict[str, Any]
    context: Dict[str, Any]
    memory: Dict[str, Any]
    execution_plan: List[Dict[str, Any]]
    validation: Dict[str, Any]
    reflection: Dict[str, Any]
    routing: List[str]
    meeting_plan: Dict[str, Any]
    document: Dict[str, Any]
    search_results: List[Dict[str, Any]]
    calendar_event: Dict[str, Any]
    email_packets: List[Dict[str, Any]]
    execution_result: Dict[str, Any]
    meeting_id: Optional[int]
    calendar_event_id: Optional[str]
    calendar_created: bool
    email_sent: bool
    approval_required: bool
    approval_step: str
    approval_prompt: str
    approval_status: Optional[str]
    retries: Dict[str, int]
    errors: List[str]
    error: Optional[str]
    step: str
    created_at: str
    updated_at: str


def get_initial_state(
    user_message: str,
    uploaded_file_path: Optional[str] = None,
    separate_email_recipients: Optional[List[str]] = None,
    send_document_as_attachment: bool = False,
    send_document_summary: bool = False,
) -> MeetingState:
    now = datetime.now().isoformat()
    return {
        "user_message": user_message,
        "uploaded_file_path": uploaded_file_path,
        "separate_email_recipients": separate_email_recipients or [],
        "send_document_as_attachment": send_document_as_attachment,
        "send_document_summary": send_document_summary,
        "intent": {},
        "context": {},
        "memory": {},
        "execution_plan": [],
        "validation": {"valid": True, "issues": []},
        "reflection": {"missing_steps": [], "notes": []},
        "routing": [],
        "meeting_plan": {},
        "document": {},
        "search_results": [],
        "calendar_event": {},
        "email_packets": [],
        "execution_result": {},
        "meeting_id": None,
        "calendar_event_id": None,
        "calendar_created": False,
        "email_sent": False,
        "approval_required": False,
        "approval_step": "",
        "approval_prompt": "",
        "approval_status": None,
        "retries": {},
        "errors": [],
        "error": None,
        "step": "start",
        "created_at": now,
        "updated_at": now,
    }


def update_state_step(state: MeetingState, step: str) -> MeetingState:
    state["step"] = step
    state["updated_at"] = datetime.now().isoformat()
    return state


def append_error(state: MeetingState, error: str) -> MeetingState:
    state["error"] = error
    state["errors"].append(error)
    state["updated_at"] = datetime.now().isoformat()
    return state
