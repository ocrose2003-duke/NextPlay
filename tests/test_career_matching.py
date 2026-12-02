import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from career_matching import ASSET_DIR, CODE, CareerMatcher, MatchingWeights, load_aligned_embeddings


class CareerMatchingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.careers = pd.read_csv(ASSET_DIR / "nextplay_careers_ml.csv")
        cls.embeddings = load_aligned_embeddings(cls.careers)
        cls.matcher = CareerMatcher(cls.careers, cls.embeddings)

    def test_alignment_by_code_and_validation(self):
        self.assertEqual(self.embeddings.shape, (910, 1536))
        shuffled = self.careers.iloc[[100, 0, 52]]
        np.testing.assert_allclose(load_aligned_embeddings(shuffled), self.embeddings[[100, 0, 52]])
        tampered = shuffled.assign(Title="Wrong title")
        with self.assertRaises(ValueError):
            load_aligned_embeddings(tampered)
        with tempfile.TemporaryDirectory() as path:
            directory = Path(path)
            rows = self.careers[[CODE, "Title"]].iloc[:2]
            rows.to_csv(directory / "nextplay_augmented.csv", index=False)
            rows.assign(**{"Embedding Row": [0, 0]}).to_csv(
                directory / "nextplay_embedding_lookup.csv", index=False
            )
            np.save(directory / "nextplay_embeddings.npy", np.eye(2))
            with self.assertRaises(ValueError):
                load_aligned_embeddings(rows, directory)

    def test_sparse_profiles_and_deduplication(self):
        self.assertTrue(self.matcher.recommend([], [], []).empty)
        skill_only = self.matcher.score(["Critical Thinking"], [], [])
        self.assertNotIn("interests", skill_only)
        interest_only = self.matcher.score([], ["Analyzing data", "Analyzing data"], [])
        self.assertNotIn("skills", interest_only)
        pd.testing.assert_frame_equal(interest_only, self.matcher.score([], ["Analyzing data"], []))

    def test_explanations_use_only_confirmed_quotes_and_data(self):
        evidence = {"Instructing": "I demonstrated a technique to a teammate during practice."}
        result = self.matcher.recommend(evidence, ["Working with people"], ["Community and education"])
        self.assertEqual(len(result), 5)
        why = self.matcher.explain(result.index[0], evidence, ["Working with people"], ["Community and education"])
        self.assertEqual(why["transfers"], list(evidence.items()))
        self.assertNotIn("Instructing", why["gaps"])
        self.assertEqual(why["education"], self.careers.at[result.index[0], "Typical Education"])

    def test_highest_relevance_retained_and_dismissals_respected(self):
        args = (["Coordination"], ["Organizing projects"], ["Business and entrepreneurship"])
        ranked = self.matcher.score(*args)
        recommended = self.matcher.recommend(*args)
        self.assertEqual(ranked.index[0], recommended.index[0])
        without_top = self.matcher.recommend(*args, excluded=[ranked.index[0]])
        self.assertNotIn(ranked.index[0], without_top.index)
        no_diversity = CareerMatcher(self.careers, self.embeddings, MatchingWeights(diversity=0))
        self.assertEqual(ranked.head().index.tolist(), no_diversity.recommend(*args).index.tolist())


if __name__ == "__main__":
    unittest.main()
