"""Streamlit Components v2 mount for the workspace overview."""

from pathlib import Path

import streamlit as st

_HERE = Path(__file__).parent
def _register():
    return st.components.v2.component(
        "workspace_overview",
        html='<div class="workspace-overview"></div>',
        css=(_HERE / "overview.css").read_text(encoding="utf-8"),
        js=(_HERE / "overview.js").read_text(encoding="utf-8"),
    )

_overview = _register()


def mount(data, *, on_action=None, key="workspace_overview"):
    callbacks = {"on_action_change": on_action} if on_action else {}
    _overview(data=data, key=key, width="stretch", **callbacks)
