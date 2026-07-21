import os
import re
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from database.database import DatabaseAgent
from graph.state import MeetingState, append_error, get_initial_state, update_state_step
from services.calendar_service import create_calendar_event
from services.email_service import send_email
from utils.gemini import get_gemini_client


class MeetingWorkflow:
    """
    12-agent hierarchical orchestration:
    Executive Supervisor -> Intent -> Context -> Memory -> Planner -> Validation ->
    Task routing (Document/Search/Calendar/Email/Database) -> Approval -> Execution.
    """

    def __init__(self):
        self.gemini = get_gemini_client()
        self.db = DatabaseAgent()

    def _intent_agent(self, state: MeetingState) -> None:
        update_state_step(state, "intent_detection")
        fallback = {
            "primary_intent": "meeting",
            "intents": ["meeting", "email"],
            "needs_calendar": True,
            "needs_email": True,
            "needs_document": bool(state.get("uploaded_file_path")),
            "needs_search": False,
            "confidence": 0.7,
        }
        prompt = f"""
        Classify user intent. Return strict JSON with keys:
        primary_intent, intents, needs_calendar, needs_email, needs_document, needs_search, confidence.
        User input: {state['user_message']}
        """
        state["intent"] = self.gemini.generate_json(prompt, fallback)

    def _context_agent(self, state: MeetingState) -> None:
        update_state_step(state, "context_extraction")
        tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")
        fallback = {
            "title": "Meeting",
            "participants": [],
            "date": tomorrow,
            "time": "15:00",
            "duration_minutes": 60,
            "location": "Online",
            "agenda": ["Discussion"],
            "separate_email_recipients": state.get("separate_email_recipients", []),
        }
        prompt = f"""
        Extract structured meeting context from user text.
        Return JSON:
        title (string), participants (array), date (YYYY-MM-DD), time (HH:MM 24h),
        duration_minutes (int), location (string), agenda (array of strings), separate_email_recipients (array).
        User text: {state['user_message']}
        """
        state["context"] = self.gemini.generate_json(prompt, fallback)
        self._enrich_context_from_message(state)

    def _enrich_context_from_message(self, state: MeetingState) -> None:
        message = state["user_message"]
        ctx = state["context"]
        participants = ctx.get("participants") or []

        emails = re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", message)
        for email in emails:
            if email not in participants:
                participants.append(email)

        if not participants:
            with_match = re.search(
                r"(?:with|invite|inviting|meet|meeting with)\s+(.+?)(?:\s+(?:tomorrow|today|at|on|for|next)\b|$)",
                message,
                re.IGNORECASE,
            )
            if with_match:
                raw_names = re.split(r"\s+and\s+|,", with_match.group(1))
                for name in raw_names:
                    cleaned = re.sub(
                        r"\s+(tomorrow|today|at|on|for|next).*$",
                        "",
                        name.strip(" ."),
                        flags=re.IGNORECASE,
                    )
                    if cleaned and cleaned.lower() not in {"them", "team", "everyone"}:
                        participants.append(cleaned)

        ctx["participants"] = participants
        separate = state.get("separate_email_recipients") or []
        for recipient in separate:
            if "@" in recipient and recipient not in participants:
                participants.append(recipient)
        ctx["participants"] = participants
        if not ctx.get("title") or ctx.get("title") == "Meeting":
            ctx["title"] = "Meeting with " + ", ".join(participants[:3]) if participants else "Meeting"

        if "tomorrow" in message.lower() and not ctx.get("date"):
            ctx["date"] = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")

        time_match = re.search(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)?", message, re.IGNORECASE)
        if time_match and (not ctx.get("time") or ctx.get("time") == "15:00"):
            hour = int(time_match.group(1))
            minute = int(time_match.group(2) or 0)
            meridiem = (time_match.group(3) or "").lower()
            if meridiem == "pm" and hour < 12:
                hour += 12
            if meridiem == "am" and hour == 12:
                hour = 0
            ctx["time"] = f"{hour:02d}:{minute:02d}"

        state["context"] = ctx

    def _memory_agent(self, state: MeetingState) -> None:
        update_state_step(state, "memory_lookup")
        participants = state["context"].get("participants", [])
        memory = self.db.get_participant_preferences(participants)
        state["memory"] = {"participant_preferences": memory}
        if participants and memory:
            for p in participants:
                pref = memory.get(p.lower())
                if pref and not state["context"].get("time"):
                    state["context"]["time"] = pref.get("preferred_time", "15:00")

    def _planner_agent(self, state: MeetingState) -> None:
        update_state_step(state, "task_planning")
        ctx = state["context"]
        plan = [
            {"step": "validate", "agent": "validation_agent"},
            {"step": "save_meeting", "agent": "database_agent"},
        ]
        if state["intent"].get("needs_document"):
            plan.append({"step": "process_document", "agent": "document_agent"})
        if state["intent"].get("needs_search"):
            plan.append({"step": "search", "agent": "search_agent"})
        if state["intent"].get("needs_calendar", True):
            plan.append({"step": "create_calendar", "agent": "calendar_agent"})
        if state["intent"].get("needs_email", True):
            plan.append({"step": "prepare_emails", "agent": "email_agent"})
        plan.extend(
            [
                {"step": "request_approval", "agent": "approval_agent"},
                {"step": "execute", "agent": "execution_agent"},
                {"step": "store_history", "agent": "database_agent"},
            ]
        )
        state["execution_plan"] = plan
        state["meeting_plan"] = {
            "title": ctx.get("title", "Meeting"),
            "participants": ctx.get("participants", []),
            "date": ctx.get("date"),
            "time": ctx.get("time"),
            "duration_minutes": ctx.get("duration_minutes", 60),
            "location": ctx.get("location", "Online"),
            "agenda": ctx.get("agenda", []),
        }

    def _validation_agent(self, state: MeetingState) -> None:
        update_state_step(state, "validation")
        plan = state["meeting_plan"]
        issues = []
        if not plan.get("participants"):
            issues.append("Missing participants")
        if not plan.get("date"):
            issues.append("Missing meeting date")
        if not plan.get("time"):
            issues.append("Missing meeting time")
        valid = len(issues) == 0
        state["validation"] = {"valid": valid, "issues": issues}
        if not valid:
            append_error(state, f"Validation failed: {', '.join(issues)}")

    def _document_agent(self, state: MeetingState) -> None:
        update_state_step(state, "document_processing")
        path = state.get("uploaded_file_path")
        if not path or not os.path.exists(path):
            state["document"] = {"available": False}
            return
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                raw = f.read()
        except Exception:
            raw = ""
        if not raw:
            state["document"] = {"available": True, "summary": "Document uploaded but content could not be parsed."}
            return
        summary = self.gemini.generate_text(
            f"Summarize this document in <= 7 bullet points:\n\n{raw[:12000]}",
            fallback=raw[:800] + ("..." if len(raw) > 800 else ""),
        )
        state["document"] = {
            "available": True,
            "path": path,
            "summary": summary,
            "attach_document": state.get("send_document_as_attachment", False),
            "include_summary": state.get("send_document_summary", False),
        }

    def _search_agent(self, state: MeetingState) -> None:
        update_state_step(state, "search")
        state["search_results"] = []

    def _calendar_agent(self, state: MeetingState) -> None:
        update_state_step(state, "calendar_preparation")
        plan = state["meeting_plan"]
        start = f"{plan['date']}T{plan['time']}:00"
        duration = int(plan.get("duration_minutes", 60))
        h, m = map(int, plan["time"].split(":"))
        end_dt = datetime.strptime(f"{plan['date']} {h:02d}:{m:02d}", "%Y-%m-%d %H:%M") + timedelta(minutes=duration)
        state["calendar_event"] = {
            "summary": plan["title"],
            "description": "Agenda: " + ", ".join(plan.get("agenda", [])),
            "start_time": start,
            "end_time": end_dt.strftime("%Y-%m-%dT%H:%M:00"),
            "attendees": plan.get("participants", []),
            "location": plan.get("location", "Online"),
            "conflicts": [],
        }

    def _email_agent(self, state: MeetingState) -> None:
        update_state_step(state, "email_preparation")
        plan = state["meeting_plan"]
        participants = list(plan.get("participants", []))
        for recipient in state.get("separate_email_recipients", []):
            if "@" in recipient and recipient not in participants:
                participants.append(recipient)
        summary_block = ""
        if state.get("send_document_summary") and state.get("document", {}).get("summary"):
            summary_block = f"\n\nDocument Summary:\n{state['document'].get('summary', '')}"
        body = (
            f"Hello,\n\nYou are invited to: {plan['title']}\n"
            f"Date: {plan['date']}\nTime: {plan['time']}\n"
            f"Duration: {plan.get('duration_minutes', 60)} minutes\n"
            f"Location: {plan.get('location', 'Online')}\n"
            f"Agenda: {', '.join(plan.get('agenda', []))}\n{summary_block}\n\nRegards"
        )
        email_packets = [
            {
                "type": "invitation",
                "to": [p for p in participants if "@" in p],
                "subject": f"Invitation: {plan['title']}",
                "body": body,
                "attachments": [state["document"]["path"]] if state.get("document", {}).get("attach_document") else [],
            }
        ]
        if state.get("separate_email_recipients"):
            separate_only = [
                r for r in state["separate_email_recipients"]
                if r not in participants
            ]
            if separate_only:
                email_packets.append(
                    {
                        "type": "separate_email",
                        "to": separate_only,
                        "subject": f"Note about {plan['title']}",
                        "body": body,
                        "attachments": [],
                    }
                )
        state["email_packets"] = email_packets

    def _database_agent_save(self, state: MeetingState) -> None:
        update_state_step(state, "database_save")
        plan = state["meeting_plan"]
        meeting = self.db.save_meeting(
            title=plan["title"],
            participants=plan.get("participants", []),
            date=plan["date"],
            time=plan["time"],
            duration=f"{plan.get('duration_minutes', 60)} minutes",
            status="planned",
            email_text=state["email_packets"][0]["body"] if state.get("email_packets") else None,
            calendar_event_id=state.get("calendar_event_id"),
        )
        state["meeting_id"] = meeting["id"]

    def _approval_agent(self, state: MeetingState, approved: Optional[bool]) -> bool:
        update_state_step(state, "approval")
        needs_approval = bool(state.get("calendar_event") or state.get("email_packets"))
        state["approval_required"] = needs_approval
        if not needs_approval:
            state["approval_status"] = "approved"
            return True
        state["approval_step"] = "execution"
        state["approval_prompt"] = "Approve creating calendar event and sending emails?"
        if approved is None:
            state["approval_status"] = "pending"
            return False
        state["approval_status"] = "approved" if approved else "rejected"
        return approved

    def _execution_agent(self, state: MeetingState) -> None:
        update_state_step(state, "execution")
        if state.get("approval_status") != "approved":
            append_error(state, "Execution blocked: approval not granted")
            return

        execution_details = {"emails": [], "calendar": None}

        if state.get("calendar_event"):
            cal = state["calendar_event"]
            cal_result = create_calendar_event(
                summary=cal.get("summary", "Meeting"),
                description=cal.get("description", ""),
                start_time=cal.get("start_time", ""),
                end_time=cal.get("end_time", ""),
                attendees=cal.get("attendees", []),
                location=cal.get("location", "Online"),
            )
            execution_details["calendar"] = cal_result
            if cal_result.get("created"):
                state["calendar_event_id"] = cal_result.get("event_id")
                state["calendar_created"] = True
                if cal_result.get("meet_link"):
                    state["calendar_event"]["meet_link"] = cal_result["meet_link"]
            else:
                append_error(state, f"Calendar failed: {cal_result.get('error', 'unknown error')}")

        if state.get("email_packets"):
            sent_any = False
            for packet in state["email_packets"]:
                email_result = send_email(
                    to=packet.get("to", []),
                    subject=packet.get("subject", "Meeting Invitation"),
                    body=packet.get("body", ""),
                    attachments=packet.get("attachments"),
                )
                execution_details["emails"].append(email_result)
                if email_result.get("sent"):
                    sent_any = True
                else:
                    append_error(state, f"Email failed: {email_result.get('error', 'unknown error')}")
            state["email_sent"] = sent_any

        state["execution_result"] = {
            "calendar_created": state.get("calendar_created", False),
            "email_sent": state.get("email_sent", False),
            "executed_at": datetime.now().isoformat(),
            "details": execution_details,
        }

    def _database_agent_history(self, state: MeetingState) -> None:
        update_state_step(state, "history_saved")
        if state.get("meeting_id"):
            self.db.update_meeting(
                state["meeting_id"],
                status="completed" if not state.get("error") else "failed",
                calendar_event_id=state.get("calendar_event_id"),
                email_text=state["email_packets"][0]["body"] if state.get("email_packets") else None,
            )
        for p in state["meeting_plan"].get("participants", []):
            self.db.upsert_participant_preference(p, preferred_time=state["meeting_plan"].get("time", "15:00"))

    def _reflect(self, state: MeetingState) -> None:
        missing = []
        if state["intent"].get("needs_calendar") and not state.get("calendar_event"):
            missing.append("calendar")
        if state["intent"].get("needs_email") and not state.get("email_packets"):
            missing.append("email")
        state["reflection"] = {"missing_steps": missing, "notes": ["reflection complete"]}
        if missing:
            append_error(state, f"Reflection found missing steps: {', '.join(missing)}")

    def run(
        self,
        user_message: str,
        uploaded_file_path: Optional[str] = None,
        separate_email_recipients: Optional[List[str]] = None,
        send_document_as_attachment: bool = False,
        send_document_summary: bool = False,
        approved: Optional[bool] = None,
    ) -> MeetingState:
        state = get_initial_state(
            user_message=user_message,
            uploaded_file_path=uploaded_file_path,
            separate_email_recipients=separate_email_recipients,
            send_document_as_attachment=send_document_as_attachment,
            send_document_summary=send_document_summary,
        )
        self._intent_agent(state)
        self._context_agent(state)
        self._memory_agent(state)
        self._planner_agent(state)
        self._validation_agent(state)
        if state.get("error"):
            return state
        if state["intent"].get("needs_document"):
            self._document_agent(state)
        if state["intent"].get("needs_search"):
            self._search_agent(state)
        if state["intent"].get("needs_calendar", True):
            self._calendar_agent(state)
        if state["intent"].get("needs_email", True):
            self._email_agent(state)
        self._database_agent_save(state)
        self._reflect(state)
        if state.get("error"):
            return state
        approved_now = self._approval_agent(state, approved=approved)
        if not approved_now:
            return state
        self._execution_agent(state)
        self._database_agent_history(state)
        update_state_step(state, "completed")
        return state


workflow = MeetingWorkflow()