"""Fit StandardScaler, PCA and K-Means on the local O*NET ratings catalog."""

import argparse
import csv
import hashlib
import io
from itertools import combinations
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import scipy
import sklearn
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from career_matching import ASSET_DIR, CODE
from occupational_diversity import ARTIFACT_VERSION, MODEL_DIR, feature_digest, occupational_features

DIMENSIONS = (4, 8, 12, 16, 24, 32, 48, 64, 96, 128)
CLUSTER_COUNTS = (4, 6, 8, 10, 12, 16)
SEEDS = (42, 43, 44, 45, 46)
N_INIT = 20
VARIANCE_TARGET = .85
MIN_CLUSTER_SHARE = .03
MIN_MEAN_ARI = .70


def feature_diagnostics(values):
    stats = values.describe().T.join(values.skew().rename("skew"))
    stats["missing"] = values.isna().sum()
    corr = values.corr().to_numpy()
    left, right = np.triu_indices(len(values.columns), 1)
    pairs = sorted(zip(left, right, corr[left, right]), key=lambda pair: -abs(pair[2]))
    return {
        "summary": stats.to_dict("index"),
        "absolute_correlation_at_least_0_8": sum(bool(abs(r) >= .8) for _, _, r in pairs),
        "total_feature_pairs": len(pairs),
        "strongest_correlations": [
            {"left": values.columns[i], "right": values.columns[j], "pearson_r": float(r)}
            for i, j, r in pairs[:15]
        ],
    }


def describe_clusters(values, scaled, projected, kmeans, titles):
    clusters = []
    for cluster in range(kmeans.n_clusters):
        members = np.flatnonzero(kmeans.labels_ == cluster)
        means = scaled[members].mean(axis=0)
        strongest = np.argsort(-np.abs(means), kind="stable")[:6]
        raw_means = values.iloc[members].mean().to_numpy()
        distance = np.linalg.norm(projected[members] - kmeans.cluster_centers_[cluster], axis=1)
        representatives = members[np.argsort(distance, kind="stable")[:4]]
        clusters.append({
            "cluster": cluster, "size": len(members),
            "distinguishing_attributes": [
                {"feature": values.columns[i], "mean_rating": float(raw_means[i]),
                 "mean_standardized_difference": float(means[i])} for i in strongest
            ],
            "representatives": [
                {"code": values.index[i], "title": titles.at[values.index[i]]}
                for i in representatives
            ],
        })
    return clusters


def train(dataset, output):
    source = dataset.read_bytes()
    careers = pd.read_csv(io.BytesIO(source))
    values = occupational_features(careers)
    titles = careers.set_index(CODE)["Title"]
    scaler = StandardScaler()
    scaled = scaler.fit_transform(values)
    with threadpool_limits(limits=1):
        full_pca = PCA(svd_solver="full").fit(scaled)
        cumulative = full_pca.explained_variance_ratio_.cumsum()
        variance_sweep = [{"components": n, "cumulative_variance": float(cumulative[n - 1])} for n in DIMENSIONS]
        dimensions = next(row["components"] for row in variance_sweep if row["cumulative_variance"] >= VARIANCE_TARGET)
        pca = PCA(n_components=dimensions, svd_solver="full").fit(scaled)
        projected = pca.transform(scaled)
        candidates = []
        for count in CLUSTER_COUNTS:
            fitted = [KMeans(n_clusters=count, n_init=N_INIT, random_state=seed).fit(projected) for seed in SEEDS]
            ari = [adjusted_rand_score(a.labels_, b.labels_) for a, b in combinations(fitted, 2)]
            model = fitted[0]
            contrasts = [np.max(np.abs(scaled[model.labels_ == label].mean(axis=0))) for label in range(count)]
            sizes = np.bincount(model.labels_, minlength=count)
            smallest_share = min(np.bincount(item.labels_, minlength=count).min() for item in fitted) / len(values)
            candidates.append((model, {
                "clusters": count, "silhouette": float(silhouette_score(projected, model.labels_)),
                "inertia": float(model.inertia_), "sizes": sizes.tolist(),
                "mean_pairwise_ari": float(np.mean(ari)), "min_pairwise_ari": float(min(ari)),
                "mean_strongest_attribute_contrast": float(np.mean(contrasts)),
                "min_cluster_share_across_seeds": float(smallest_share),
                "eligible_for_selection": bool(smallest_share >= MIN_CLUSTER_SHARE and np.mean(ari) >= MIN_MEAN_ARI),
            }))
    eligible = [(model, row) for model, row in candidates if row["eligible_for_selection"]]
    if not eligible:
        raise ValueError("No clustering configuration met the stability and cluster size criteria.")
    kmeans, selected = max(eligible, key=lambda item: (item[1]["silhouette"], -item[1]["clusters"]))
    output.mkdir(parents=True, exist_ok=True)
    path = output / "model.joblib"
    joblib.dump({"scaler": scaler, "pca": pca, "kmeans": kmeans}, path, compress=3)
    with (output / "occupation_clusters.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow([CODE, "Title", "Cluster v1", "PC1", "PC2"])
        for i, code in enumerate(values.index):
            writer.writerow([code, titles.at[code], int(kmeans.labels_[i]), *projected[i, :2]])
    metadata = {
        "artifact_version": ARTIFACT_VERSION,
        "artifact_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "dataset": {"filename": dataset.name, "sha256": hashlib.sha256(source).hexdigest(),
                    "provenance": "NextPlay local O*NET-derived occupation ratings; source release unverified.",
                    "occupations": len(values)},
        "feature_sha256": feature_digest(values),
        "feature_columns": values.columns.tolist(),
        "scikit_learn": sklearn.__version__,
        "versions": {"numpy": np.__version__, "scipy": scipy.__version__, "pandas": pd.__version__,
                     "joblib": joblib.__version__},
        "preprocessing": {"scaler": "StandardScaler", "pca_solver": "full", "whiten": False,
                          "missing_values": "reject", "kmeans_space": "unwhitened PCA scores"},
        "feature_diagnostics": feature_diagnostics(values),
        "pca": {"selected_components": dimensions, "variance_target": VARIANCE_TARGET,
                "explained_variance_ratios": full_pca.explained_variance_ratio_.tolist(),
                "sweep": variance_sweep},
        "kmeans": {"selected_clusters": kmeans.n_clusters, "seeds": SEEDS, "n_init": N_INIT,
                   "algorithm": kmeans.algorithm, "min_cluster_share": MIN_CLUSTER_SHARE,
                   "min_mean_ari": MIN_MEAN_ARI,
                   "selection": "Highest silhouette among candidates meeting size and stability minima",
                   "sweep": [row for _, row in candidates], "selected": selected},
        "cluster_profiles": describe_clusters(values, scaled, projected, kmeans, titles),
    }
    (output / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return metadata


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=ASSET_DIR / "nextplay_careers_ml.csv")
    parser.add_argument("--output", type=Path, default=MODEL_DIR)
    args = parser.parse_args()
    result = train(args.dataset, args.output)
    print(json.dumps({"pca": result["pca"]["selected_components"], "kmeans": result["kmeans"]["selected"]}, indent=2))
