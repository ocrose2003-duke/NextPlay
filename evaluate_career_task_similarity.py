"""Evaluate the frozen task-similarity model on held-out profile examples."""

import argparse
from dataclasses import asdict
import json
from pathlib import Path

import numpy as np

from career_task_similarity import MODEL_DIR, CareerTaskSimilarity
from evaluate_career_repair import fixtures

METHODS = ("tfidf", "lsa")


def evaluation_cases():
    return {
        **{f"stage_five_{name}": profile for name, profile in fixtures().items()},
        "swimmer": {
            "athlete_background": {"sports": ["Swimming"]},
            "athletic_actions": [
                "I recorded lap times and stroke counts, compared the measurements across sessions, "
                "and reported the trend to my coach.",
            ],
        },
        "swimmer_paraphrase": {
            "athlete_background": {"sports": ["Swimming"]},
            "athletic_actions": [
                "I tracked split times and strokes over several workouts, then explained "
                "which patterns were changing to our coach.",
            ],
        },
        "volleyball": {
            "athlete_background": {"sports": ["Volleyball"]},
            "athletic_actions": [
                "I demonstrated serve mechanics to first-year players, watched them practice "
                "and gave individual feedback on their technique.",
            ],
        },
        "volleyball_paraphrase": {
            "athlete_background": {"sports": ["Volleyball"]},
            "athletic_actions": [
                "I showed novices how to serve, observed their drills, "
                "and suggested specific adjustments to their form.",
            ],
        },
        "minimal": {"athletic_actions": ["I played on a team."]},
        "out_of_vocabulary": {"athletic_actions": ["Zqxv qvzzx jxqxv."]},
        "unrelated_in_vocabulary": {
            "athletic_actions": ["The printed instructions explain how to change the color of the display."],
        },
    }


def evaluate(model_directory):
    model = CareerTaskSimilarity.load(model_directory)
    metadata = json.loads((model_directory / "metadata.json").read_text(encoding="utf-8"))
    cases = {}
    for name, profile in evaluation_cases().items():
        results = {}
        for method in METHODS:
            result = model.score(profile.get("athletic_actions", ()), profile.get("confirmed"), method=method)
            scores = np.zeros(len(model.occupations))
            scores[:len(result.occupations)] = [match.score for match in result.occupations]
            top = []
            for match in result.occupations[:5]:
                row = asdict(match)
                row["contributing_task_count"] = len(match.contributions)
                row["contributions"] = row["contributions"][:3]
                top.append(row)
            results[method] = {
                "scorable_evidence": result.scorable_evidence,
                "ignored_evidence": result.ignored_evidence,
                "positive_occupations": len(result.occupations),
                "scores_including_zero": dict(zip(
                    ("min", "p25", "median", "p75", "p95", "max"),
                    np.quantile(scores, (0, .25, .5, .75, .95, 1)).tolist(),
                )),
                "top_five": top,
            }
        cases[name] = {"sports": profile.get("athlete_background", {}).get("sports", []), **results}

    paraphrases = {}
    for original, alternate in (("swimmer", "swimmer_paraphrase"), ("volleyball", "volleyball_paraphrase")):
        paraphrases[original] = {}
        for method in METHODS:
            first, second = (
                {row["code"] for row in cases[name][method]["top_five"]} for name in (original, alternate)
            )
            paraphrases[original][method] = len(first & second)
    return {
        "artifact_version": metadata["artifact_version"],
        "artifact_sha256": metadata["artifact_sha256"],
        "selected_components": metadata["selected_components"],
        "explained_variance_ratio_sum": sum(metadata["explained_variance_ratio"]),
        "interpretation": (
            "Held-out qualitative examples and score diagnostics only. No independent career relevance "
            "or readiness judgments. Score scales differ by method. Top results list up to three contributions."
        ),
        "shared_top_five_occupations_for_paraphrases": paraphrases,
        "cases": cases,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, default=MODEL_DIR)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.model), indent=2, ensure_ascii=False))
