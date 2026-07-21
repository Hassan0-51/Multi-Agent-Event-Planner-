from graph.state import MeetingState, update_state_step, update_state_error
from utils.gemini import get_gemini_client, MeetingPlan, EmailDraft


class EmailAgent:
    def __init__(self):
        self.gemini = get_gemini_client()

    def generate_email(self, state: MeetingState) -> MeetingState:
        state = update_state_step(state, "generating_email")
        
        meeting_plan = state.get("meeting_plan")
        if not meeting_plan:
            return update_state_error(state, "No meeting plan for email generation")

        try:
            plan = MeetingPlan(**meeting_plan)
            email_draft = self.gemini.generate_email_draft(plan)
            state["email_draft"] = email_draft.model_dump()
            state = update_state_step(state, "email_generated")
        except Exception as e:
            state = update_state_error(state, f"Failed to generate email: {str(e)}")

        return state

    def __call__(self, state: MeetingState) -> MeetingState:
        return self.generate_email(state)