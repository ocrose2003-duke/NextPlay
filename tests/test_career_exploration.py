import json
import unittest
from unittest.mock import patch

import pandas as pd

from career_exploration import CareerExploration, title_family
from career_matching import ASSET_DIR, CODE
from evaluate_career_repair import fixtures
from journey_helpers import career_action, career_data, journey_app


class CareerExplorationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.careers = pd.read_csv(ASSET_DIR / "nextplay_careers_ml.csv")
        cls.catalog = cls.careers.set_index(CODE)
        cls.explorer = CareerExploration.load(cls.careers)
        cls.report = json.loads((ASSET_DIR / "career_exploration_evaluation.json").read_text())

    def test_fitted_pca_and_standardized_spaces_have_different_neighbors(self):
        self.assertEqual(self.explorer.spaces["pca"].shape, (910, 24))
        self.assertEqual(self.explorer.spaces["standardized"].shape, (910, 128))
        for example in self.report["examples"].values():
            for method in ("pca", "standardized"):
                code = self.catalog.index[self.catalog["Title"] == example["title"]].item()
                actual = self.explorer.neighbors(code, representation=method)
                self.assertEqual([item.code for item in actual], [item["code"] for item in example[method]])
        nursing = self.report["examples"]["nursing"]
        market = self.report["examples"]["market_research"]
        self.assertTrue(any(
            [item["code"] for item in example["pca"]] != [item["code"] for item in example["standardized"]]
            for example in (nursing, market)
        ))

    def test_exploration_load_does_not_use_cluster_assignments(self):
        with patch("sklearn.cluster.KMeans.predict", side_effect=AssertionError("Unexpected cluster use")):
            explorer = CareerExploration.load(self.careers)
        self.assertEqual(explorer.neighbors("13-1161.00"), self.explorer.neighbors("13-1161.00"))

    def test_excludes_anchor_title_variants_dismissals_and_other_job_zones(self):
        anchor = "25-2058.00"
        original = self.explorer.neighbors(anchor)
        hidden = original[0].code
        related = self.explorer.neighbors(anchor, excluded=[hidden])
        self.assertEqual(len(related), 4)
        titles = [title_family(self.catalog.at[code, "Title"]) for code in [anchor, *(r.code for r in related)]]
        self.assertEqual(len(set(titles)), len(titles))
        self.assertNotIn(hidden, [item.code for item in related])
        self.assertTrue(all(self.catalog.at[item.code, "Job Zone"] in (2, 3, 4) for item in related))
        only_two = {item.code for item in original[:2]}
        self.assertEqual(self.explorer.neighbors(anchor, excluded=set(self.catalog.index) - only_two), ())
        self.assertEqual(self.explorer.neighbors("29-9091.00"), ())  # Job Zone 5
        self.assertEqual(self.explorer.neighbors("missing"), ())

    def test_explanations_are_shared_original_catalog_ratings(self):
        for anchor in ("47-2031.00", "29-1141.00", "27-1024.00"):
            for neighbor in self.explorer.neighbors(anchor):
                self.assertTrue(neighbor.attributes)
                for attribute in neighbor.attributes:
                    self.assertEqual(attribute.anchor_rating, self.catalog.at[anchor, attribute.column])
                    self.assertEqual(attribute.neighbor_rating, self.catalog.at[neighbor.code, attribute.column])
                    self.assertGreaterEqual(min(attribute.anchor_rating, attribute.neighbor_rating), 3.25)
                    self.assertLessEqual(abs(attribute.anchor_rating - attribute.neighbor_rating), .75)

    def test_stage_five_saving_uses_pca_without_changing_rankings(self):
        app = journey_app(default_timeout=30)
        app.session_state["onboarding_stage"] = "careers"
        anchor = "13-1161.00"
        with patch("discovery._matching_profile", return_value=fixtures()["A"]), patch(
            "discovery.propose_careers", return_value=[],
        ) as propose:
            app.run()
            self.assertFalse(app.exception)
            before = career_data(app)
            self.assertEqual(before["relatedCareers"], {})
            self.assertIn(anchor, [role["code"] for role in before["roles"]])
            career_action(app, "interested", anchor)
            saved = career_data(app)
            expected = self.explorer.neighbors(anchor)
            cards = saved["relatedCareers"][anchor]
            self.assertEqual([card["code"] for card in cards], [item.code for item in expected])
            self.assertNotEqual([card["code"] for card in cards],
                                [item.code for item in self.explorer.neighbors(anchor, representation="standardized")])
            for card, item in zip(cards, expected):
                self.assertEqual(card["sharedAttributes"], [attribute.name for attribute in item.attributes])
                self.assertIn("typicalEducation", card)
                self.assertNotIn("group", card)
            self.assertEqual(saved["groups"], before["groups"])
            self.assertEqual(saved["roles"],
                             [dict(role, interested=True) if role["code"] == anchor else role for role in before["roles"]])
            with patch("stage_five._exploration_model", side_effect=FileNotFoundError):
                app.run()
                unavailable = career_data(app)
                self.assertEqual(unavailable["roles"], saved["roles"])
                self.assertEqual(unavailable["relatedCareers"], {})
            career_action(app, "interested", anchor)
            self.assertEqual(career_data(app)["relatedCareers"], {})
            propose.assert_called_once()
