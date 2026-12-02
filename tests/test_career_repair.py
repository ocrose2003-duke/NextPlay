import os
import time
import unittest
from unittest.mock import patch

import pandas as pd
from openai import OpenAIError

from journey_helpers import career_action, career_data, journey_app

os.environ["PYTHON_DOTENV_DISABLED"] = "1"

import career_reasoning
from career_decisions import CareerDecisionEngine
from career_matching import ASSET_DIR, CODE, CareerMatcher, load_aligned_embeddings, task_concepts
from career_readiness import PATHWAY, STARTING, STRETCH, load_training_context
from evaluate_career_repair import fixtures


class CareerRepairTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = pd.read_csv(ASSET_DIR / "nextplay_careers_ml.csv")
        cls.engine = CareerDecisionEngine(
            CareerMatcher(cls.catalog, load_aligned_embeddings(cls.catalog), job_zones=(2, 3, 4)),
            load_training_context(),
        )
        cls.profiles = fixtures()

    def recommend(self, key):
        profile = self.profiles[key]
        return self.engine.recommend(profile["confirmed"], profile["work_interests"], profile["outside_interests"],
                                     profile["education"], profile=profile)

    def test_fallback_uses_action_evidence_and_preserves_preparation(self):
        a, b, c, d = (self.recommend(key) for key in "ABCD")
        self.assertFalse(a[STARTING])
        analytical = {self.catalog.at[i, "Title"]: decision for i, decision in a[PATHWAY]}
        self.assertIn("Market Research Analysts and Marketing Specialists", analytical)
        self.assertIn("Management Analysts", analytical)
        self.assertTrue(all(decision.action_tasks for decision in analytical.values()))
        self.assertNotIn("Graphic Designers", analytical)
        self.assertNotIn("Security Managers", analytical)
        self.assertIn("Training and Development Specialists",
                      {self.catalog.at[i, "Title"] for i, _ in b[PATHWAY]})
        self.assertTrue(any("Programming" in decision.transfers for _, decision in c[PATHWAY]))
        self.assertFalse(any(d.values()))
        index = self.catalog.index[self.catalog.Title == "Software Developers"][0]
        profile = self.profiles["A"]
        assessment = self.engine.assess(index, profile["confirmed"], profile["work_interests"],
                                        profile["outside_interests"], profile["education"],
                                        actions=self.engine.action_evidence(profile))
        self.assertIn(assessment.category, {STRETCH, None})
        self.assertIn("Programming", assessment.gaps)

    def test_paraphrase_grounding_and_rejections(self):
        row = {"Core Tasks": "Evaluate alternatives for collecting survey information. Train new employees."}
        self.assertEqual(career_reasoning._ground_task("Compare options for collecting survey results", row),
                         "Evaluate alternatives for collecting survey information.")
        self.assertIsNone(career_reasoning._ground_task("Repair leaking water pipes", row))
        self.assertIn("programming", task_concepts(self.profiles["C"]["confirmed"]["Programming"]))
        self.assertFalse(any("programming" in tags for _, tags in self.engine.action_evidence(self.profiles["A"])))

        def propose(payload):
            title = "Market Research Analysts and Marketing Specialists"
            code = next(code for code, label in payload["catalog"] if label == title)
            signal_id = next(key for key, signal in payload["signals"].items()
                             if signal.get("action_contexts") and signal["kind"] == "Reported athletic action")
            return {"hypotheses": [
                {"occupation_id": code, "title": title, "signal_id": signal_id,
                 "task_query": "repair leaking water pipes"},
                {"occupation_id": code, "title": title, "signal_id": signal_id, "task_id": 999},
                {"occupation_id": code, "title": title, "signal_id": signal_id,
                 "task_id": 0},
            ]}

        status = {}
        with patch.object(career_reasoning, "reason_about_careers", side_effect=propose):
            grounded = career_reasoning.propose_careers(self.engine, self.profiles["A"], request_status=status)
        self.assertEqual(status["outcome"], "success")
        self.assertEqual(len(grounded), 1)
        index, signal, task, _ = grounded[0]
        self.assertIn(task, self.catalog.at[index, "Core Tasks"])
        self.assertTrue(signal["action_contexts"])

    def test_failure_and_successful_empty_are_distinct(self):
        for failure, expected in ((True, "failed"), (False, "success_no_valid_hypotheses")):
            status = {}
            with patch.object(career_reasoning, "reason_about_careers",
                              side_effect=OpenAIError if failure else None, return_value={"hypotheses": []}):
                self.assertEqual(career_reasoning.propose_careers(
                    self.engine, self.profiles["A"], request_status=status), [])
            self.assertEqual(status["outcome"], expected)

    def test_stage_five_retries_api_failure_but_reuses_successful_empty(self):
        app = journey_app(default_timeout=30)
        app.session_state["onboarding_stage"] = "careers"
        with patch("discovery._matching_profile", return_value=self.profiles["A"]), patch.object(
            career_reasoning, "reason_about_careers", side_effect=[OpenAIError, {"hypotheses": []}],
        ) as request:
            app.run()
            self.assertFalse(app.exception)
            roles = career_data(app)["roles"]
            self.assertTrue(any(role["title"] == "Management Analysts" for role in roles))
            self.assertTrue(app.session_state.career_hypotheses_retry_after)
            app.run()
            request.assert_called_once()
            app.session_state["career_hypotheses_retry_after"] = time.monotonic() - 1
            app.run()
            career_action(app, "interested", roles[0]["code"])
            request.assert_called_once()
            career_action(app, "review")
            next(button for button in app.button if button.label == "Discover careers").click().run()
            self.assertFalse(app.exception)
            self.assertIsNone(app.session_state.career_hypotheses_retry_after)
            app.run()
            self.assertEqual(request.call_count, 2)
