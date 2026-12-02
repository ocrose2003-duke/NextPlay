import os
import unittest
from unittest.mock import patch

import streamlit as st
from openai import OpenAIError

from journey_helpers import career_action, career_data, component_action, journey_app

os.environ["PYTHON_DOTENV_DISABLED"] = "1"

from discovery import _matching_profile
from evaluate_career_repair import fixtures


class DemoProfileTests(unittest.TestCase):
    def test_demo_is_off_by_default_and_requires_loopback(self):
        get_option = st.get_option
        for flag, address in (("", "127.0.0.1"), ("1", "0.0.0.0")):
            with self.subTest(flag=flag, address=address), patch.dict(os.environ, {"NEXTPLAY_DEMO_MODE": flag}), patch(
                "demo_profile.st.get_option",
                side_effect=lambda key: address if key == "server.address" else get_option(key),
            ):
                app = journey_app(landing=True).run()
                self.assertFalse(app.exception)
                self.assertFalse(career_data(app)["demo"])
                component_action(app, "demo")
                self.assertFalse(career_data(app)["demo"])

    def test_one_click_runs_stage_five_with_exact_fixture(self):
        get_option = st.get_option
        with patch.dict(os.environ, {"NEXTPLAY_DEMO_MODE": "1"}), patch(
            "demo_profile.st.get_option",
            side_effect=lambda key: "127.0.0.1" if key == "server.address" else get_option(key),
        ), patch("career_reasoning.reason_about_careers", side_effect=OpenAIError) as api:
            app = journey_app(landing=True, default_timeout=30).run()
            self.assertTrue(career_data(app)["demo"])
            component_action(app, "demo")
            self.assertFalse(app.exception)
            state = app.session_state
            self.assertEqual(state.onboarding_stage, "careers")
            self.assertEqual(_matching_profile(state, state.active_skill_evidence, state.skill_decisions), fixtures()["A"])
            api.assert_called_once()
            self.assertTrue(state.career_hypotheses_retry_after)
            data = career_data(app)
            self.assertIn("Transferable Pathways", data["groups"])
            self.assertIn("Management Analysts", [role["title"] for role in data["roles"]])
            self.assertIn("Market Research Analysts and Marketing Specialists", [role["title"] for role in data["roles"]])
            career_action(app, "more")
            self.assertEqual(state.readiness_display_limit, 6)
            self.assertGreater(len(career_data(app)["roles"]), len(data["roles"]))
            with patch("discovery.extract_skill_evidence") as extract:
                career_action(app, "review")
                extract.assert_not_called()
            self.assertEqual(state.onboarding_stage, "skills")
            self.assertIn("Critical Thinking", [heading.value for heading in app.subheader])
            api.assert_called_once()
