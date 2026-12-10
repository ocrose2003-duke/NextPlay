"""Fit and save NextPlay's offline task-similarity model."""

import argparse
from collections import Counter
from dataclasses import asdict
import hashlib
import inspect
import io
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import scipy
import sklearn
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from threadpoolctl import threadpool_limits

from career_matching import ASSET_DIR, CODE, occupation_tasks
from career_task_similarity import (
    ARTIFACT_VERSION, MIN_KNOWN_TERMS, MODEL_DIR, TOP_TASK_FRACTION,
    CareerTaskSimilarity, OccupationTasks,
)

SEED = 42
DIMENSIONS = (32, 64, 128, 256)
TFIDF_CONFIG = {
    "stop_words": "english", "ngram_range": (1, 2), "min_df": 2,
    "sublinear_tf": True, "norm": "l2",
}
SVD_CONFIG = {"algorithm": "randomized", "n_iter": 7, "random_state": SEED}

# Written for model selection only. The given SOC code is one plausible task
# analogue for each probe. These targets do not label overall career fit.
DEVELOPMENT_PROBES = (
    ("I checked article drafts for spelling and verified that the facts were correct.", "27-3041.00"),
    ("I collected river water and soil samples and tested them for pollution.", "19-4042.00"),
    ("I interpreted speakers' statements in another language while keeping their original meaning.", "27-3091.00"),
    ("I planned event transportation and arranged catering and meeting facilities for attendees.", "13-1121.00"),
    ("I prepared questionnaires, interviewed participants, and summarized their survey responses.", "19-3022.00"),
    ("I calibrated lab equipment and compared product test results with control limits.", "19-4099.01"),
    ("I inspected construction work and reviewed building plans for compliance with local codes.", "47-4011.00"),
    ("I placed text and images on pages and checked the proofs before printing.", "43-9031.00"),
)


def development_ranks(model, method):
    ranks = []
    for quote, code in DEVELOPMENT_PROBES:
        result = model.score([quote], method=method)
        ranks.append(next((rank for rank, match in enumerate(result.occupations, 1)
                           if match.code == code), None))
    return {
        "ranks": ranks,
        "mrr": float(np.mean([1 / rank if rank else 0.0 for rank in ranks])),
    }


def train(dataset, output):
    dataset_bytes = dataset.read_bytes()
    rows = pd.read_csv(io.BytesIO(dataset_bytes), usecols=[CODE, "Title", "Core Tasks"])
    if rows[CODE].isna().any() or rows["Title"].isna().any() or not rows[CODE].is_unique:
        raise ValueError("Training rows need unique occupation codes and nonempty titles.")
    occupations = tuple(
        OccupationTasks(row[CODE], row["Title"], occupation_tasks(row))
        for row in rows.sort_values(CODE).to_dict("records")
    )
    tasks = [task for occupation in occupations for task in occupation.tasks]
    vectorizer = TfidfVectorizer(**TFIDF_CONFIG)
    matrix = vectorizer.fit_transform(tasks)
    if min(matrix.shape) <= max(DIMENSIONS):
        raise ValueError(f"Dimension sweep {DIMENSIONS} requires more rows and terms than {matrix.shape}.")

    lexical = CareerTaskSimilarity(vectorizer, None, occupations)
    with threadpool_limits(limits=1):
        baseline = development_ranks(lexical, "tfidf")
        candidates = []
        for dimensions in DIMENSIONS:
            svd = TruncatedSVD(n_components=dimensions, **SVD_CONFIG).fit(matrix)
            model = CareerTaskSimilarity(vectorizer, svd, occupations)
            diagnostics = {
                "components": dimensions,
                "explained_variance_ratio_sum": float(svd.explained_variance_ratio_.sum()),
                **development_ranks(model, "lsa"),
            }
            candidates.append((diagnostics, svd))
    selected, svd = max(candidates, key=lambda item: (item[0]["mrr"], -item[0]["components"]))

    output.mkdir(parents=True, exist_ok=True)
    model_path = output / "model.joblib"
    joblib.dump({
        "vectorizer": vectorizer, "svd": svd,
        "occupations": [asdict(occupation) for occupation in occupations],
    }, model_path, compress=3)
    metadata = {
        "artifact_version": ARTIFACT_VERSION,
        "artifact_sha256": hashlib.sha256(model_path.read_bytes()).hexdigest(),
        "versions": {
            "scikit_learn": sklearn.__version__, "numpy": np.__version__,
            "scipy": scipy.__version__, "pandas": pd.__version__, "joblib": joblib.__version__,
        },
        "dataset": {
            "file": dataset.name, "sha256": hashlib.sha256(dataset_bytes).hexdigest(),
            "provenance": "Local O*NET-derived occupation catalog bundled with NextPlay.",
            "columns": [CODE, "Title", "Core Tasks"],
            "splitter": "career_matching.occupation_tasks",
            "splitter_source_sha256": hashlib.sha256(inspect.getsource(occupation_tasks).encode()).hexdigest(),
            "occupations": len(occupations),
            "occupations_with_no_tasks": [occupation.code for occupation in occupations if not occupation.tasks],
            "task_count_histogram": dict(sorted(Counter(len(occupation.tasks) for occupation in occupations).items())),
            "task_count": len(tasks), "unique_exact_task_texts": len(set(tasks)),
            "zero_tfidf_task_rows": int(np.count_nonzero(matrix.getnnz(axis=1) == 0)),
            "vocabulary_size": matrix.shape[1],
        },
        "tfidf": TFIDF_CONFIG,
        "svd": SVD_CONFIG,
        "selection": {
            "rule": "Highest mean reciprocal rank on development task probes; smaller model wins ties.",
            "positions_start_at": 1,
            "development_probes": [{"text": quote, "reference_soc": code} for quote, code in DEVELOPMENT_PROBES],
            "tfidf_baseline": baseline,
            "lsa_sweep": [diagnostics for diagnostics, _ in candidates],
        },
        "selected_components": selected["components"],
        "explained_variance_ratio": svd.explained_variance_ratio_.tolist(),
        "inference": {
            "normalization": "L2-normalized TF-IDF and SVD projections for tasks and queries",
            "min_distinct_known_unigrams": MIN_KNOWN_TERMS,
            "top_task_fraction": TOP_TASK_FRACTION,
            "aggregation": "Mean over unique quotes of the fractional top-task mean of positive cosine similarity",
        },
    }
    (output / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return selected


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=ASSET_DIR / "nextplay_careers_ml.csv")
    parser.add_argument("--output", type=Path, default=MODEL_DIR)
    args = parser.parse_args()
    print(json.dumps(train(args.dataset, args.output), indent=2))
