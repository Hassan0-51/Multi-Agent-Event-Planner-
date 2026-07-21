from graph.state import MeetingState, update_state_step, update_state_error


class ApprovalAgent:
    def __init__(self):
        pass

    def create_approval_prompt(self, state: MeetingState, step: str) -> str:
        meeting_plan = state.get("meeting_plan", {})
        title = meeting_plan.get("title", "Meeting")
        participants = ", ".join(meeting_plan.get("participants", []))
        date = meeting_plan.get("date", "")
        time = meeting_plan.get("time", "")

        if step == "calendar":
            return f"""
            Approve creating a calendar event for:
            - Meeting: {title}
            - Date: {date}
            - Time: {time}
            - Participants: {participants}
            
            Reply with "APPROVE" or "REJECT"
            """
        elif step == "email":
            email_draft = state.get("email_draft", {})
            subject = email_draft.get("subject", "")
            body = email_draft.get("body", "")[:200] + "..."
            return f"""
            Approve sending this email:
            Subject: {subject}
            To: {participants}
            Preview: {body}
            
            Reply with "APPROVE" or "REJECT"
            """
        return f"Approve {step} for meeting: {title}"

    def request_approval(self, state: MeetingState, step: str) -> MeetingState:
        prompt = self.create_approval_prompt(state, step)
        state["approval_step"] = step
        state["approval_prompt"] = prompt
        state = update_state_step(state, f"awaiting_approval_{step}")
        return state

    def process_approval(self, state: MeetingState, approved: bool) -> MeetingState:
        step = state.get("approval_step", "")
        if approved:
            state["approval_status"] = "approved"
            state = update_state_step(state, f"approved_{step}")
        else:
            state["approval_status"] = "rejected"
            state = update_state_step(state, f"rejected_{step}")
            state["error"] = f"User rejected {step} approval"
        
        state["approval_step"] = ""
        state["approval_prompt"] = ""
        return state

    def __call__(self, state: MeetingState) -> MeetingState:
        return state