from graph.state import MeetingState, update_state_step, update_state_error
from utils.gemini import get_gemini_client, MeetingPlan, CalendarEvent
import uuid


class CalendarAgent:
    def __init__(self):
        self.gemini = get_gemini_client()

    def create_calendar_event(self, state: MeetingState) -> MeetingState:
        state = update_state_step(state, "creating_calendar")
        
        meeting_plan = state.get("meeting_plan")
        if not meeting_plan:
            return update_state_error(state, "No meeting plan for calendar event")

        try:
            plan = MeetingPlan(**meeting_plan)
            calendar_event = self.gemini.generate_calendar_event(plan)
            
            # Simulate calendar event creation (would integrate with Google Calendar API in production)
            event_id = f"cal_{uuid.uuid4().hex[:8]}"
            
            state["calendar_event"] = calendar_event.model_dump()
            state["calendar_event_id"] = event_id
            state["calendar_created"] = True
            state = update_state_step(state, "calendar_created")
        except Exception as e:
            state = update_state_error(state, f"Failed to create calendar event: {str(e)}")

        return state

    def __call__(self, state: MeetingState) -> MeetingState:
        return self.create_calendar_event(state)