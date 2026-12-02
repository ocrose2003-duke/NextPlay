"""Stage 5 presentation and session actions for the existing ranked results."""

import streamlit as st

from career_matching import CODE
from components.career_discovery import mount
from components.career_discovery.payload import career_payload

COMPONENT_KEY = "career_discovery"


def show_career_canvas():
    st.html("""
        <style>
            [data-testid="stAppViewContainer"]:has(.st-key-np_stage_five) { background: #f2f1e8; }
            [data-testid="stApp"]:has(.st-key-np_stage_five) :is(
                [data-testid="stHeader"], [data-testid="stDecoration"]
            ) { display: none; }
            [data-testid="stMainBlockContainer"]:has(.st-key-np_stage_five) {
                padding: 0;
                max-width: none;
            }
            [data-testid="stMainBlockContainer"]:has(.st-key-np_stage_five) [data-testid="stVerticalBlock"] {
                gap: 0;
            }
        </style>
    """)


def render_career_groups(matches, limit, careers, profile, feedback):
    visible = [(group, row) for group, rows in matches.items() for row in rows[:limit]]
    indices = {str(careers.at[row[0], CODE]): row[0] for _, row in visible}
    more_groups = [group for group, rows in matches.items() if len(rows) > limit]
    dismissed = [index for index, reaction in feedback.items() if reaction == "Not for me"]
    education = profile["education"]

    def receive_action():
        state = st.session_state
        action = state[COMPONENT_KEY].action
        if state.get("onboarding_stage") != "careers" or not isinstance(action, dict):
            return
        kind = action.get("kind")
        if kind == "review":
            state.onboarding_stage = "skills"
        elif kind == "choose-interests" and not visible:
            state.onboarding_stage = "drivers"
        elif kind == "more" and more_groups:
            state.readiness_display_limit = limit + 3
        elif kind == "restore":
            for index in dismissed:
                feedback.pop(index, None)
                state.pop(f"career_reaction_{index}", None)
        elif kind in ("interested", "dismiss"):
            code = action.get("code")
            if not isinstance(code, str) or code not in indices:
                return
            index = indices[code]
            if kind == "dismiss":
                feedback[index] = "Not for me"
            else:
                feedback[index] = "Undecided" if feedback.get(index) == "Interested" else "Interested"

    mount({
        "groups": list(matches),
        "roles": [
            career_payload(group, row, careers.loc[row[0]], profile, feedback)
            for group, row in visible
        ],
        "moreGroups": more_groups,
        "dismissed": len(dismissed),
        "reportedEducation": any(education.get(field) for field in (
            "field", "completed_training", "training_in_progress",
        )),
    }, key=COMPONENT_KEY, on_action=receive_action)
