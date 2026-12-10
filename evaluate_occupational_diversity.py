"""Offline Stage 5 ablation through the final merge and visible card payload."""

import argparse
from itertools import combinations
import json
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

import career_reasoning as reasoning
from career_decisions import CareerDecisionEngine
from career_matching import ASSET_DIR, CODE, CareerMatcher, load_aligned_embeddings
from career_readiness import load_training_context
from components.career_discovery.payload import career_payload
from evaluate_career_repair import fixtures
from occupational_diversity import MODEL_DIR, RELEVANCE_WINDOW, OccupationSpace, rerank_visible

ML_METHODS = ("pca", "kmeans", "hybrid")
METHODS = ("relevance_control", "embedding_control", *ML_METHODS)
WEIGHTS = (.04, .08, .12)
THRESHOLDS = {
    "min_cluster_gain": .10, "min_soc_gain": 0.0, "min_attribute_cosine_reduction": .015,
    "max_embedding_cosine_increase": .015, "max_mean_relevance_loss": .01,
    "max_group_relevance_loss": .025, "min_action_or_confirmed_evidence_rate_delta": 0.0,
}


def synthetic(sport, actions, confirmed, interests, topics, field="", denied=()):
    return {
        "athlete_background": {"sports": [sport]}, "athletic_actions": actions, "confirmed": confirmed,
        "work_interests": interests, "outside_interests": topics, "explicit_denials": list(denied),
        "education": {"completed": "Bachelor’s degree", "field": field},
        "athletic_behaviors": [], "selected_athletic_actions": [], "academic_evidence": [], "other_experience": [],
        "self_reported_skills": [], "work_preferences": {},
    }


def profile_splits():
    original = fixtures()
    development = {
        "A_existing": original["A"], "B_existing": original["B"],
        "swimming_dev": synthetic("Swimming", [
            "I analyzed stroke data and tracked performance results across practices.",
            "I tested changes to our methods and compared strategies for each relay leg.",
        ], {"Monitoring": "I monitored split times and tracked performance results."},
            ["Analyzing data", "Creative problem-solving"], ["Business and entrepreneurship"], "Economics"),
        "basketball_dev": synthetic("Basketball", [
            "I coordinated schedules for team meetings and organized responsibilities for the clinic.",
            "I instructed new players in practice methods and communicated plans to volunteers.",
        ], {"Coordination": "I organized tasks and scheduling for the volunteers."},
            ["Organizing projects", "Working with people"], ["Community and education"]),
    }
    heldout = {
        "C_existing": original["C"], "D_existing_empty": original["D"],
        "rowing": synthetic("Rowing", [
            "I interpreted patterns in timing data to compare our pace during the race.",
            "I evaluated alternatives for our warm-up and monitored results across three races.",
        ], {"Critical Thinking": "I assessed alternative strategies for our crew."},
            ["Analyzing data", "Organizing projects"], ["Business and entrepreneurship"], "Communications"),
        "volleyball": synthetic("Volleyball", [
            "I taught recruits different techniques and listened to their concerns after practice.",
            "I organized schedules for youth camps and shared plans with parents.",
        ], {"Instructing": "I demonstrated serving techniques to beginners."},
            ["Working with people", "Organizing projects"], ["Community and education"], "Education"),
        "track": synthetic("Track and field", [
            "I designed practice plans, tested changes to training methods, and measured performance results.",
            "I prepared charts to report findings about training changes to our coach.",
        ], {"Science": "I compared results from timed training trials."},
            ["Analyzing data", "Learning new technologies"], ["Science and nature"], "Biology"),
        "tennis": synthetic("Tennis", [
            "I compared patterns in match data, changed our practice strategies, and tracked progress.",
            "I scheduled equipment and meetings, assigning responsibilities for a weekend fundraiser.",
        ], {"Judgment and Decision Making": "I compared alternatives before choosing our schedule."},
            ["Analyzing data", "Organizing projects"], ["Arts and media"], "English", ["Programming"]),
        "wheelchair_basketball": synthetic("Wheelchair basketball", [
            "I explained feedback to newer players and helped them test adjustments to their practice methods.",
            "I organized schedules for community demonstrations and listened to participants' needs.",
        ], {"Instructing": "I demonstrated methods for controlling the chair to beginners."},
            ["Working with people", "Building things"], ["Health and wellness"], "Public health"),
        "gymnastics_interest_only": synthetic("Gymnastics", [], {}, ["Creative problem-solving", "Analyzing data"],
                                              ["Arts and media"], "Design"),
        "hockey": synthetic("Ice hockey", [
            "I inspected equipment, recorded recurring defects, and tested corrections before practice.",
            "I organized equipment and assigned responsibilities for setup at away games.",
        ], {"Operations Monitoring": "I watched equipment readings and flagged problems."},
            ["Building things", "Organizing projects"], ["Technology and games"], "Industrial technology"),
        "cross_country": synthetic("Cross country", [
            "I evaluated measurement data from our training logs and reported trends at weekly meetings.",
            "I created training schedules and compared which procedures helped our new runners finish.",
        ], {"Time Management": "I scheduled practice and school around travel."},
            ["Analyzing data", "Working with people"], ["Health and wellness"], "Psychology"),
    }
    return development, heldout


def replay_response(payload, by_group, codes):
    """Produce a fixed synthetic hypothesis replay from QA anchors, before testing any variant."""
    hypotheses = [{"occupation_id": "invalid", "title": "Invalid occupation", "signal_id": "0", "task_id": 0}]
    for group in by_group.values():
        for index, decision in group[1:4]:
            code = codes.at[index]
            for quote, task, _ in decision.action_tasks:
                signal = next((key for key, value in payload["signals"].items()
                               if quote == value["text"] and not value["kind"].endswith("interest")), None)
                if signal is None:
                    continue
                available = payload["task_choices"].get(code, [])
                choice = {"task_id": available.index(task)} if task in available else {
                    "task_query": " ".join(task.split()[:15]),
                }
                hypotheses.append({"occupation_id": code, "title": dict(payload["catalog"])[code],
                                   "signal_id": signal, **choice})
                break
    return {"hypotheses": hypotheses[:10]}


def production_pools(engine, profiles):
    codes = engine.matcher.careers[CODE]
    scenarios = {}
    for name, profile in profiles.items():
        args = (profile["confirmed"], profile["work_interests"], profile["outside_interests"], profile["education"])
        baseline = engine.recommend(*args, profile=profile, limit=4)
        empty = reasoning.merge_recommendations(baseline, {}, set(), codes)
        scenarios[f"{name}/offline"] = (empty, set(), 0, profile)
        with patch.object(reasoning, "reason_about_careers", side_effect=lambda payload: replay_response(
            payload, baseline, codes
        )):
            grounded = reasoning.propose_careers(engine, profile)
        # Hide a different candidate from the replay's anchor when possible.
        hidden = next(({rows[-1][0]} for rows in baseline.values() if len(rows) >= 3), set())
        assessments = {}
        fallback = engine.recommend(*args, profile=profile, limit=4, excluded=hidden,
                                    additional_indices=[index for index, *_ in grounded], assessments=assessments)
        approved = reasoning.evaluate_hypotheses(engine, grounded, assessments)
        merged = reasoning.merge_recommendations(fallback, approved, hidden, codes)
        scenarios[f"{name}/fixed_replay"] = (merged, hidden, sum(map(len, approved.values())), profile)
    return scenarios


def mean_or_none(values):
    values = list(values)
    return float(np.mean(values)) if values else None


def evaluate_method(scenarios, engine, space, method, weight=0, *, include_cards=False):
    matcher = engine.matcher
    careers = matcher.careers
    totals = {}
    outputs = {}
    for name, (merged, hidden, approved_count, profile) in scenarios.items():
        groups = {}
        for group, rows in merged.items():
            updated = rerank_visible(rows, careers[CODE], space, method=method, weight=weight,
                                     embeddings=matcher.embeddings) if method != "production" else rows
            visible = updated[:3]
            if not visible:
                continue
            if sorted(row[0] for row in rows) != sorted(row[0] for row in updated) or len(visible) != min(3, len(rows)):
                raise AssertionError("Reranking changed the validated candidate set or display count.")
            if updated[0] is not rows[0] or not all(any(row is original for original in rows) for row in updated):
                raise AssertionError("Reranking changed the first card or its evidence and readiness data.")
            indices = [row[0] for row in visible]
            zones = careers.loc[indices, "Job Zone"]
            if hidden.intersection(indices) or not zones.isin((2, 3, 4)).all():
                raise AssertionError("Dismissed or ineligible occupation displayed.")
            codes = careers.loc[indices, CODE].tolist()
            positions = [space.positions[code] for code in codes]
            attr = space.attributes[positions]
            vectors = matcher.embeddings[careers.index.get_indexer(indices)]
            if not all(d.category == group and (d.work or d.topics or d.transfers or d.action_tasks)
                       and (connection is None or connection[1] in str(careers.at[index, "Core Tasks"]))
                       for index, d, connection in visible):
                raise AssertionError("A card lost its readiness or grounding requirements.")
            pairs = list(combinations(range(len(positions)), 2))
            metrics = {
                "cluster_coverage": int(len(set(space.clusters[positions]))),
                "soc_coverage": int(len({code.split("-")[0] for code in codes})),
                "attribute_cosine": mean_or_none(attr[i] @ attr[j] for i, j in pairs),
                "embedding_cosine": mean_or_none(vectors[i] @ vectors[j] for i, j in pairs),
                "mean_relevance": mean_or_none(decision.relevance for _, decision, _ in visible),
                "action_or_confirmed_evidence_rate": mean_or_none(
                    bool(decision.action_tasks or decision.transfers) for _, decision, _ in visible
                ),
                "agent_cards": sum(connection is not None for _, _, connection in visible),
            }
            totals[f"{name}/{group}"] = metrics
            if include_cards:
                cards = []
                for row, code, position in zip(visible, codes, positions):
                    index, decision, _ = row
                    payload = career_payload(group, row, careers.loc[index], profile, {})
                    cards.append({
                        "code": code, "title": careers.at[index, "Title"],
                        "cluster": int(space.clusters[position]), "relevance": decision.relevance,
                        "evidence": payload["evidence"], "transfers": list(decision.transfers),
                        "education": decision.education, "preparation": list(decision.preparation),
                        "gaps": list(decision.gaps), "validated_agent_pick": row[2] is not None,
                    })
                groups[group] = {"metrics": metrics, "cards": cards}
        if include_cards:
            outputs[name] = {"groups": groups, "approved_replay_hypotheses": approved_count,
                             "dismissed_codes": careers.loc[sorted(hidden), CODE].tolist()}
    summary = {key: mean_or_none(row[key] for row in totals.values() if row[key] is not None)
               for key in next(iter(totals.values()))}
    return {"summary": summary, "by_group": totals, "outputs": outputs}


def compare(baseline, candidate):
    current, new = baseline["summary"], candidate["summary"]
    delta = {key: new[key] - current[key] for key in current}
    worst = max(baseline["by_group"][key]["mean_relevance"] - value["mean_relevance"]
                for key, value in candidate["by_group"].items())
    t = THRESHOLDS
    checks = {
        "cluster_gain": delta["cluster_coverage"] >= t["min_cluster_gain"],
        "soc_gain": delta["soc_coverage"] >= t["min_soc_gain"] - 1e-12,
        "attribute_diversity": -delta["attribute_cosine"] >= t["min_attribute_cosine_reduction"],
        "embedding_diversity": delta["embedding_cosine"] <= t["max_embedding_cosine_increase"],
        "mean_relevance": -delta["mean_relevance"] <= t["max_mean_relevance_loss"],
        "worst_group_relevance": worst <= t["max_group_relevance_loss"],
        "action_or_confirmed_evidence": (
            delta["action_or_confirmed_evidence_rate"] >= t["min_action_or_confirmed_evidence_rate_delta"] - 1e-12
        ),
    }
    return {"deltas": delta, "worst_group_relevance_loss": worst, "checks": checks, "passed": all(checks.values())}


def selection_key(result):
    delta = result["comparison"]["deltas"]
    return (result["comparison"]["passed"], -delta["attribute_cosine"], delta["cluster_coverage"],
            delta["mean_relevance"], -result["weight"])


def visible_changes(before, after):
    changed_order, changed_members = 0, 0
    for case, scenario in before["outputs"].items():
        for group, info in scenario["groups"].items():
            old = [card["code"] for card in info["cards"]]
            new = [card["code"] for card in after["outputs"][case]["groups"][group]["cards"]]
            changed_order += old != new
            changed_members += set(old) != set(new)
    return {"ordered_lists_changed": changed_order, "membership_changed": changed_members}


def evaluate(directory):
    careers = pd.read_csv(ASSET_DIR / "nextplay_careers_ml.csv")
    space = OccupationSpace.load(careers, directory)
    engine = CareerDecisionEngine(
        CareerMatcher(careers, load_aligned_embeddings(careers), job_zones=(2, 3, 4)), load_training_context(),
    )
    development, heldout = profile_splits()
    dev = production_pools(engine, development)
    dev_baseline = evaluate_method(dev, engine, space, "production")
    sweep = {}
    frozen = {}
    for method in METHODS:
        sweep[method] = []
        for weight in (WEIGHTS[:1] if method == "relevance_control" else WEIGHTS):
            result = evaluate_method(dev, engine, space, method, weight)
            sweep[method].append({"weight": weight, "summary": result["summary"],
                                  "comparison": compare(dev_baseline, result)})
        frozen[method] = max(sweep[method], key=selection_key)
    chosen = max(ML_METHODS, key=lambda method: selection_key(frozen[method]))
    test = production_pools(engine, heldout)
    results = {"production": evaluate_method(test, engine, space, "production", include_cards=True)}
    for method, config in frozen.items():
        result = evaluate_method(test, engine, space, method, config["weight"], include_cards=True)
        result["comparison"] = compare(results["production"], result)
        result["visible_changes_vs_production"] = visible_changes(results["production"], result)
        result["visible_changes_vs_relevance_control"] = visible_changes(
            results.get("relevance_control", result), result,
        )
        results[method] = result
    passed = frozen[chosen]["comparison"]["passed"] and results[chosen]["comparison"]["passed"]
    return {
        "model_metadata": str(directory.relative_to(ASSET_DIR) if directory.is_relative_to(ASSET_DIR) else directory),
        "thresholds": THRESHOLDS, "relevance_window": RELEVANCE_WINDOW,
        "development_profiles": list(development), "heldout_profiles": list(heldout),
        "development_production_summary": dev_baseline["summary"],
        "development_sweep": sweep, "frozen_weights": {method: row["weight"] for method, row in frozen.items()},
        "selected_ml_method": chosen, "selection_passed_development": frozen[chosen]["comparison"]["passed"],
        "supports_integration": passed,
        "heldout": results,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, default=MODEL_DIR)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.model.resolve()), indent=2, ensure_ascii=False))
