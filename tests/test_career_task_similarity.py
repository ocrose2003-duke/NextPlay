import hashlib
import json
import unittest

from sklearn.feature_extraction.text import TfidfVectorizer

from career_matching import ASSET_DIR, occupation_tasks
from career_task_similarity import MODEL_DIR, CareerTaskSimilarity, OccupationTasks
from evaluate_career_task_similarity import METHODS, evaluation_cases
from train_career_task_similarity import DEVELOPMENT_PROBES


class CareerTaskSimilarityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = CareerTaskSimilarity.load()
        cls.profiles = evaluation_cases()

    def test_artifact_provenance_and_corpus(self):
        metadata = json.loads((MODEL_DIR / "metadata.json").read_text(encoding="utf-8"))
        dataset = ASSET_DIR / metadata["dataset"]["file"]
        self.assertEqual(hashlib.sha256(dataset.read_bytes()).hexdigest(), metadata["dataset"]["sha256"])
        self.assertEqual(len(self.model.occupations), metadata["dataset"]["occupations"])
        self.assertEqual(sum(len(row.tasks) for row in self.model.occupations), metadata["dataset"]["task_count"])
        self.assertEqual(len(self.model.svd.explained_variance_ratio_), metadata["selected_components"])

    def test_confirmed_quotes_and_actions_are_deduplicated(self):
        confirmed = self.profiles["stage_five_C"]["confirmed"]
        quote = confirmed["Programming"]
        for method in METHODS:
            with self.subTest(method=method):
                actions = self.model.score([quote], method=method)
                self.assertTrue(actions.occupations)
                self.assertEqual(actions, self.model.score(confirmed={"Programming": quote}, method=method))
                self.assertEqual(actions, self.model.score([quote, quote.upper()], {"Programming": quote}, method=method))
                self.assertFalse(self.model.score(confirmed={"Programming": ""}, method=method).occupations)

    def test_minimal_and_irrelevant_inputs(self):
        for method in METHODS:
            for name in ("stage_five_D", "minimal", "out_of_vocabulary"):
                with self.subTest(method=method, name=name):
                    result = self.model.score(self.profiles[name].get("athletic_actions", ()), method=method)
                    self.assertFalse(result.occupations)
                    self.assertFalse(result.scorable_evidence)
            # The lexical coverage check cannot tell whether a well-formed
            # sentence is relevant athlete evidence. This belongs at the caller.
            unrelated = self.profiles["unrelated_in_vocabulary"]["athletic_actions"]
            self.assertEqual(self.model.score(unrelated, method=method).scorable_evidence, tuple(unrelated))

    def test_held_out_paraphrases_and_different_sports(self):
        catalog = {row.code: row for row in self.model.occupations}
        development_phrases = {quote.casefold() for quote, _ in DEVELOPMENT_PROBES}
        for method in METHODS:
            ranks = {}
            for name in ("swimmer", "swimmer_paraphrase", "volleyball", "volleyball_paraphrase"):
                with self.subTest(method=method, name=name):
                    actions = self.profiles[name]["athletic_actions"]
                    self.assertTrue(development_phrases.isdisjoint(quote.casefold() for quote in actions))
                    result = self.model.score(actions, method=method)
                    self.assertEqual(result.scorable_evidence, tuple(actions))
                    self.assertTrue(result.occupations)
                    ranks[name] = [match.code for match in result.occupations[:5]]
                    for match in result.occupations[:5]:
                        self.assertEqual(match.title, catalog[match.code].title)
                        self.assertAlmostEqual(match.score, sum(item.contribution for item in match.contributions))
                        self.assertGreater(match.score, 0.0)
                        self.assertLessEqual(match.score, 1.0)
                        for item in match.contributions:
                            self.assertIn(item.task, catalog[match.code].tasks)
                            self.assertIn(item.evidence, actions)
            self.assertNotEqual(ranks["swimmer"], ranks["volleyball"])

    def test_fractional_task_aggregation_accounts_for_task_count(self):
        tasks = occupation_tasks({
            "Core Tasks": "Compare measured samples. Document testing procedures. Schedule repair work."
        })
        vectorizer = TfidfVectorizer().fit(tasks)
        model = CareerTaskSimilarity(vectorizer, None, (
            OccupationTasks("A", "Three tasks", tasks),
            OccupationTasks("B", "Six tasks", tasks * 2),
            OccupationTasks("C", "No tasks", ()),
        ))
        first, second = model.score(["Compare measured samples"], method="tfidf").occupations
        self.assertEqual({first.code, second.code}, {"A", "B"})
        self.assertAlmostEqual(first.score, 2 / 3)
        self.assertAlmostEqual(first.score, second.score)
