"""Stage 1 and onboarding navigation."""

import streamlit as st

from athlete_profile import show_athlete_background
from demo_profile import show_demo_loader
from discovery import show_careers, show_drivers, show_skills
from experiences import begin_experiences, show_experiences
from journey_ui import show_discovery_masthead, show_discovery_progress, show_discovery_styles
from learning_profile import show_learning_background
from resume import MAX_RESUME_MB, ResumeReadError, extract_resume_text
from workspace_state import navigate_home

EXPERIENCE_CATEGORIES = {
    "Work & internships": "Jobs, projects, internships",
    "Academics & projects": "Courses, research, group projects",
    "Leadership & service": "Clubs, volunteering, organizations",
    "Other experiences": "Creative work, hobbies, personal projects",
}


def update_resume(key="resume_upload"):
    state = st.session_state
    state.resume_text = ""
    state.resume_error = ""
    upload = state.get(key)
    if upload is not None:
        try:
            state.resume_text = extract_resume_text(upload.name, upload.getvalue())
        except ResumeReadError as error:
            state.resume_error = str(error)


def show_onboarding():
    state = st.session_state
    state.setdefault("onboarding_stage", "starting_point")
    state.setdefault("experience_categories", [])
    state.setdefault("resume_text", "")
    state.setdefault("resume_error", "")

    # Sessions from the previous onboarding could still point at the old chat.
    if state.onboarding_stage in {"summary", "interview"} and (
        state.experience_categories or state.resume_text
    ):
        begin_experiences(state)

    render_stage = {
        "experiences": show_experiences,
        "drivers": show_drivers,
        "skills": show_skills,
        "careers": show_careers,
    }.get(state.onboarding_stage)
    if render_stage:
        render_stage()
        return

    state.onboarding_stage = "starting_point"
    show_profile(state)


def show_profile(state):
    show_discovery_styles()
    with st.container(key="np_profile_page"):
        exit_requested = show_discovery_masthead()
        with st.container(key="np_profile_frame"):
            show_discovery_progress("starting_point")
            with st.container(key="np_profile_editorial"):
                intro, fields = st.columns([.875, 1], gap="large")
                with intro:
                    st.html("""
                        <section class="profile-intro" aria-labelledby="profile-title">
                            <p class="profile-kicker">First, the person behind the player.</p>
                            <h1 id="profile-title">
                                <span>Every story</span>
                                <span>has a</span>
                                <em>starting line.</em>
                            </h1>
                            <p class="profile-lead">Your sport is part of your story. Let’s get to know
                                the rest. No job experience? You’re in the right place.</p>
                        </section>
                    """)
                    show_demo_loader()
                with fields, st.container(key="np_profile_fields"):
                    show_athlete_background(state)
                    show_learning_background(state)
                    show_additional_experience(state)

            with st.container(key="np_profile_actions"):
                back, forward = st.columns(2, vertical_alignment="center")
                go_home = back.button("Back to home", key="profile_home", type="tertiary")
                go_forward = forward.button("Continue", key="profile_continue", type="primary")
            if exit_requested or go_home:
                navigate_home(state)
                st.rerun()
            if go_forward:
                state.resume_error = ""
                begin_experiences(state)
                st.rerun()

        st.html("""
            <footer class="profile-footer">
                <span>NextPlay / Built from your experience</span>
                <span>Your potential doesn’t stop at the final whistle.</span>
            </footer>
        """)


def show_additional_experience(state):
    with st.expander("Experience beyond athletics (optional)"):
        st.caption("Choose any areas you’d like to draw from, such as work, projects, or volunteering.")
        state.experience_categories = st.multiselect(
            "Other experience areas", options=EXPERIENCE_CATEGORIES,
            default=[category for category in state.experience_categories if category in EXPERIENCE_CATEGORIES],
            key="athlete_extra_categories", placeholder="Select any that apply",
        )
    with st.expander("Résumé (optional)", expanded=bool(state.resume_error)):
        show_resume_upload(state)


def show_resume_upload(state, *, key="resume_upload"):
    upload = st.file_uploader(
        "Upload a résumé", type=["pdf", "docx"], key=key,
        max_upload_size=MAX_RESUME_MB, on_change=update_resume, args=(key,),
    )
    st.caption("Upload a PDF or DOCX to help NextPlay suggest experiences.")
    if state.resume_error:
        st.error(state.resume_error)
    if state.resume_text:
        st.success("Résumé text added for this session.")
        if upload is None and st.button("Remove saved résumé"):
            state.resume_text = ""
            st.rerun()
