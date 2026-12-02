import os
import unittest
from unittest.mock import patch

import pandas as pd

from journey_helpers import choose_behavior, finish_athletics, journey_app

os.environ["PYTHON_DOTENV_DISABLED"] = "1"

import agent
from athletic_library import LIBRARY
from career_decisions import GENERIC_SKILLS, CareerDecisionEngine
from career_matching import ASSET_DIR, CareerMatcher, load_aligned_embeddings
from career_readiness import PATHWAY, STARTING, STRETCH, load_training_context
from evaluate_product_quality import PROFILES
from profile_skills import build_matching_profile, decision_key, skill_catalog


class ProductQualityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        careers = pd.read_csv(ASSET_DIR / "nextplay_careers_ml.csv")
        cls.engine = CareerDecisionEngine(
            CareerMatcher(careers, load_aligned_embeddings(careers), job_zones=(2, 3, 4)),
            load_training_context(),
        )

    def test_six_personas_and_meaningful_connections(self):
        for label, skills, interests, topics, education in PROFILES:
            with self.subTest(persona=label):
                groups = self.engine.recommend(skills, interests, topics, education)
                for group, items in groups.items():
                    for _, result in items:
                        self.assertEqual(result.category, group)
                        if group in {PATHWAY, STARTING}:
                            self.assertTrue(set(result.transfers) - GENERIC_SKILLS)
                        if group == STARTING:
                            self.assertTrue(result.work or result.topics)
                            self.assertFalse(result.gaps)
                        if group == STRETCH:
                            self.assertTrue(result.work or result.topics)
                if not skills and not interests:
                    self.assertEqual(sum(map(len, groups.values())), 0)
                elif label.startswith(("A.", "E.")):
                    self.assertTrue(groups[PATHWAY])
                elif label.startswith("B."):
                    self.assertFalse(groups[STARTING])
                    self.assertTrue(groups[PATHWAY] and groups[STRETCH])

    def test_reported_failure_modes_are_never_promoted(self):
        _, skills, interests, topics, education = PROFILES[1]
        careers = self.engine.matcher.careers
        for title in ("Database Architects", "Nuclear Engineers", "Software Developers",
                      "Career/Technical Education Teachers, Secondary School", "Logistics Engineers"):
            index = careers[careers["Title"] == title].index[0]
            with self.subTest(role=title):
                result = self.engine.assess(index, skills, interests, topics, education)
                self.assertIn(result.category, {STRETCH, None})
        for title in ("Pest Control Workers", "Government Property Inspectors and Investigators"):
            index = careers[careers["Title"] == title].index[0]
            self.assertIsNone(self.engine.assess(index, skills, interests, topics, education).category)
        software = careers[careers["Title"] == "Software Developers"].index[0]
        result = self.engine.assess(software, skills, interests, topics, education)
        self.assertEqual(result.category, STRETCH)
        self.assertIn("Programming", result.gaps)
        self.assertNotIn("no programming", result.education.casefold())
        _, technical, interests, topics, education = PROFILES[2]
        result = self.engine.assess(software, technical, interests, topics, education)
        self.assertNotIn("Programming", result.gaps)
        self.assertIn("Programming", result.transfers)

    def test_confirmed_only_and_denials_are_respected(self):
        entries = [
            {"skill": "Programming", "evidence": "I programmed a script.", "support": "demonstrated"},
            {"skill": "Instructing", "evidence": "I showed a drill.", "support": "demonstrated"},
            {"skill": "Coordination", "evidence": "I scheduled practice.", "support": "demonstrated"},
            {"skill": "Public speaking", "evidence": "I spoke to the group.", "support": "possible"},
        ]
        decisions = {
            decision_key(item["skill"], item["evidence"]): {"decision": decision}
            for item, decision in zip(entries, ("Confirm", "Reject", "Needs review", "Confirm"))
        }
        result = build_matching_profile({
            "conversation": [{"role": "user", "content": "I have never programmed."}],
            "education": {"reported_skills": ["Python", "SQL"]},
        }, {}, entries, decisions)
        self.assertEqual(result["confirmed"], {})
        self.assertIn("Programming", result["explicit_denials"])
        self.assertEqual(result["self_reported_skills"], ["Python", "SQL"])

    def test_education_search_custom_skill_and_navigation(self):
        catalog, _ = skill_catalog()
        self.assertGreaterEqual(len(catalog), 75)
        self.assertTrue({"Presenting ideas", "Public speaking", "Presentation design"} <= set(catalog))
        with patch.object(agent, "_request_json") as request:
            app = journey_app(default_timeout=20).run()
            app.selectbox(key="education_in_progress").set_value("Not currently enrolled").run()
            app.text_input(key="education_minor").set_value("Design").run()
            app.multiselect(key="education_reported_skills").set_value(
                ["Public speaking", "SQL", "Library cataloging"]
            ).run()

            def click(label):
                next(button for button in app.button if button.label == label).click().run()
                self.assertFalse(app.exception)

            click("Continue")
            click("Back")
            self.assertEqual(app.selectbox(key="education_in_progress").value, "Not currently enrolled")
            self.assertEqual(app.text_input(key="education_minor").value, "Design")
            self.assertIn("Library cataloging", app.multiselect(key="education_reported_skills").value)
            self.assertNotIn("Actions you took while learning", [item.label for item in app.multiselect])
            click("Continue")
            finish_athletics(app)
            click("Review skills")
            self.assertTrue(any("Self-reported learning skills" in item.value for item in app.caption))
            click("Discover careers")
            self.assertFalse(app.session_state.confirmed_skills)
            request.assert_not_called()

    def test_bulk_confirmation_and_new_evidence_reassessment(self):
        note = "I showed a teammate where to place their feet and watched them practice."
        with patch.object(agent, "_request_json", side_effect=[
            {"skills": [
                {"skill": "Instructing", "evidence": LIBRARY["Explaining techniques"].options[0], "support": "demonstrated"},
                {"skill": "Coordination", "evidence": LIBRARY["Organizing extra practice"].options[0], "support": "demonstrated"},
            ]},
            {"skills": [{"skill": "Instructing", "evidence": note, "support": "demonstrated"}]},
        ]) as request:
            app = journey_app(default_timeout=20).run()

            def click(label):
                next(button for button in app.button if button.label == label).click().run()
                self.assertFalse(app.exception)

            click("Continue")
            for behavior in ("Explaining techniques", "Organizing extra practice"):
                choose_behavior(app, behavior, [LIBRARY[behavior].options[0]])
            finish_athletics(app)
            click("Review skills")
            app.multiselect(key="bulk_skill_review").set_value(["Instructing", "Coordination"]).run()
            click("Confirm selected skills")
            self.assertEqual(set(app.session_state.confirmed_skills), {"Instructing", "Coordination"})
            app.radio[0].set_value("Clarify").run()
            app.text_input[0].set_value(note).run()
            click("Reassess Instructing")
            self.assertEqual(app.session_state.confirmed_skills, ["Coordination"])
            self.assertTrue(any(note in item.value for item in app.text))
            app.radio[0].set_value("Confirm").run()
            with patch("career_reasoning.reason_about_careers", return_value={"recommendations": []}):
                click("Discover careers")
            self.assertIn("Instructing", app.session_state.confirmed_skills)
            self.assertEqual(request.call_count, 2)
