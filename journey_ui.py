"""Shared presentation for the five-stage NextPlay journey."""

from pathlib import Path

import streamlit as st
from workspace_state import navigate_home, open_workspace


def _register_wordmark():
    return st.components.v2.component(
        "nextplay_journey_wordmark",
        html='<button type="button" class="profile-wordmark" aria-label="NextPlay home">nextplay <span aria-hidden="true">↗</span></button>',
        css="""
            .profile-wordmark {
                display: inline-block; padding: 0; border: 0; background: transparent;
                cursor: pointer; color: var(--ink, #17201b); white-space: nowrap;
                font: 900 clamp(28px, 2.12vw, 60px)/1 "Inter", "Helvetica Neue", Arial, sans-serif;
                letter-spacing: -.081em;
            }
            .profile-wordmark span { color: var(--blue, #2645f4); margin-left: .18em; font-weight: 400; }
            .profile-wordmark:hover { opacity: .82; }
            .profile-wordmark:focus-visible { outline: 2px solid #2645f4; outline-offset: 4px; }
        """,
        js="""
            export default function ({parentElement, setTriggerValue}) {
                parentElement.querySelector(".profile-wordmark").onclick = () => setTriggerValue("home", true);
            }
        """,
    )


_journey_wordmark = _register_wordmark()


STAGES = (
    ("starting_point", "Profile"),
    ("experiences", "Experience"),
    ("drivers", "Interests"),
    ("skills", "Skills"),
    ("careers", "Careers"),
)


def show_journey_styles():
    st.html(Path(__file__).with_name("journey.css"))


def show_discovery_masthead(*, workspace=True):
    with st.container(key="np_profile_masthead"):
        brand, tagline, exit_column = st.columns([1, 2, 1], vertical_alignment="center")
        if workspace:
            with brand:
                _journey_wordmark(key="journey_wordmark", on_home_change=lambda: navigate_home(st.session_state))
        else:
            brand.html('<span class="profile-wordmark">nextplay <span aria-hidden="true">↗</span></span>')
        tagline.html('<p class="profile-tagline">Athlete experience. Real possibility.</p>')
        if workspace:
            with exit_column.container(horizontal=True, horizontal_alignment="right"):
                st.button("My Profile", key="profile_workspace", type="tertiary",
                          on_click=open_workspace, args=(st.session_state,))
                return st.button("Exit discovery", key="profile_exit", type="tertiary")
        return exit_column.button("Exit discovery", key="profile_exit", type="tertiary")


def show_discovery_progress(stage):
    total = len(STAGES)
    active, label = next(((index, label) for index, (name, label) in enumerate(STAGES, 1)
                          if name == stage), (1, "Profile"))
    segments = '<span class="reached"></span>' * active + "<span></span>" * (total - active)
    st.html(
        f'<div class="profile-progress" role="group" aria-label="Stage {active} of {total}, Your {label.lower()}">'
        f'<div class="profile-segments" aria-hidden="true">{segments}</div>'
        f'<span aria-hidden="true">{active:02} / {total:02} — Your {label.lower()}</span></div>'
    )


def show_discovery_styles():
    st.html(Path(__file__).with_name("profile_stage.css"))


def section_intro(title, description=None):
    with st.container(key="np_page_intro"):
        st.header(title, anchor=False)
        if description:
            st.write(description)


def footer_columns(*, skip=False):
    with st.container(key="np_footer"):
        return st.columns([1, 1.25, 1] if skip else [1, 1], vertical_alignment="center")


def select_tiles(label, options, *, default, key):
    return st.pills(label, options, selection_mode="multi", default=default, key=key, width="stretch")
