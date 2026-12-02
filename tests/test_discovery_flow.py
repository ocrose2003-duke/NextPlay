"""Athlete-first walkthroughs using synthetic documents and mocked API responses."""

import os
import unittest
from io import BytesIO
from unittest.mock import patch

from docx import Document

from journey_helpers import career_action, career_data, choose_behavior, finish_athletics, go_to_category, go_to_enjoyment, journey_app, tiles

os.environ["PYTHON_DOTENV_DISABLED"] = "1"

import agent
from athletic_library import CATEGORIES, LIBRARY, TEAM


def resume_bytes(text):
    doc = Document()
    doc.add_paragraph(text)
    output = BytesIO()
    doc.save(output)
    return output.getvalue()


def skill(name, evidence, support="demonstrated"):
    return {"skill": name, "evidence": evidence, "support": support,
            "reason": "Review the connection to the specific action described."}


class AthleteDiscoveryTests(unittest.TestCase):
    def click(self, app, label):
        next(button for button in app.button if button.label == label).click().run()
        self.assertFalse(app.exception)

    def start(self, resume=None):
        app = journey_app(default_timeout=20).run()
        app.multiselect(key="athlete_sports").set_value(["Volleyball"]).run()
        for field, value in (("level", "College varsity"),
                             ("status", "Previously competed")):
            app.selectbox(key=f"athlete_{field}").set_value(value).run()
        app.number_input(key="athlete_years").set_value(4).run()
        if resume:
            app.get("file_uploader")[0].upload("sample.docx", resume_bytes(resume)).run()
        self.click(app, "Continue")
        self.assertEqual(app.header[0].value, "Your athletic experience")
        return app

    def test_four_year_college_athlete_only(self):
        with patch.object(agent, "_request_json", return_value={"skills": [
            skill("Instructing", LIBRARY["Explaining techniques"].options[0]),
            skill("Coordination", LIBRARY["Organizing extra practice"].options[0], "possible"),
            skill("Management of Personnel Resources", "I hired and supervised ten employees."),
        ]}) as api:
            app = self.start()
            for behavior in ("Explaining techniques", "Organizing extra practice"):
                choose_behavior(app, behavior, [LIBRARY[behavior].options[0]])
            go_to_category(app, 0)
            self.click(app, "Back")
            self.assertEqual(app.number_input(key="athlete_years").value, 4)
            self.click(app, "Continue")
            go_to_category(app, CATEGORIES.index(TEAM))
            self.assertEqual(tiles(app, f"athletic_group_{CATEGORIES.index(TEAM)}").value, ["Explaining techniques"])
            go_to_enjoyment(app)
            preferences = app.multiselect(key="athletic_enjoyment")
            self.assertEqual(preferences.proto.max_selections, 3)
            preferred = "Teaching or helping others improve"
            preferences.set_value([preferred]).run()
            finish_athletics(app)
            tiles(app, "drivers_interests").set_value(["Working with people"]).run()
            tiles(app, "drivers_outside_interests").set_value(["Community and education"]).run()
            self.assertFalse(api.called)
            self.click(app, "Review skills")
            self.assertNotIn(preferred, api.call_args.args[1])
            self.assertEqual(len(app.radio), 2)
            self.assertNotIn("Confirm", app.radio[1].options)
            app.radio[0].set_value("Confirm").run()
            def recommendations(payload):
                code = next(code for code, title in payload["catalog"] if title == "Tutors")
                signal = next(key for key, value in payload["signals"].items()
                              if value["kind"] == "Confirmed skill evidence")
                return {"hypotheses": [{"occupation_id": code, "title": "Tutors", "signal_id": signal,
                                         "task_query": "provide feedback to students"}]}

            with patch("career_reasoning.reason_about_careers", side_effect=recommendations) as reasoning:
                self.click(app, "Discover careers")
            reasoning.assert_called_once()
            payload = reasoning.call_args.args[0]
            self.assertEqual(payload["athletic_enjoyment_preferences"], [preferred])
            self.assertNotIn(preferred, {signal["text"] for signal in payload["signals"].values()})
            roles = career_data(app)["roles"]
            self.assertTrue(any(role["evidence"] and role["evidence"]["task"] for role in roles))
            self.assertEqual(app.session_state.confirmed_skills, ["Instructing"])
            self.assertTrue(any(role["typicalEducation"] for role in roles))
            self.assertTrue(all(role["nextStep"] for role in roles))
            career_action(app, "interested", roles[0]["code"])
            self.assertIn("Interested", app.session_state.career_feedback.values())
            self.assertTrue(career_data(app)["roles"][0]["interested"])
            before = app.session_state.career_reasoning_profile
            career_action(app, "review")
            for _ in range(2):
                self.click(app, "Back")
            preferences = app.multiselect(key="athletic_enjoyment")
            self.assertEqual(preferences.value, [preferred])
            revised = "Finding patterns and solving problems"
            preferences.set_value([revised]).run()
            finish_athletics(app)
            self.click(app, "Review skills")
            with patch("career_reasoning.reason_about_careers", side_effect=recommendations) as reasoning:
                self.click(app, "Discover careers")
                self.assertEqual(reasoning.call_args.args[0]["athletic_enjoyment_preferences"], [revised])
                app.run()
                reasoning.assert_called_once()
            self.assertNotEqual(before, app.session_state.career_reasoning_profile)
            self.assertEqual(app.session_state.confirmed_skills, ["Instructing"])
            api.assert_called_once()

    def test_basic_resume_with_optional_followup_and_error(self):
        quote = "Helped new volleyball players practice serving."
        with patch.object(agent, "_request_json", side_effect=[
            ValueError("Synthetic résumé error"),
            {"experiences": [{"label": "Serving practice", "quote": quote}]},
            ValueError("Synthetic follow-up error"),
            {"needs_clarification": True, "question": "How did you help them practice?",
             "options": ["I demonstrated the serving motion."]},
            {"skills": [skill("Instructing", "I demonstrated the serving motion.")]},
        ]) as api:
            app = self.start(quote)
            go_to_category(app, len(CATEGORIES) - 1)
            self.click(app, "Find experiences in my résumé")
            self.assertTrue(app.warning)
            self.click(app, "Retry résumé review")
            app.checkbox[0].check().run()
            self.click(app, "Get one optional follow-up")
            self.assertTrue(app.warning)
            app.run()
            self.assertEqual(api.call_count, 3)
            self.click(app, "Retry follow-up")
            app.multiselect(key="athlete_clarification_choices").set_value(
                ["I demonstrated the serving motion."]
            ).run()
            self.assertFalse(any(button.label == "Get one optional follow-up" for button in app.button))
            finish_athletics(app)
            self.click(app, "Review skills")
            app.radio[0].set_value("Clarify").run()
            app.text_input[0].set_value("I demonstrated once and did not run coaching sessions.").run()
            app.radio[0].set_value("Reject").run()
            self.click(app, "Discover careers")
            self.assertFalse(app.session_state.confirmed_skills)
            self.assertFalse(career_data(app)["roles"])
            career_action(app, "review")
            self.assertIn("demonstrated once", app.text_input[0].value)
            self.assertEqual(api.call_count, 5)

    def test_substantial_internship_and_professional_experience(self):
        quote = "I coordinated six volunteers and scheduled their shifts during my internship."
        with patch.object(agent, "_request_json", side_effect=[
            {"experiences": [{"label": "Internship", "quote": quote},
                             {"label": "Invented", "quote": "I managed company finances."}]},
            {"skills": [skill("Coordination", quote)]},
        ]) as api:
            app = self.start(quote + " I also helped reconcile inventory at work.")
            go_to_category(app, len(CATEGORIES) - 1)
            self.click(app, "Find experiences in my résumé")
            self.assertEqual(len(app.checkbox), 1)
            app.checkbox[0].check().run()
            app.text_input(key="athlete_extra_detail").set_value("I reconciled inventory at work.").run()
            finish_athletics(app)
            self.click(app, "Review skills")
            app.radio[0].set_value("Confirm").run()
            with patch("career_reasoning.reason_about_careers", return_value={"recommendations": []}) as reasoning:
                self.click(app, "Discover careers")
                code = career_data(app)["roles"][0]["code"]
                career_action(app, "dismiss", code)
                self.assertNotIn(code, [role["code"] for role in career_data(app)["roles"]])
                career_action(app, "restore")
            reasoning.assert_called_once()
            self.assertEqual(career_data(app)["roles"][0]["code"], code)
            self.assertEqual(api.call_count, 2)

    def test_skipping_and_no_evidence(self):
        with patch.object(agent, "_request_json") as api:
            app = self.start()
            finish_athletics(app)
            self.click(app, "Review skills")
            self.assertTrue(app.info)
            self.click(app, "Discover careers")
            self.assertFalse(career_data(app)["roles"])
            career_action(app, "choose-interests")
            self.assertEqual(app.session_state.onboarding_stage, "drivers")
            api.assert_not_called()

    def test_final_mistake_followup_and_legacy_back_route_to_enjoyment(self):
        app = self.start()
        branches = ("Analyzing game film", "Resolving disagreements", "Organizing extra practice",
                    "Learning from mistakes")
        for label in branches:
            answer = LIBRARY[label].options[0]
            choose_behavior(app, label, [answer])
        journey = app.session_state.athletic_evidence
        self.assertEqual(len(journey["branch_plan"]), 4)
        self.assertEqual(journey["branch_plan"][CATEGORIES[-1]], [branches[-1]])
        self.assertIn(LIBRARY[branches[-1]].question, [item.value for item in app.subheader])

        self.click(app, "Continue")
        preferred = "Trying new ideas and seeing what works"
        app.multiselect(key="athletic_enjoyment").set_value([preferred]).run()
        self.click(app, "Continue")
        self.assertEqual(app.session_state.onboarding_stage, "drivers")

        # An older Stage 3 session has no dedicated screen flag.
        journey = app.session_state.athletic_evidence
        journey.pop("show_enjoyment")
        journey.pop("enjoyment")
        self.click(app, "Back")
        self.assertEqual(app.multiselect(key="athletic_enjoyment").value, [preferred])
        self.click(app, "Skip")
        self.assertEqual(app.session_state.onboarding_stage, "drivers")
        experience = app.session_state.experience_profile
        self.assertFalse(experience["athletic_enjoyment_preferences"])
        self.assertEqual(experience["athletic_records"][-1]["selected_actions"], [answer])
        self.click(app, "Back")
        self.assertEqual(app.multiselect(key="athletic_enjoyment").value, [])

    def test_final_category_routes_to_enjoyment_without_a_followup(self):
        for action in ("Continue", "Skip category"):
            with self.subTest(action=action):
                app = self.start()
                go_to_category(app, len(CATEGORIES) - 1)
                self.click(app, action)
                self.assertEqual(app.session_state.onboarding_stage, "experiences")
                self.assertFalse(app.session_state.athletic_evidence.get("followup"))
                self.assertIsNotNone(app.multiselect(key="athletic_enjoyment"))
                self.click(app, "Skip")
                self.assertEqual(app.session_state.onboarding_stage, "drivers")
                self.click(app, "Back")
                self.assertEqual(app.multiselect(key="athletic_enjoyment").value, [])

    def test_selected_final_behavior_without_new_followup_still_shows_enjoyment(self):
        app = self.start()
        for label in ("Analyzing game film", "Communicating under pressure", "Taking initiative"):
            choose_behavior(app, label, [LIBRARY[label].options[0]])
        # Earlier answers cover all the facets of this behavior.
        final = "Making quick decisions"
        choose_behavior(app, final)
        self.click(app, "Continue")
        self.assertIsNotNone(app.multiselect(key="athletic_enjoyment"))
        self.assertFalse(app.session_state.athletic_evidence.get("followup"))
        self.click(app, "Continue")
        self.assertEqual(app.session_state.experience_profile["athletic_records"][-1]["behavior"], final)

    def test_stage_three_recovers_a_session_that_bypassed_enjoyment(self):
        app = self.start()
        final = "Making quick decisions"
        choose_behavior(app, final)
        app.session_state.onboarding_stage = "drivers"
        app.run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state.onboarding_stage, "experiences")
        self.assertIsNotNone(app.multiselect(key="athletic_enjoyment"))
        self.click(app, "Skip")
        app.run()
        self.assertEqual(app.session_state.onboarding_stage, "drivers")
        self.assertTrue(app.session_state.athletic_enjoyment_completed)
        self.assertEqual(app.session_state.experience_profile["athletic_records"][-1]["behavior"], final)


if __name__ == "__main__":
    unittest.main()
