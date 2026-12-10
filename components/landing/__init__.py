"""Streamlit Components v2 mount for the NextPlay landing preview."""

from pathlib import Path

import streamlit as st

_HERE = Path(__file__).parent
def _register():
    return st.components.v2.component(
        "nextplay_landing",
        html=(_HERE / "landing.html").read_text(encoding="utf-8"),
        css=(_HERE / "landing.css").read_text(encoding="utf-8"),
        js=(_HERE / "landing.js").read_text(encoding="utf-8"),
    )


_landing = _register()
_KEY = "nextplay_landing"


def show_landing(*, on_start=None, on_demo=None, on_profile=None, returning=False):
    def receive_action():
        action = st.session_state[_KEY].action
        if action == "start" and on_start:
            on_start()
        elif action == "demo" and on_demo:
            on_demo()
        elif action == "profile" and on_profile:
            on_profile()

    st.html("""
        <style>
            [data-testid="stAppViewContainer"] { background: #f2f1e8; }
            [data-testid="stHeader"], [data-testid="stDecoration"] { display: none; }
            [data-testid="stMainBlockContainer"] { padding: 0; max-width: none; }
            [data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] { gap: 0; }
        </style>
    """)
    _landing(
        key=_KEY, width="stretch", data={"integrated": on_start is not None, "demo": on_demo is not None,
                                        "workspace": on_profile is not None, "returning": returning},
        on_action_change=receive_action,
    )
