import json
import os
import unittest
from unittest.mock import patch

import pandas as pd

from journey_helpers import career_data, finish_athletics, journey_app, tiles

os.environ["PYTHON_DOTENV_DISABLED"] = "1"

import agent
from career_matching import ASSET_DIR, skill_columns
from career_readiness import PATHWAY, STARTING, STRETCH, assess_readiness, load_training_context
from evaluate_career_readiness import comparison


class ReadinessTests(unittest.TestCase):
    def test_five_profiles_and_software_foundation(self):
        first, second, communications, high_school, experienced = comparison()
        self.assertEqual(first["software_developer_check"]["category"], STRETCH)
        self.assertIn("Programming", first["software_developer_check"]["foundational_gaps"])
        self.assertEqual(second["software_developer_check"]["category"], PATHWAY)
        self.assertNotIn("Programming", second["software_developer_check"]["foundational_gaps"])
        for persona in (first, second, communications, high_school, experienced):
            self.assertEqual(len(persona["previous_recommendations"]), 5)
            self.assertTrue(any(persona["updated_recommendations"].values()))
        self.assertTrue(any(item["job_zone"] == 2 for item in high_school["updated_recommendations"][STARTING]))

    def test_missing_education_and_management(self):
        careers = pd.read_csv(ASSET_DIR / "nextplay_careers_ml.csv")
        columns = skill_columns(careers)
        support = careers[careers["Title"] == "Customer Service Representatives"].iloc[0]
        result = assess_readiness(support, ["Coordination"], {}, columns)
        self.assertNotEqual(result.category, STARTING)
        self.assertTrue(any("uncertain" in item for item in result.uncertainty))
        manager = careers[careers["Title"] == "Medical and Health Services Managers"].iloc[0]
        result = assess_readiness(manager, ["Coordination"], {"completed": "Master’s degree"}, columns)
        self.assertEqual(result.category, STRETCH)

    def test_long_training_and_nontechnical_managers_are_not_starting_points(self):
        careers = pd.read_csv(ASSET_DIR / "nextplay_careers_ml.csv")
        columns = skill_columns(careers)
        training = load_training_context()
        for title in ("Air Traffic Controllers", "Solar Energy Installation Managers",
                      "First-Line Supervisors of Police and Detectives"):
            occupation = careers[careers["Title"] == title].iloc[0]
            result = assess_readiness(
                occupation, ["Coordination", "Judgment and Decision Making"],
                {"completed": "High school diploma"}, columns,
                training_category=training[occupation["O*NET-SOC Code"]],
            )
            self.assertNotEqual(result.category, STARTING)

    def test_education_navigation_and_evidence(self):
        quote = "I programmed and tested an inventory app for class."
        suggestions = {"skills": [{"skill": "Programming", "support": "demonstrated", "evidence": quote}]}
        with patch.object(agent, "_request_json", return_value=suggestions) as request:
            app = journey_app(default_timeout=20).run()
            app.selectbox(key="education_completed").set_value("High school diploma").run()
            app.selectbox(key="education_in_progress").set_value("Bachelor’s degree").run()
            app.text_input(key="education_field").set_value("Computer science").run()
            app.text_input(key="education_completed_training").set_value("Sample certificate").run()
            app.text_input(key="education_project").set_value(quote).run()

            def click(label):
                next(button for button in app.button if button.label == label).click().run()
                self.assertFalse(app.exception)

            click("Continue")
            click("Back")
            self.assertEqual(app.selectbox(key="education_in_progress").value, "Bachelor’s degree")
            self.assertEqual(app.text_input(key="education_project").value, quote)
            click("Continue")
            finish_athletics(app)
            self.assertEqual(app.session_state.experience_profile["education"]["field"], "Computer science")
            tiles(app, "drivers_interests").set_value(["Learning new technologies"]).run()
            click("Review skills")
            transcript = json.loads(request.call_args.args[1])
            self.assertEqual(transcript, [{"role": "user", "content": quote, "source": "reported_education"}])
            app.radio[0].set_value("Confirm").run()
            with patch("career_reasoning.reason_about_careers", return_value={"recommendations": []}):
                click("Discover careers")
            roles = career_data(app)["roles"]
            self.assertTrue(any(role["group"] == PATHWAY for role in roles))
            self.assertTrue(all(role["nextStep"] for role in roles))
            request.assert_called_once()
