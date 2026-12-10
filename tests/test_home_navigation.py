"""Home and resume behavior through the production app."""

import unittest
from unittest.mock import patch

from evaluate_career_repair import athlete_a_session
from journey_helpers import career_action, career_data, click, component_action, journey_app


class HomeNavigationTests(unittest.TestCase):
    def test_resume_onboarding_at_saved_step(self):
        app = journey_app(default_timeout=30).run()
        app.multiselect(key="athlete_sports").set_value(["Volleyball"]).run()
        click(app, "Continue")
        click(app, "Skip category")
        step = app.session_state.athletic_evidence["step"]
        component_action(app, True, event="home")
        self.assertEqual(app.session_state.onboarding_stage, "home")
        self.assertTrue(career_data(app)["returning"])
        component_action(app, "start")
        self.assertEqual(app.session_state.onboarding_stage, "experiences")
        self.assertEqual(app.session_state.athletic_evidence["step"], step)
        self.assertEqual(app.session_state.athlete_background["sports"], ["Volleyball"])

    def test_home_preserves_career_and_workspace_state(self):
        app = journey_app(default_timeout=30)
        for key, value in athlete_a_session().items():
            app.session_state[key] = value
        app.session_state.onboarding_stage = "careers"
        with patch("discovery.propose_careers", return_value=[]) as propose:
            app.run()
            initial = [role["code"] for role in career_data(app)["roles"]]
            anchor = initial[0]
            career_action(app, "interested", anchor)
            related = career_data(app)["relatedCareers"][anchor][0]["code"]
            component_action(app, {"kind": "save-related", "anchor": anchor, "code": related})
            career_action(app, "save-next-play", anchor)
            component_action(app, {"kind": "home", "view": "related", "code": anchor, "relatedCode": related})
            self.assertTrue(career_data(app)["returning"])
            component_action(app, "start")
            data = career_data(app)
            self.assertEqual(data["focusCareer"], anchor)
            self.assertEqual(data["focusRelatedCareer"], related)
            self.assertEqual([role["code"] for role in data["roles"]], initial)
            career_action(app, "home")
            component_action(app, "profile")
            data = career_data(app)
            self.assertEqual([item["count"] for item in data["metrics"]], [3, 2, 0])
            self.assertEqual(len(data["tasks"]), 1)
            for view in ("overview", "experiences", "skills", "saved", "actions", "identity"):
                component_action(app, {"kind": view})
                component_action(app, {"kind": "home"})
                self.assertEqual(app.session_state.onboarding_stage, "home")
                component_action(app, "profile")
                self.assertEqual(career_data(app)["view"], view)
                if view == "identity":
                    click(app, "Done editing")
            component_action(app, {"kind": "careers"})
            self.assertEqual([role["code"] for role in career_data(app)["roles"]], initial)
            propose.assert_called_once()
