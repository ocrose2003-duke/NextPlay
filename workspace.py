"""Session-based NextPlay workspace mounted by the main application."""

import base64
from io import BytesIO
from pathlib import Path

import streamlit as st
from PIL import Image, ImageOps

from athlete_profile import show_athlete_background
from career_matching import CODE
from components.career_discovery.payload import occupation_payload
from components.workspace_overview import mount
from discovery import _career_matcher, _matching_profile
from experiences import _review_resume, begin_experiences
from learning_profile import show_learning_background
from onboarding import show_resume_upload
from profile_skills import decision_key
from workspace_state import (
    CATEGORIES, VIEWS, add_action_task, continue_discovery, experience_category, navigate_home,
    set_career_interest, start_skill_review, update_experience,
)

MAX_PHOTO_MB = 4
GRADUATE_LEVELS = {"Master’s degree", "Professional degree", "Doctoral degree"}


def photo_data(content):
    """Decode and resize the portrait in memory, omitting original metadata."""
    if len(content) > MAX_PHOTO_MB * 1024 * 1024:
        raise ValueError("Choose a photo that is 4 MB or smaller.")
    try:
        with Image.open(BytesIO(content)) as photo:
            if photo.format not in {"JPEG", "PNG", "WEBP"} or photo.width * photo.height > 20_000_000:
                raise ValueError("Choose a JPG, PNG, or WebP photo smaller than 20 megapixels.")
            portrait = ImageOps.exif_transpose(photo)
            portrait.thumbnail((640, 640))
            output = BytesIO()
            portrait.convert("RGB").save(output, "JPEG", quality=86)
    except (OSError, Image.DecompressionBombError) as error:
        raise ValueError("We couldn’t read this photo. Try a different image.") from error
    return "data:image/jpeg;base64," + base64.b64encode(output.getvalue()).decode("ascii")


def show_identity(state):
    profile = state.setdefault("experience_profile", {})
    state.setdefault("athlete_background", dict(profile.get("athlete_background", {})))
    state.setdefault("education_profile", dict(profile.get("education", {})))
    photo_key = f"profile_photo_upload_{state.get('photo_input_version', 0)}"

    def update_photo():
        upload = state.get(photo_key)
        if upload is not None:
            try:
                state.profile_photo = photo_data(upload.getvalue())
                state.pop("profile_photo_error", None)
            except ValueError as error:
                state.profile_photo_error = str(error)

    def remove_photo():
        state.pop("profile_photo", None)
        state.pop("profile_photo_error", None)
        state.photo_input_version = state.get("photo_input_version", 0) + 1

    st.html('<header class="np-identity-title"><p>Athlete profile</p><h1>Edit my identity.</h1></header>')
    st.caption("Your photo and profile details are saved only for this session.")
    state.profile_name = st.text_input("Display name", value=state.get("profile_name", ""),
                                       max_chars=70, key="workspace_identity_name").strip()
    st.file_uploader("Profile photo (optional)", type=["jpg", "jpeg", "png", "webp"],
                     max_upload_size=MAX_PHOTO_MB, key=photo_key, on_change=update_photo)
    if state.get("profile_photo_error"):
        st.error(state.profile_photo_error)
    if state.get("profile_photo"):
        st.button("Remove profile photo", on_click=remove_photo, type="tertiary")

    old_background = dict(state.get("athlete_background", {}))
    old_education = dict(state.get("education_profile", {}))
    st.subheader("Athletic background", anchor=False)
    show_athlete_background(state)
    show_learning_background(state)
    background, education = dict(state.athlete_background), dict(state.education_profile)
    def provided(values):
        return {key: value for key, value in values.items() if value not in (None, "", [])}

    if provided(background) != provided(old_background) or provided(education) != provided(old_education):
        profile.update(athlete_background=background, education=education)
        old_project, new_project = old_education.get("project", "").strip(), education.get("project", "").strip()
        if old_project != new_project:
            turns = profile.get("conversation", [])
            index = next((i for i, turn in enumerate(turns) if turn.get("source") == "reported_education"
                          and turn["content"] == old_project), None)
            if new_project or index is not None:
                update_experience(state, "Academic", new_project, index=index, remove=not new_project)
        if state.get("career_applied_profile") is not None:
            state.workspace_pending_refresh = True
    st.button("Done editing", on_click=lambda: state.update(workspace_view="overview"), type="primary")


def close_resume_import():
    st.session_state.pop("workspace_open_resume", None)


@st.dialog("Add experiences from a résumé", on_dismiss=close_resume_import)
def show_resume_import():
    state = st.session_state
    state.setdefault("resume_text", "")
    state.setdefault("resume_error", "")
    state.setdefault("experience_categories", [])
    show_resume_upload(state, key="workspace_resume_upload")
    selected = _review_resume(state)
    if st.button("Add selected experiences", type="primary", disabled=not selected):
        for quote in selected:
            update_experience(state, "Professional", quote, resume=True)
        close_resume_import()
        st.rerun()


def experience_data(state):
    turns = state.get("experience_profile", {}).get("conversation", [])
    covered = {turn["behavior"] for turn in turns if experience_category(turn)
               and turn.get("source") != "athletic_behavior_label" and turn.get("behavior")}
    return [{"id": index, "category": category, "text": turn["content"],
             "context": turn.get("behavior") or ("Résumé excerpt" if turn.get("source") == "confirmed_resume" else "")}
            for index, turn in enumerate(turns) if (category := experience_category(turn))
            and not (turn.get("source") == "athletic_behavior_label" and turn["content"] in covered)]


def saved_career_data(state):
    saved_indices = [index for index, reaction in state.get("career_feedback", {}).items() if reaction == "Interested"]
    if not saved_indices:
        return []
    careers = _career_matcher().careers
    groups = state.get("saved_career_assessments", {})
    cached = state.get("career_matches_cache")
    visible = {row[0] for rows in cached[1].values() for row in rows[:state.get("readiness_display_limit", 3)]} if cached else set()
    return [{**occupation_payload(careers.loc[index]), "status": groups.get(index, ""),
             "id": int(index), "group": groups.get(index), "canRevisit": index in visible and index in groups}
            for index in saved_indices if index in careers.index]


def skill_data(state, experiences):
    review = state.get("skill_review", {})
    entries = state.get("active_skill_evidence", review.get("evidence", []))
    profile = _matching_profile(state, entries, state.get("skill_decisions", {}))
    skills = []
    for name, quote in profile["confirmed"].items():
        supporting = [item for item in experiences if quote in item["text"]]
        skills.append({"name": name, "quote": quote, "experiences": supporting})
    return skills


def next_move(state, *, experiences, skills, saved, tasks):
    if state.get("workspace_pending_refresh") or state.get("workspace_pending_review"):
        return ("Bring your latest experience into play.", "Review your evidence before refreshing career recommendations.",
                "Review and refresh", "review")
    if experiences and state.get("skill_review", {}).get("status") != "done":
        return ("See what your experience shows.", "Review the transferable skills supported by what you’ve done.",
                "Review skills", "review")
    if any(not task["done"] for task in tasks):
        return ("Put your next play into motion.", "Pick an open action and take the next step on your plan.",
                "Open action plan", "actions")
    if not saved and (skills or state.get("career_applied_profile") is not None):
        return ("Find a direction worth exploring.", "See which careers connect to your experience and interests.",
                "Explore careers", "careers")
    return ("Build on what you’ve started.", "Add an experience to uncover more skills you can take into your next career.",
            "Add experience", "experiences")


def workspace_data(state, view):
    experiences = experience_data(state)
    saved = saved_career_data(state)
    skills = skill_data(state, experiences)
    tasks = [{"id": key, **task} for key, task in state.get("career_action_plan", {}).items()]
    profile = state.get("experience_profile", {})
    athlete = state.get("athlete_background", profile.get("athlete_background", {}))
    learning = state.get("education_profile", profile.get("education", {}))
    name = state.get("profile_name", "")
    education = learning.get("in_progress")
    if education in GRADUATE_LEVELS:
        education = "Graduate student"
    elif not education or education == "Not currently enrolled":
        education = learning.get("completed")
    heading, detail, label, destination = next_move(state, experiences=experiences, skills=skills, saved=saved, tasks=tasks)
    confirmed_names = {item["name"] for item in skills}
    decisions = state.get("skill_decisions", {})
    return {
        "interactive": True, "view": view, "image": state.get("profile_photo"),
        "athlete": {"name": name or "Your athlete profile",
                    "initials": "".join(part[0] for part in name.split()[:2]).upper() or "NP",
                    "status": athlete.get("status") or athlete.get("level"),
                    "sport": ", ".join(athlete.get("sports", [])), "education": education},
        "metrics": [{"label": "Skills confirmed", "count": len(skills), "view": "skills"},
                    {"label": "Careers saved", "count": len(saved), "view": "saved"},
                    {"label": "Actions completed", "count": sum(task["done"] for task in tasks), "view": "actions"}],
        "next": {"heading": heading, "detail": detail, "label": label, "destination": destination},
        "radar": saved[:3], "saved": saved, "skills": skills, "tasks": tasks, "experiences": experiences,
        "suggestedCount": len({entry["skill"] for entry in state.get("skill_review", {}).get("evidence", [])
                               if entry["skill"] not in confirmed_names
                               and decisions.get(decision_key(entry["skill"], entry["evidence"]), {}).get("decision")
                               not in {"Reject", "Confirm"}}),
        "categories": list(CATEGORIES), "pending": bool(state.get("workspace_pending_refresh")),
    }


def receive_workspace_action(key):
    state = st.session_state
    action = state[key].action
    if state.get("onboarding_stage") != "workspace" or not isinstance(action, dict):
        return
    kind = action.get("kind")
    if not isinstance(kind, str):
        return
    if kind in VIEWS:
        state.workspace_view = kind
    elif kind == "home":
        navigate_home(state)
    elif kind == "careers":
        continue_discovery(state)
    elif kind == "review":
        start_skill_review(state)
    elif kind == "resume":
        state.workspace_open_resume = True
    elif kind == "guided-experience":
        draft = state.setdefault("athletic_evidence", {"behaviors": [], "extra": "", "detail": ""})
        draft["step"] = 0
        draft.pop("show_enjoyment", None)
        draft.pop("followup", None)
        state.workspace_guided_experience = True
        begin_experiences(state)
    elif kind in {"add-experience", "edit-experience", "remove-experience"}:
        index = action.get("id")
        if kind != "add-experience" and type(index) is not int:
            return
        update_experience(state, action.get("category"), action.get("text"),
                          index=index if kind != "add-experience" else None, remove=kind == "remove-experience")
    elif kind == "remove-career":
        index = action.get("id")
        if type(index) is int and state.get("career_feedback", {}).get(index) == "Interested":
            set_career_interest(state, index)
    elif kind == "revisit-career":
        index = action.get("id")
        role = next((role for role in saved_career_data(state) if role["id"] == index and role["canRevisit"]), None)
        if role is not None:
            state.workspace_focus_career = role["code"]
            continue_discovery(state)
    elif kind == "add-task":
        add_action_task(state, action.get("text"))
    elif kind in {"toggle-task", "remove-task"}:
        tasks = state.get("career_action_plan", {})
        task_id = action.get("id")
        if isinstance(task_id, str) and task_id in tasks:
            if kind == "toggle-task":
                tasks[task_id]["done"] = not tasks[task_id]["done"]
            else:
                tasks.pop(task_id)


def show_workspace():
    state = st.session_state
    view = state.get("workspace_view", "overview")
    data = workspace_data(state, view)
    st.html(Path(__file__).with_name("workspace_shell.css"))
    with st.container(key="np_workspace"):
        if view == "identity":
            mount({**data, "mode": "header"}, key="workspace_header",
                  on_action=lambda: receive_workspace_action("workspace_header"))
            with st.container(key="np_identity_layout"):
                left, right = st.columns([.325, 1], gap="medium")
                with right, st.container(key="np_identity_fields"):
                    show_identity(state)
                with left:
                    mount({**workspace_data(state, view), "mode": "rail"}, key="workspace_rail",
                          on_action=lambda: receive_workspace_action("workspace_rail"))
            mount({**data, "mode": "footer"}, key="workspace_footer")
        else:
            mount(data, on_action=lambda: receive_workspace_action("workspace_overview"))
            if state.get("workspace_open_resume"):
                show_resume_import()
