"""Shared helpers for the Streamlit journey and Stage 5 component events."""

import json
from unittest.mock import patch

from streamlit.components.v2.bidi_component.main import _make_trigger_id
from streamlit.components.v2.component_manager import BidiComponentManager
from streamlit.testing.v1 import AppTest

from athletic_library import CATEGORIES, LIBRARY


def journey_app(*, landing=False, **kwargs):
    # AppTest gives each app a registry, while the production server shares one.
    app = AppTest.from_file("../app.py", **kwargs)
    registry = BidiComponentManager()
    with patch("streamlit.components.v2.get_bidi_component_manager", return_value=registry):
        from components.career_discovery import _register as register_careers
        from components.landing import _register as register_landing
        from components.workspace_overview import _register as register_workspace
        from journey_ui import _register_wordmark

        register_careers()
        register_landing()
        register_workspace()
        _register_wordmark()
    app._bidi_component_manager = registry
    if not landing:
        app.session_state.onboarding_stage = "starting_point"
    return app


def career_data(app):
    return json.loads(app.get("bidi_component")[0].proto.json)


def career_action(app, kind, code=None):
    component_action(app, {"kind": kind, "code": code})


def component_action(app, value, *, event="action"):
    # AppTest has no CCv2 event setter. Send the same trigger as the browser.
    component = app.get("bidi_component")[0].proto
    widgets = app._tree.get_widget_states()
    widgets.widgets.add(id=component.id, json_value="{}")
    widgets.widgets.add(
        id=_make_trigger_id(component.id, "events"),
        json_trigger_value=json.dumps([{"event": event, "value": value}]),
    )
    app._run(widgets)
    assert not app.exception


def tiles(app, key):
    return next(widget for widget in app.get("pills") if widget.key == key)


def click(app, label):
    next(button for button in app.button if button.label == label).click().run()
    assert not app.exception


def go_to_category(app, index):
    for _ in range(2 * len(CATEGORIES)):
        journey = app.session_state.athletic_evidence
        if journey.get("show_enjoyment"):
            click(app, "Back")
            continue
        if journey["step"] == index:
            return
        click(app, "Continue" if index > journey["step"] else "Back")
    raise AssertionError("Could not reach athletic category")


def choose_behavior(app, label, answers=()):
    index = CATEGORIES.index(LIBRARY[label].category)
    go_to_category(app, index)
    tiles(app, f"athletic_group_{index}").set_value([label]).run()
    if answers:
        tiles(app, f"athletic_branch_{list(LIBRARY).index(label)}").set_value(list(answers)).run()
    assert not app.exception


def go_to_enjoyment(app):
    if not app.session_state.athletic_evidence.get("show_enjoyment"):
        go_to_category(app, len(CATEGORIES) - 1)
        click(app, "Continue")
    assert app.session_state.athletic_evidence["show_enjoyment"]


def finish_athletics(app):
    go_to_enjoyment(app)
    click(app, "Continue")
