"""Run with streamlit run stage_five_preview.py --server.address 127.0.0.1 --server.port 8506."""

import os

import streamlit as st

# This entry point uses only local recommendations and fixtures.
os.environ["PYTHON_DOTENV_DISABLED"] = "1"

from career_matching import CODE
from career_reasoning import merge_recommendations
from components.career_discovery import mount
from components.career_discovery.payload import career_payload
from discovery import _decision_engine
from evaluate_career_repair import fixtures
from stage_five import exploration_payload

PROFILES = {"A": "Athlete A", "D": "Sparse profile"}
INITIAL_LIMIT = 3
COMPONENT_KEY = "career_discovery_preview"


def recommendations(engine, profile, feedback, limit):
    hidden = {index for index, reaction in feedback.items() if reaction == "Not for me"}
    baseline = engine.recommend(
        profile["confirmed"], profile["work_interests"], profile["outside_interests"],
        profile["education"], limit=limit + 1, excluded=hidden, profile=profile,
    )
    return merge_recommendations(baseline, {}, hidden, engine.matcher.careers[CODE])


def apply_action(state, action):
    """Apply a component event to the same feedback values used by Stage 5."""
    if not isinstance(action, dict):
        return
    kind = action.get("kind")
    if kind == "profile":
        profile = action.get("profile")
        if isinstance(profile, str) and profile in PROFILES:
            state["profile"] = profile
        return

    current = state["profiles"][state["profile"]]
    feedback = current["feedback"]
    if kind == "restore":
        for index in [index for index, reaction in feedback.items() if reaction == "Not for me"]:
            feedback.pop(index)
    elif kind == "more" and current["more"]:
        current["limit"] += INITIAL_LIMIT
        current["more"] = False
    elif kind in ("interested", "dismiss"):
        code = action.get("code")
        if not isinstance(code, str) or code not in current["visible"]:
            return
        index = current["visible"][code]
        feedback[index] = (
            "Not for me" if kind == "dismiss" else
            "Undecided" if feedback.get(index) == "Interested" else "Interested"
        )


def receive_action():
    apply_action(st.session_state.preview, st.session_state[COMPONENT_KEY].action)


def main():
    st.set_page_config(page_title="NextPlay / Career Discovery", layout="wide")
    st.html("""
        <style>
            [data-testid="stAppViewContainer"] { background: #f2f1e8; }
            [data-testid="stHeader"], [data-testid="stDecoration"] { display: none; }
            [data-testid="stMainBlockContainer"] { padding: 0; max-width: none; }
            [data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] { gap: 0; }
        </style>
    """)
    if "preview" not in st.session_state:
        st.session_state.preview = {
            "profile": "A",
            "fixtures": fixtures(),
            "profiles": {
                key: {"feedback": {}, "limit": INITIAL_LIMIT, "visible": {}, "more": False}
                for key in PROFILES
            },
        }
    state = st.session_state.preview
    profile_key = state["profile"]
    profile = state["fixtures"][profile_key]
    current = state["profiles"][profile_key]
    engine = _decision_engine()
    feedback = current["feedback"]
    limit = current["limit"]
    hidden = tuple(sorted(index for index, reaction in feedback.items() if reaction == "Not for me"))
    request = (hidden, limit)
    if current.get("request") != request:
        current["matches"] = recommendations(engine, profile, feedback, limit)
        current["request"] = request
    matches = current["matches"]
    careers = engine.matcher.careers

    visible = [(group, row) for group, rows in matches.items() for row in rows[:limit]]
    current["visible"] = {str(careers.at[row[0], CODE]): row[0] for _, row in visible}
    current["more"] = any(len(rows) > limit for rows in matches.values())
    mount({
        "profile": profile_key,
        "profiles": PROFILES,
        "groups": list(matches),
        "moreGroups": [group for group, rows in matches.items() if len(rows) > limit],
        "dismissed": len(hidden),
        "confirmed": profile["confirmed"],
        "interests": [*profile["work_interests"], *profile["outside_interests"]],
        "roles": [
            career_payload(group, row, careers.loc[row[0]], profile, feedback)
            for group, row in visible
        ],
        "relatedCareers": exploration_payload(careers, current["visible"], feedback),
    }, key=COMPONENT_KEY, on_action=receive_action)


if __name__ == "__main__":
    main()
