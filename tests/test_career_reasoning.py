import json
import os
import unittest
from unittest.mock import patch

import pandas as pd

os.environ["PYTHON_DOTENV_DISABLED"] = "1"

from career_decisions import CareerDecisionEngine
import agent
from athletic_library import BEHAVIORAL_TAXONOMY, LIBRARY, athletic_records, evidence_turns, selected_answers
from career_matching import ASSET_DIR, CODE, CareerMatcher, load_aligned_embeddings
from career_readiness import PATHWAY, STARTING, STRETCH, load_training_context
from career_reasoning import evaluate_hypotheses, merge_recommendations, propose_careers, reasoning_fingerprint
from evaluate_product_quality import PROFILES
from profile_skills import build_matching_profile


def sample_profile(persona):
    _, confirmed, interests, topics, education = persona
    return {
        "confirmed": confirmed, "work_interests": interests, "outside_interests": topics,
        "education": education, "athlete_background": {"sports": ["Soccer"]},
        "athletic_behaviors": ["Analyzing game film"] if confirmed else [],
        "athletic_actions": list(PROFILES[1][1].values()) if confirmed else [],
        "academic_evidence": [confirmed["Programming"]] if "Programming" in confirmed else [],
        "other_experience": [], "self_reported_skills": ["Spreadsheets"] if confirmed else [],
        "work_preferences": {}, "explicit_denials": ["Programming"] if confirmed and "Programming" not in confirmed else [],
    }


class CareerReasoningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        careers = pd.read_csv(ASSET_DIR / "nextplay_careers_ml.csv")
        cls.engine = CareerDecisionEngine(
            CareerMatcher(careers, load_aligned_embeddings(careers), job_zones=(2, 3, 4)),
            load_training_context(),
        )

    def baseline(self, profile):
        return self.engine.recommend(profile["confirmed"], profile["work_interests"],
                                     profile["outside_interests"], profile["education"])

    def test_behavioral_ids_and_legacy_snapshots(self):
        answers = [answer for branch in LIBRARY.values() for answer in branch.answers]
        self.assertEqual(len(answers), len({answer.id for answer in answers}))
        self.assertTrue(all(1 <= len(answer.behavioral_signals) <= 2
                            and set(answer.behavioral_signals) <= BEHAVIORAL_TAXONOMY.keys()
                            for answer in answers))
        film = "Analyzing game film"
        snapshot = {"answer_ids": ["film_pattern"], "choices": ["Old wording for the same observation"]}
        self.assertEqual(selected_answers(film, snapshot)[0].label, snapshot["choices"][0])
        self.assertEqual(selected_answers(film, snapshot)[0].id, "film_pattern")
        old, = selected_answers(film, {"choices": ["Tracked performance across games"]})
        self.assertTrue(old.id.startswith("legacy_"))
        self.assertFalse(old.behavioral_signals)

    def test_same_followup_distinguishes_athletes_in_both_model_payloads(self):
        film = "Analyzing game film"
        branch = LIBRARY[film]
        scenarios = [
            ((0, 1, 4), {"analysis", "strategy", "monitoring", "experimentation"}),
            ((2, 3), {"communication", "strategy", "teaching"}),
        ]
        fingerprints = set()
        readiness = []
        for indexes, expected in scenarios:
            picks = [branch.answers[i] for i in indexes]
            transcript = evidence_turns(athletic_records([film], {
                film: {"asked": True, "choices": [pick.label for pick in picks],
                       "answer_ids": [pick.id for pick in picks]},
            }))
            profile = build_matching_profile(
                {"conversation": transcript},
                {"interests": ["Analyzing data"], "outside_interests": ["Business and entrepreneurship"]},
                [], {},
            )
            with patch.object(agent, "_request_json", return_value={"skills": [
                {"skill": "Critical Thinking", "evidence": "analysis", "support": "demonstrated"},
                {"skill": "Monitoring", "evidence": picks[0].label, "support": "possible"},
            ]}) as request:
                evidence = agent.extract_skill_evidence("", ["Critical Thinking", "Monitoring"],
                                                        conversation=transcript, include_reason=True)
            self.assertEqual([item["evidence"] for item in evidence], [picks[0].label])
            turns = json.loads(request.call_args.args[1])
            self.assertEqual({tag for turn in turns for tag in turn.get("behavioral_signals", [])}, expected)
            self.assertTrue(all(turn["question"] == branch.question for turn in turns[1:]))

            def response(payload):
                contexts = [item for signal in payload["signals"].values()
                            for item in signal.get("action_contexts", [])]
                self.assertEqual({tag for item in contexts for tag in item["behavioral_signals"]}, expected)
                self.assertEqual({item["answer_id"] for item in contexts}, {pick.id for pick in picks})
                hypothesis = self.hypothesis(payload, "Market Research Analysts and Marketing Specialists", "analysis")
                hypothesis["task_query"] = " ".join(hypothesis["task_query"])
                return {"hypotheses": [hypothesis]}

            with patch("career_reasoning.reason_about_careers", side_effect=response):
                self.assertEqual(propose_careers(self.engine, profile), [])
            fingerprints.add(reasoning_fingerprint(profile))
            retagged = {**profile, "selected_athletic_actions": [
                {**turn, "behavioral_signals": []} for turn in profile["selected_athletic_actions"]
            ]}
            self.assertNotEqual(reasoning_fingerprint(profile), reasoning_fingerprint(retagged))
            readiness.append(self.baseline(profile))
            self.assertFalse(profile["confirmed"])
        self.assertEqual(len(fingerprints), 2)
        self.assertEqual(*readiness)

    def expand(self, profile):
        hypotheses = propose_careers(self.engine, profile)
        assessments = {}
        self.engine.recommend(profile["confirmed"], profile["work_interests"], profile["outside_interests"],
                              profile["education"], additional_indices=[row[0] for row in hypotheses],
                              assessments=assessments)
        return evaluate_hypotheses(self.engine, hypotheses, assessments)

    def hypothesis(self, payload, title, signal_id):
        code = next(code for code, name in payload["catalog"] if name == title)
        role = self.engine.matcher.careers.set_index(CODE).loc[code]
        return {"occupation_id": code, "title": title, "signal_id": signal_id,
                "task_query": role["Core Tasks"].split(". ")[0][:180].split()[:9]}

    def test_soccer_expands_catalog_before_readiness(self):
        profile = sample_profile(PROFILES[1])
        profile["confirmed"] = {"Critical Thinking": "I compared what opponents did in different formations.",
                                "Learning Strategies": "I reviewed mistakes and tested a change in practice."}
        profile["work_interests"] = ["Creative problem-solving", "Analyzing data", "Working with people"]
        profile["outside_interests"] = ["Technology and games", "Business and entrepreneurship", "Arts and media"]

        def response(payload):
            self.assertNotIn("candidates", payload)
            self.assertIn("Programming", payload["explicit_denials"])
            self.assertEqual(payload["education"]["field"], "Communications")
            self.assertIn({"kind": "Reported athletic behavior", "text": "Analyzing game film"},
                          payload["signals"].values())
            signal = next(key for key, value in payload["signals"].items() if value["kind"] == "Reported athletic action")
            valid = self.hypothesis(payload, "Market Research Analysts and Marketing Specialists", signal)
            valid["task_query"] = " ".join(valid["task_query"])
            return {"hypotheses": [
                {**valid, "occupation_id": "invented"}, {**valid, "signal_id": []},
                {**valid, "title": "Fabricated title"}, {**valid, "task_query": "teleporting interstellar llamas"},
                {**valid, "group": STARTING, "credential": "invented"}, valid,
            ]}

        with patch("career_reasoning.reason_about_careers", side_effect=response):
            ranked = self.expand(profile)
        [(index, decision, signal, task, gap)] = ranked[STRETCH]
        self.assertEqual(decision.category, STRETCH)
        self.assertEqual(signal["kind"], "Reported athletic action")
        self.assertIn(task, self.engine.matcher.careers.at[index, "Core Tasks"])
        self.assertIn(gap, [decision.education, *decision.preparation])
        old_shortlist = self.engine.recommend(profile["confirmed"], profile["work_interests"],
                                              profile["outside_interests"], profile["education"],
                                              limit=16, interest_slots=7)
        self.assertNotIn(index, {item for rows in old_shortlist.values() for item, _ in rows})
        baseline = self.baseline(profile)
        codes = self.engine.matcher.careers[CODE]
        self.assertEqual(merge_recommendations(baseline, ranked, set(), codes)[STRETCH][0][0], index)
        self.assertNotIn(index, [idx for idx, _, _ in merge_recommendations(baseline, ranked, {index}, codes)[STRETCH]])

    def test_technical_profile_preserves_pathway_and_rejects_unsupported_role(self):
        profile = sample_profile(PROFILES[2])

        def response(payload):
            signal = next(key for key, value in payload["signals"].items() if "validated input" in value["text"])
            roles = ["Software Quality Assurance Analysts and Testers", "Project Management Specialists"]
            rows = [self.hypothesis(payload, title, signal) for title in roles]
            for row in rows:
                row["task_query"] = " ".join(row["task_query"])
            return {"hypotheses": rows}

        with patch("career_reasoning.reason_about_careers", side_effect=response):
            ranked = self.expand(profile)
        [(index, decision, signal, _, _)] = ranked[PATHWAY]
        self.assertEqual(self.engine.matcher.careers.at[index, CODE], "15-1253.00")
        self.assertIn("Programming", decision.transfers)
        self.assertEqual(signal["kind"], "Confirmed skill evidence")
        self.assertEqual(sum(map(len, ranked.values())), 1)

    def test_empty_profile_skips_request_and_failure_preserves_baseline(self):
        with patch("career_reasoning.reason_about_careers", side_effect=ValueError) as request:
            self.assertEqual(self.expand(sample_profile(PROFILES[-1])), {})
            request.assert_not_called()
            profile = sample_profile(PROFILES[1])
            ranked = self.expand(profile)
            request.assert_called_once()
        baseline = self.baseline(profile)
        self.assertEqual(merge_recommendations(baseline, ranked, set(), self.engine.matcher.careers[CODE]), {
            group: [(index, decision, None) for index, decision in rows] for group, rows in baseline.items()
        })

    def test_cache_fingerprint_tracks_profile_model_and_version(self):
        profile = sample_profile(PROFILES[1])
        first = reasoning_fingerprint(profile)
        self.assertNotEqual(first, reasoning_fingerprint({**profile, "athletic_actions": ["Different action"]}))
        with patch("career_reasoning.CAREER_HYPOTHESIS_MODEL", "different-model"):
            self.assertNotEqual(first, reasoning_fingerprint(profile))
        with patch("career_reasoning.RECOMMENDATION_VERSION", "next"):
            self.assertNotEqual(first, reasoning_fingerprint(profile))
