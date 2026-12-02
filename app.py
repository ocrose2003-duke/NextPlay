import streamlit as st

from components.landing import show_landing
from demo_profile import demo_available, load_athlete_a
from experiences import prepare_athletic_enjoyment
from journey_ui import show_discovery_masthead, show_discovery_progress, show_discovery_styles, show_journey_styles
from onboarding import show_onboarding

st.set_page_config(page_title="NextPlay", page_icon="🏟️", layout="wide")
state = st.session_state
if state.get("onboarding_stage") == "drivers" and not state.get("athletic_enjoyment_completed"):
    prepare_athletic_enjoyment(state)
    state.onboarding_stage = "experiences"
stage = state.get("onboarding_stage", "home")
if stage == "home":
    state.pop("career_stage_active", None)

    def start_discovery():
        state.onboarding_stage = "starting_point"

    show_landing(on_start=start_discovery, on_demo=load_athlete_a if demo_available() else None)
elif stage in {"starting_point", "careers"}:
    show_onboarding()
else:
    state.pop("career_stage_active", None)
    show_journey_styles()
    show_discovery_styles()
    with st.container(key="np_profile_page"):
        exit_requested = show_discovery_masthead()
        with st.container(key="np_profile_frame"):
            show_discovery_progress(stage)
            with st.container(key="np_product"):
                show_onboarding()
        if exit_requested:
            state.onboarding_stage = "home"
            st.rerun()
