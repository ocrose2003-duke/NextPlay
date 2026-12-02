"""Local-only entry point for the analytical Athlete A fixture."""
import os

import streamlit as st


def load_athlete_a():
    if not demo_available():
        return
    from athletic_library import CATEGORIES
    from discovery import skill_review_signature
    from evaluate_career_repair import athlete_a_session

    demo = athlete_a_session()
    experience = demo["experience_profile"]
    records = experience["athletic_records"]
    selections, responses, plan = {}, {}, {}
    for record in records:
        category, behavior = record["category"], record["behavior"]
        selections.setdefault(category, []).append(behavior)
        if record["question"]:
            plan[category] = behavior
        responses[behavior] = {
            "asked": bool(record["question"]),
            "choices": record["selected_actions"],
            "answer_ids": [action["answer_id"] for action in record["structured_actions"]],
        }
    st.session_state.update(
        **demo,
        athlete_background=experience["athlete_background"],
        education_profile=experience["education"],
        confirmed_skills=[entry["skill"] for entry in demo["active_skill_evidence"]],
        skill_review={
            "signature": skill_review_signature(experience["conversation"]),
            "status": "done",
            "evidence": demo["active_skill_evidence"],
        },
        athletic_enjoyment_completed=True,
        athletic_evidence={
            "step": len(CATEGORIES) - 1, "show_enjoyment": True, "behaviors": [],
            "extra": "", "detail": "", "selections": selections, "responses": responses,
            "branch_plan": plan, "enjoyment": experience["athletic_enjoyment_preferences"],
        },
        onboarding_stage="careers",
    )


def demo_available():
    return (os.environ.get("NEXTPLAY_DEMO_MODE") == "1"
            and st.get_option("server.address") in {"127.0.0.1", "::1", "localhost"}
            and st.session_state.get("onboarding_stage", "home") in {"home", "starting_point"}
            and "experience_profile" not in st.session_state)


def show_demo_loader():
    if demo_available():
        st.button("Load Athlete A demo", on_click=load_athlete_a)
