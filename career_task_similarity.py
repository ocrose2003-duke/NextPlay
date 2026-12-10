"""Offline task similarity for Phase 1 of career matching."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import sklearn
from sklearn.preprocessing import normalize

ARTIFACT_VERSION = 1
MODEL_DIR = Path(__file__).resolve().parent / "models" / "career_task_lsa" / "v1"
MIN_KNOWN_TERMS = 3
TOP_TASK_FRACTION = 0.5


@dataclass(frozen=True)
class OccupationTasks:
    code: str
    title: str
    tasks: tuple[str, ...]


@dataclass(frozen=True)
class TaskContribution:
    evidence: str
    task: str
    similarity: float
    contribution: float


@dataclass(frozen=True)
class OccupationMatch:
    code: str
    title: str
    score: float
    task_count: int
    contributions: tuple[TaskContribution, ...]


@dataclass(frozen=True)
class SimilarityResult:
    occupations: tuple[OccupationMatch, ...]
    scorable_evidence: tuple[str, ...]
    ignored_evidence: tuple[str, ...]


class CareerTaskSimilarity:
    """Compare verbatim evidence with original catalog tasks in two spaces."""

    def __init__(self, vectorizer, svd, occupations):
        self.vectorizer = vectorizer
        self.svd = svd
        self.occupations = tuple(occupations)
        self._analyze = vectorizer.build_analyzer()
        self._tfidf_tasks = vectorizer.transform(
            [task for occupation in self.occupations for task in occupation.tasks]
        )
        self._latent_tasks = normalize(svd.transform(self._tfidf_tasks)) if svd is not None else None

    @classmethod
    def load(cls, directory=MODEL_DIR):
        """Load a trusted local artifact and verify compatibility and integrity."""
        directory = Path(directory)
        metadata = json.loads((directory / "metadata.json").read_text(encoding="utf-8"))
        if metadata["artifact_version"] != ARTIFACT_VERSION:
            raise ValueError("Unsupported career task model artifact version.")
        if metadata["versions"]["scikit_learn"] != sklearn.__version__:
            raise ValueError("Retrain the career task model with the installed scikit-learn version.")
        model_path = directory / "model.joblib"
        if hashlib.sha256(model_path.read_bytes()).hexdigest() != metadata["artifact_sha256"]:
            raise ValueError("Career task model checksum does not match its metadata.")
        bundle = joblib.load(model_path)
        occupations = tuple(OccupationTasks(item["code"], item["title"], tuple(item["tasks"]))
                            for item in bundle["occupations"])
        if bundle["svd"].n_components != metadata["selected_components"]:
            raise ValueError("Career task model dimensions do not match its metadata.")
        return cls(bundle["vectorizer"], bundle["svd"], occupations)

    def score(self, actions=(), confirmed=None, *, method="lsa"):
        """Rank occupations using action text and the quotes of confirmed skills.

        Repeated quotes count once. Only positive similarities contribute. Each
        quote scores an occupation by the mean of its strongest half of tasks.
        """
        if method not in {"tfidf", "lsa"} or (method == "lsa" and self.svd is None):
            raise ValueError("Choose 'tfidf' or a fitted 'lsa' model.")
        quotes = {}
        for item in (*actions, *(confirmed or {}).values()):
            if isinstance(item, str) and (cleaned := " ".join(item.split())):
                quotes.setdefault(cleaned.casefold(), item)
        evidence = []
        ignored = []
        for quote in quotes.values():
            terms = {token for token in self._analyze(quote)
                     if " " not in token and token in self.vectorizer.vocabulary_}
            (evidence if len(terms) >= MIN_KNOWN_TERMS else ignored).append(quote)
        if not evidence:
            return SimilarityResult((), (), tuple(ignored))

        queries = self.vectorizer.transform(evidence)
        if method == "lsa":
            projected = self.svd.transform(queries)
            keep = np.linalg.norm(projected, axis=1) > 1e-12
            ignored.extend(quote for quote, accepted in zip(evidence, keep) if not accepted)
            evidence = [quote for quote, accepted in zip(evidence, keep) if accepted]
            if not evidence:
                return SimilarityResult((), (), tuple(ignored))
            similarities = normalize(projected[keep]) @ self._latent_tasks.T
        else:
            similarities = (queries @ self._tfidf_tasks.T).toarray()
        similarities = np.clip(similarities, 0.0, 1.0)

        matches = []
        offset = 0
        for occupation in self.occupations:
            count = len(occupation.tasks)
            block = similarities[:, offset:offset + count]
            offset += count
            if not count:
                continue
            # Fractional weight at the boundary preserves the same task
            # fraction even for occupations with odd numbers of tasks.
            mass = max(1.0, count * TOP_TASK_FRACTION)
            weights = np.minimum(1.0, mass - np.arange(int(np.ceil(mass)))) / (mass * len(evidence))
            top = np.argsort(-block, axis=1, kind="stable")[:, :len(weights)]
            values = np.take_along_axis(block, top, axis=1)
            contributions = values * weights
            score = float(contributions.sum())
            if score > 0:
                details = [
                    TaskContribution(evidence[row], occupation.tasks[top[row, col]],
                                     float(values[row, col]), float(contributions[row, col]))
                    for row, col in zip(*np.nonzero(contributions))
                ]
                details.sort(key=lambda item: item.contribution, reverse=True)
                matches.append(OccupationMatch(occupation.code, occupation.title, score, count, tuple(details)))
        matches.sort(key=lambda item: (-item.score, item.code))
        return SimilarityResult(tuple(matches), tuple(evidence), tuple(ignored))
