from graph.state import MeetingState, update_state_step, update_state_error
from database.database import DatabaseAgent


class DBAgent:
    def __init__(self):
        self.db_agent = DatabaseAgent()

    def save_meeting(self, state: MeetingState) -> MeetingState:
        state = update_state_step(state, "saving_to_db")
        
        meeting_plan = state.get("meeting_plan")
        if not meeting_plan:
            return update_state_error(state, "No meeting plan to save")

        try:
            meeting = self.db_agent.save_meeting(
                title=meeting_plan["title"],
                participants=meeting_plan["participants"],
                date=meeting_plan["date"],
                time=meeting_plan["time"],
                duration=meeting_plan.get("duration", "1 hour"),
                status="scheduled",
                email_text=state.get("email_draft", {}).get("body") if state.get("email_draft") else None,
                calendar_event_id=state.get("calendar_event_id"),
            )
            state["meeting_id"] = meeting.id
            state = update_state_step(state, "db_saved")
        except Exception as e:
            state = update_state_error(state, f"Failed to save meeting: {str(e)}")

        return state

    def __call__(self, state: MeetingState) -> MeetingState:
        return self.save_meeting(state)