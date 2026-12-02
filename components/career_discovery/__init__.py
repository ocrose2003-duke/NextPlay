"""Inline Streamlit Components v2 adapter for career discovery."""

from pathlib import Path

import streamlit as st

_HERE = Path(__file__).parent


def _register():
    return st.components.v2.component(
        "career_discovery",
        html='<div class="career-discovery"></div>',
        css=(_HERE / "discovery.css").read_text(encoding="utf-8"),
        js=(_HERE / "discovery.js").read_text(encoding="utf-8"),
    )


_component = _register()


def mount(data, *, key, on_action):
    return _component(data=data, key=key, width="stretch", on_action_change=on_action)
