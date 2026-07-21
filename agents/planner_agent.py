from graph.state import MeetingState, update_state_step, update_state_error
from utils.gemini import MeetingPlan


class PlannerAgent:
    def __init__(self):
        pass

    def validate_and_enhance_plan(self, state: MeetingState) -> MeetingState:
        state = update_state_step(state, "planning")
        
        meeting_plan = state.get("meeting_plan")
        if not meeting_plan:
            return update_state_error(state, "No meeting plan found")

        # Validate required fields
        required_fields = ["title", "participants", "date", "time"]
        for field in required_fields:
            if not meeting_plan.get(field):
                return update_state_error(state, f"Missing required field: {field}")

        # Set defaults if missing
        if not meeting_plan.get("duration"):
            meeting_plan["duration"] = "1 hour"
        if not meeting_plan.get("location"):
            meeting_plan["location"] = "Online"
        if not meeting_plan.get("agenda"):
            meeting_plan["agenda"] = ["General discussion"]

        state["meeting_plan"] = meeting_plan
        state = update_state_step(state, "plan_validated")
        return state

    def __call__(self, state: MeetingState) -> MeetingState:
        return self.validate_and_enhance_plan(state)