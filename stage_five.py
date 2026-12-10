"""Stage 5 presentation, career exploration and session actions."""

import logging
from pickle import UnpicklingError

import streamlit as st

from career_exploration import CareerExploration
from career_matching import CODE
from components.career_discovery import mount
from components.career_discovery.payload import career_payload, occupation_payload
from workspace_state import add_action_task, navigate_home, open_workspace, set_career_interest, start_skill_review

COMPONENT_KEY = "career_discovery"
logger = logging.getLogger("nextplay")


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


@st.cache_resource(max_entries=1)
def _exploration_model(careers):
    return CareerExploration.load(careers)


def exploration_payload(careers, indices, feedback):
    saved = [code for code, index in indices.items() if feedback.get(index) == "Interested"]
    if not saved:
        return {}
    try:
        explorer = _exploration_model(careers)
    except (OSError, ValueError, KeyError, TypeError, ImportError, EOFError, UnpicklingError) as error:
        logger.warning("NextPlay occupational exploration unavailable (%s)", type(error).__name__)
        return {}
    hidden = {careers.at[index, CODE] for index, reaction in feedback.items()
              if reaction == "Not for me" and index in careers.index}
    catalog = careers.set_index(CODE, drop=False)
    return {
        code: [
            {**occupation_payload(catalog.loc[neighbor.code]),
             "sharedAttributes": [attribute.name for attribute in neighbor.attributes]}
            for neighbor in explorer.neighbors(code, excluded=hidden, representation="pca")
        ]
        for code in saved
    }


def render_career_groups(matches, limit, careers, profile, feedback):
    visible = [(group, row) for group, rows in matches.items() for row in rows[:limit]]
    indices = {str(careers.at[row[0], CODE]): row[0] for _, row in visible}
    more_groups = [group for group, rows in matches.items() if len(rows) > limit]
    dismissed = [index for index, reaction in feedback.items() if reaction == "Not for me"]
    education = profile["education"]
    groups = st.session_state.setdefault("saved_career_assessments", {})
    for group, rows in matches.items():
        for index, _, _ in rows:
            if feedback.get(index) == "Interested":
                groups.setdefault(index, group)
    related = exploration_payload(careers, indices, feedback)
    recommendation_rows = {str(careers.at[row[0], CODE]): (group, row[1]) for group, row in visible}
    existing_tasks = st.session_state.get("career_action_plan", {})
    saved_suggestions = {(task.get("code"), task["text"]) for task in existing_tasks.values()}
    saved_codes = {str(careers.at[index, CODE]) for index, reaction in feedback.items()
                   if reaction == "Interested" and index in careers.index}
    for rows in related.values():
        for item in rows:
            item["saved"] = item["code"] in saved_codes

    def receive_action():
        state = st.session_state
        action = state[COMPONENT_KEY].action
        if state.get("onboarding_stage") != "careers" or not isinstance(action, dict):
            return
        kind = action.get("kind")
        if kind == "home":
            code, related_code = action.get("code"), action.get("relatedCode")
            if isinstance(code, str) and code in indices and action.get("view") in ("details", "related"):
                state.workspace_focus_career = code
                if action.get("view") == "related" and any(item["code"] == related_code for item in related.get(code, [])):
                    state.home_focus_related = related_code
            navigate_home(state)
        elif kind == "workspace":
            open_workspace(state)
        elif kind == "refresh" or kind == "review" and state.get("workspace_pending_refresh"):
            start_skill_review(state)
        elif kind == "review":
            state.onboarding_stage = "skills"
        elif kind == "choose-interests" and not visible:
            state.onboarding_stage = "drivers"
        elif kind == "more" and more_groups:
            state.readiness_display_limit = limit + 3
        elif kind == "restore":
            for index in dismissed:
                feedback.pop(index, None)
                state.pop(f"career_reaction_{index}", None)
        elif kind == "save-related":
            anchor, code = action.get("anchor"), action.get("code")
            if not isinstance(anchor, str) or not isinstance(code, str):
                return
            if any(item["code"] == code for item in related.get(anchor, [])):
                index = careers.index[careers[CODE] == code].item()
                set_career_interest(state, index)
        elif kind == "save-next-play":
            code = action.get("code")
            if isinstance(code, str) and code in recommendation_rows:
                _, decision = recommendation_rows[code]
                add_action_task(state, decision.next_step, code=code, career=str(careers.at[indices[code], "Title"]))
        elif kind in ("interested", "dismiss"):
            code = action.get("code")
            if not isinstance(code, str) or code not in indices:
                return
            index = indices[code]
            if kind == "dismiss":
                feedback[index] = "Not for me"
                state.get("saved_career_assessments", {}).pop(index, None)
            else:
                set_career_interest(state, index, group=recommendation_rows[code][0])

    mount({
        "groups": list(matches),
        "roles": [
            career_payload(group, row, careers.loc[row[0]], profile, feedback)
            for group, row in visible
        ],
        "relatedCareers": related,
        "workspaceEnabled": True,
        "workspacePending": bool(st.session_state.get("workspace_pending_refresh")),
        "focusCareer": st.session_state.pop("workspace_focus_career", None),
        "focusRelatedCareer": st.session_state.pop("home_focus_related", None),
        "savedNextPlays": [code for code, (_, decision) in recommendation_rows.items()
                           if (code, decision.next_step) in saved_suggestions],
        "moreGroups": more_groups,
        "dismissed": len(dismissed),
        "reportedEducation": any(education.get(field) for field in (
            "field", "completed_training", "training_in_progress",
        )),
    }, key=COMPONENT_KEY, on_action=receive_action)
