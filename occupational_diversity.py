"""Occupation-only PCA and cluster similarities for a Stage 5 reranking experiment."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import sklearn
from sklearn.preprocessing import normalize

from career_matching import CODE

MODEL_DIR = Path(__file__).resolve().parent / "models" / "occupational_diversity" / "v1"
ARTIFACT_VERSION = 1
FEATURE_GROUPS = {"Essential: ": 10, "Skill: ": 25, "Ability: ": 52, "Activity: ": 41}
RELEVANCE_WINDOW = .05


def occupational_features(careers):
    """Return only the 128 occupational importance ratings in canonical order."""
    columns = sorted(column for column in careers if column.startswith(tuple(FEATURE_GROUPS)))
    counts = {prefix: sum(column.startswith(prefix) for column in columns) for prefix in FEATURE_GROUPS}
    if counts != FEATURE_GROUPS:
        raise ValueError(f"Unexpected occupational feature counts: {counts}")
    if careers[CODE].isna().any() or not careers[CODE].is_unique:
        raise ValueError("Occupation codes must be present and unique.")
    values = careers.set_index(CODE)[columns].astype(float).sort_index()
    if not np.isfinite(values.to_numpy()).all():
        raise ValueError("Occupational attributes must be finite and complete.")
    if not ((values >= 1) & (values <= 5)).all().all():
        raise ValueError("Occupational attributes must lie in the 1–5 importance scale.")
    return values


def feature_digest(values):
    names = json.dumps([values.index.tolist(), values.columns.tolist()], ensure_ascii=False).encode()
    return hashlib.sha256(names + values.to_numpy(dtype="<f8").tobytes()).hexdigest()


def load_fitted_occupation_model(careers, directory=MODEL_DIR):
    """Read the trusted estimators and verify their alignment to the input catalog."""
    directory = Path(directory)
    metadata = json.loads((directory / "metadata.json").read_text(encoding="utf-8"))
    if metadata["artifact_version"] != ARTIFACT_VERSION or metadata["scikit_learn"] != sklearn.__version__:
        raise ValueError("Unsupported occupational model version.")
    values = occupational_features(careers)
    if feature_digest(values) != metadata["feature_sha256"]:
        raise ValueError("Occupation ratings differ from the trained model catalog.")
    model_path = directory / "model.joblib"
    if hashlib.sha256(model_path.read_bytes()).hexdigest() != metadata["artifact_sha256"]:
        raise ValueError("Occupational model checksum does not match its metadata.")
    return values, joblib.load(model_path)


@dataclass(frozen=True)
class OccupationSpace:
    positions: dict
    attributes: np.ndarray
    principal_components: np.ndarray
    clusters: np.ndarray

    @classmethod
    def load(cls, careers, directory=MODEL_DIR):
        """Load fitted estimators from a trusted local bundle and align by SOC."""
        values, bundle = load_fitted_occupation_model(careers, directory)
        scaled = bundle["scaler"].transform(values)
        projected = bundle["pca"].transform(scaled)
        return cls(
            {code: position for position, code in enumerate(values.index)},
            normalize(scaled), normalize(projected), bundle["kmeans"].predict(projected),
        )


def rerank_visible(rows, codes, space, *, method, weight, embeddings=None, limit=3):
    """Rerank a validated Stage 5 group and retain its original rows as the tail."""
    if space is None or len(rows) < 3 or limit < 2 or weight == 0:
        return rows
    if method not in {"pca", "kmeans", "hybrid", "embedding_control", "relevance_control"}:
        raise ValueError(f"Unknown occupational diversity method: {method}")
    try:
        positions = [space.positions[codes.at[row[0]]] for row in rows]
    except KeyError:
        return rows

    raw = np.array([row[1].relevance for row in rows], dtype=float)
    relevance = raw + np.array([.035 if row[2] else 0 for row in rows])
    anchors = [0]
    remaining = np.ones(len(rows), dtype=bool)
    remaining[0] = False
    # Retain the first merged result. Effects are confined to the rest of
    # the visible window, using the already validated, same-group candidates.
    pca = space.principal_components[positions]
    cluster = space.clusters[positions]
    cluster_similarity = (cluster[:, None] == cluster[None, :]).astype(float)
    pca_similarity = np.clip((pca @ pca.T + 1) / 2, 0, 1)
    families = np.array([codes.at[row[0]].split("-")[0] for row in rows])
    soc_similarity = (families[:, None] == families[None, :]).astype(float)
    embedding_similarity = soc_similarity
    if embeddings is not None:
        vectors = embeddings[codes.index.get_indexer([row[0] for row in rows])]
        embedding_similarity = .85 * np.clip((vectors @ vectors.T - .35) / .65, 0, 1) + .15 * soc_similarity
    similarity = {
        "pca": pca_similarity, "kmeans": cluster_similarity, "embedding_control": embedding_similarity,
        "hybrid": .50 * embedding_similarity + .25 * pca_similarity + .25 * cluster_similarity,
        "relevance_control": np.zeros_like(pca_similarity),
    }[method]
    for position in range(1, min(limit, len(rows))):
        if position == len(rows) - 1:
            break
        # Both the best remaining score and this original display slot
        # bound the acceptable relevance loss. Check raw score before bonus.
        floor = max(raw[remaining].max(), raw[position]) - RELEVANCE_WINDOW
        eligible = remaining & (raw >= floor)
        if not eligible.any():
            # The anchor may already occupy a role ahead of this slot's
            # relevance. Keep production order if the constraint is infeasible.
            return rows
        priority = relevance - weight * similarity[:, anchors].max(axis=1)
        best = int(np.argmax(np.where(eligible, priority, -np.inf)))
        anchors.append(best)
        remaining[best] = False
    return [rows[i] for i in anchors] + [row for i, row in enumerate(rows) if remaining[i]]
