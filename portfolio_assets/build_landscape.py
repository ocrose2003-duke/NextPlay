"""Export public catalog coordinates and fitted neighbors for the portfolio.

From the repository root: python3 -B portfolio_assets/build_landscape.py
Uses the existing fitted estimators and does not fit or modify them.
"""

import json
from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from career_exploration import CareerExploration
from occupational_diversity import load_fitted_occupation_model


def export():
    careers = pd.read_csv(ROOT / "nextplay_careers_ml.csv")
    ratings, fitted = load_fitted_occupation_model(careers)
    scaled = fitted["scaler"].transform(ratings)
    coords = fitted["pca"].transform(scaled)
    exploration = CareerExploration(careers, ratings, scaled, coords)
    by_code = careers.set_index("O*NET-SOC Code")["Title"]
    return {
        "roles": [
            {"code": code, "title": by_code[code], "x": round(float(x), 5), "y": round(float(y), 5)}
            for code, (x, y) in zip(ratings.index, coords[:, :2])
        ],
        "neighbors": {
            code: [
                {"code": neighbor.code, "attributes": [attribute.name for attribute in neighbor.attributes]}
                for neighbor in exploration.neighbors(code)
            ]
            for code, eligible in zip(exploration.codes, exploration.eligible) if eligible
        },
    }


if __name__ == "__main__":
    destination = Path(__file__).with_name("landscape.json")
    destination.write_text(json.dumps(export(), ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
