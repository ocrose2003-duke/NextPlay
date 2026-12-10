"""Measure preservation of occupational neighbors under the fitted PCA projection."""

import json

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from career_exploration import CareerExploration, NEIGHBOR_COUNT
from career_matching import ASSET_DIR, CODE

EXAMPLES = {
    "market_research": "13-1161.00",
    "software": "15-1252.00",
    "graphic_design": "27-1024.00",
    "nursing": "29-1141.00",
    "carpentry": "47-2031.00",
    "solar_installation": "47-2231.00",
    "special_education": "25-2058.00",
    "geoscience": "19-2042.00",
}


def evaluate():
    careers = pd.read_csv(ASSET_DIR / "nextplay_careers_ml.csv")
    explorer = CareerExploration.load(careers)
    catalog = careers.set_index(CODE)
    codes = explorer.codes[explorer.eligible]
    attr = explorer.spaces["standardized"]
    records = {}
    examples = {}
    with threadpool_limits(limits=1):
        for code in codes:
            position = explorer.positions[code]
            lists = {name: explorer.neighbors(code, representation=name) for name in explorer.spaces}
            pca, raw = ([item.code for item in lists[name]] for name in ("pca", "standardized"))
            # Cosine for both lists is scored in the reference space.
            reference = attr @ attr[position]
            measurements = {
                "shared_count": len(set(pca) & set(raw)),
                "pca_count": len(pca), "standardized_count": len(raw),
                "same_first_neighbor": bool(pca and raw and pca[0] == raw[0]),
                "pca_mean_reference_cosine": float(np.mean([reference[explorer.positions[item]] for item in pca]))
                if pca else None,
                "standardized_mean_reference_cosine": float(np.mean([reference[explorer.positions[item]] for item in raw]))
                if raw else None,
            }
            records[code] = measurements
            if code not in EXAMPLES.values():
                continue
            examples[code] = {
                "title": catalog.at[code, "Title"], **measurements,
                **{name: [{
                    "code": item.code, "title": catalog.at[item.code, "Title"],
                    "reference_cosine": float(reference[explorer.positions[item.code]]),
                    "shared_attributes": [{"feature": feature.column, "anchor_rating": feature.anchor_rating,
                                           "neighbor_rating": feature.neighbor_rating}
                                          for feature in item.attributes],
                } for item in items] for name, items in lists.items()},
            }
    diagnostics = pd.DataFrame.from_dict(records, orient="index")
    counts = diagnostics["shared_count"].value_counts().sort_index()
    return {
        "method": "Cosine in the fitted PCA and standardized rating spaces with identical product filters.",
        "eligible_occupations": len(codes), "features": attr.shape[1],
        "pca_dimensions": explorer.spaces["pca"].shape[1], "target_list_size": NEIGHBOR_COUNT,
        "coverage": {name: int((diagnostics[f"{name}_count"] == NEIGHBOR_COUNT).sum())
                     for name in ("pca", "standardized")},
        "mean_neighbor_overlap": float((diagnostics["shared_count"] /
                                        diagnostics["standardized_count"].replace(0, np.nan)).mean()),
        "same_first_neighbor_rate": float(diagnostics["same_first_neighbor"].mean()),
        "shared_count_histogram": {int(count): int(frequency) for count, frequency in counts.items()},
        "mean_reference_cosine": {name: float(diagnostics[f"{name}_mean_reference_cosine"].mean())
                                  for name in ("pca", "standardized")},
        "examples": {label: examples[code] for label, code in EXAMPLES.items()},
    }


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2, ensure_ascii=False))
