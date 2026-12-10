import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
import pandas as pd

from career_decisions import Decision
from career_matching import ASSET_DIR, CODE, load_aligned_embeddings
from career_reasoning import merge_recommendations
from evaluate_occupational_diversity import profile_splits
from journey_helpers import career_data, journey_app
from occupational_diversity import MODEL_DIR, OccupationSpace, occupational_features, rerank_visible


def row(index, relevance, connection=None):
    decision = Decision("Transferable Pathways", (), (), ("Instructing",), (), (),
                        "Typical education", (), "Next step", relevance=relevance)
    return index, decision, connection


class OccupationalDiversityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.careers = pd.read_csv(ASSET_DIR / "nextplay_careers_ml.csv")
        cls.space = OccupationSpace.load(cls.careers)

    def test_fitted_artifacts_and_mapping_are_aligned_by_code(self):
        reordered = self.careers.iloc[::-1]
        loaded = OccupationSpace.load(reordered)
        self.assertEqual(self.space.positions, loaded.positions)
        np.testing.assert_array_equal(self.space.clusters, loaded.clusters)
        mapping = pd.read_csv(MODEL_DIR / "occupation_clusters.csv").set_index(CODE)
        for code, position in loaded.positions.items():
            self.assertEqual(mapping.at[code, "Cluster v1"], loaded.clusters[position])
        self.assertEqual(loaded.attributes.shape, (910, 128))
        self.assertEqual(loaded.principal_components.shape[1], 24)

    def test_feature_schema_excludes_existing_outputs_and_rejects_bad_snapshot(self):
        features = occupational_features(self.careers)
        self.assertFalse(any("Cluster" in name or name.startswith("PCA") for name in features))
        changed = self.careers.copy()
        column = features.columns[0]
        changed.loc[0, column] = 4.999
        with self.assertRaisesRegex(ValueError, "differ from the trained"):
            OccupationSpace.load(changed)
        changed.loc[0, column] = np.nan
        with self.assertRaisesRegex(ValueError, "finite"):
            occupational_features(changed)

    def test_missing_bundle_and_unavailable_space(self):
        with TemporaryDirectory() as directory:
            with self.assertRaises(FileNotFoundError):
                OccupationSpace.load(self.careers, Path(directory))
        rows = [row(0, .9), row(1, .8), row(2, .78)]
        self.assertIs(rerank_visible(rows, None, None, method="kmeans", weight=.1), rows)

    def test_cluster_changes_visible_order_within_relevance_window(self):
        codes = pd.Series(["11-1", "11-2", "12-1", "13-1"])
        cluster = np.array([0, 0, 1, 1])
        coordinates = np.array([[1, 0], [1, 0], [0, 1], [0, 1]])
        space = OccupationSpace(dict(zip(codes, range(4))), coordinates, coordinates, cluster)
        connection = ({"text": "I taught teammates."}, "Instruct new employees.", "Next step")
        rows = [row(0, .80), row(1, .78, connection), row(2, .76), row(3, .60)]
        varied = rerank_visible(rows, codes, space, method="kmeans", weight=.12)
        self.assertEqual([item[0] for item in varied], [0, 2, 1, 3])
        self.assertIs(varied[2][2], connection)
        self.assertIs(varied[-1], rows[-1])
        with self.assertRaises(ValueError):
            rerank_visible(rows, codes, space, method="unknown", weight=.12)

    def test_report_preserves_empty_fixture_and_dismissed_replay_cards(self):
        report = json.loads((ASSET_DIR / "occupational_diversity_evaluation.json").read_text())
        self.assertTrue(set(report["development_profiles"]).isdisjoint(report["heldout_profiles"]))
        for method in report["heldout"].values():
            self.assertFalse(method["outputs"]["D_existing_empty/offline"]["groups"])
            self.assertTrue(any(case["approved_replay_hypotheses"] for case in method["outputs"].values()))
            for case in method["outputs"].values():
                cards = [card for group in case["groups"].values() for card in group["cards"]]
                self.assertTrue(set(case["dismissed_codes"]).isdisjoint(card["code"] for card in cards))

    def test_stage_five_counterfactual_reaches_the_rendered_cards(self):
        report = json.loads((ASSET_DIR / "occupational_diversity_evaluation.json").read_text())
        method = report["selected_ml_method"]
        weight = report["frozen_weights"][method]
        profile = profile_splits()[1]["volleyball"]
        embeddings = load_aligned_embeddings(self.careers)

        def experiment(baseline, ranked, hidden, codes):
            merged = merge_recommendations(baseline, ranked, hidden, codes)
            return {group: rerank_visible(rows, codes, self.space, method=method,
                                         weight=weight, embeddings=embeddings)
                    for group, rows in merged.items()}

        def displayed(merge):
            app = journey_app(default_timeout=30)
            app.session_state["onboarding_stage"] = "careers"
            with patch("discovery._matching_profile", return_value=profile), patch(
                "discovery.propose_careers", return_value=[],
            ), patch("discovery.merge_recommendations", side_effect=merge):
                app.run()
            self.assertFalse(app.exception)
            return [card["code"] for card in career_data(app)["roles"] if card["group"] == "Transferable Pathways"]

        observed = {}
        for name, merge in (("production", merge_recommendations), (method, experiment)):
            expected = report["heldout"][name]["outputs"]["volleyball/offline"]["groups"]["Transferable Pathways"]
            observed[name] = displayed(merge)
            self.assertEqual(observed[name], [card["code"] for card in expected["cards"]])
        self.assertNotEqual(observed["production"], observed[method])
