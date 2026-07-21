from graph.state import MeetingState, update_state_step
from utils.gemini import get_gemini_client, MeetingPlan


class SupervisorAgent:
    def __init__(self):
        self.gemini = get_gemini_client()

    def analyze_request(self, state: MeetingState) -> MeetingState:
        state = update_state_step(state, "analyzing")
        user_message = state["user_message"]

        try:
            meeting_plan = self.gemini.parse_meeting_request(user_message)
            state["meeting_plan"] = meeting_plan.model_dump()
            state = update_state_step(state, "plan_created")
        except Exception as e:
            state = update_state_step(state, "error")
            state["error"] = f"Failed to parse meeting request: {str(e)}"

        return state

    def route_to_next_step(self, state: MeetingState) -> str:
        if state.get("error"):
            return "error"
        if state.get("meeting_plan"):
            return "plan_meeting"
        return "error"

    def __call__(self, state: MeetingState) -> MeetingState:
        state = self.analyze_request(state)
        return state