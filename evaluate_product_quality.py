"""Offline comparison of the previous Stage 5 and evidence-gated Stage 5."""

import json
from dataclasses import asdict

import numpy as np
import pandas as pd

from career_decisions import CareerDecisionEngine
from career_matching import ASSET_DIR, CODE, CareerMatcher, load_aligned_embeddings
from career_readiness import PATHWAY, STARTING, load_training_context, recommend_by_readiness

TECH = ["Creative problem-solving", "Analyzing data", "Learning new technologies"]
TOPICS = ["Technology and games", "Business and entrepreneurship"]
MENTOR = {"Instructing": "I demonstrated a technique to a teammate during practice."}
SOCCER = {
    **MENTOR,
    "Judgment and Decision Making": "I chose how to respond when time was limited during competition.",
    "Time Management": "I planned how to balance training with school commitments.",
}
PROFILES = (
    ("A. Athlete only", MENTOR, ["Working with people"], [], {"completed": "High school diploma"}),
    ("B. Division I soccer, communications, no technical evidence", SOCCER, TECH, TOPICS,
     {"completed": "Bachelor’s degree", "field": "Communications", "in_progress": "Not currently enrolled"}),
    ("C. Athlete with programming projects",
     {**SOCCER, "Programming": "I wrote and tested a Python application that validated input records."},
     TECH, TOPICS, {"completed": "Bachelor’s degree", "field": "Computer science"}),
    ("D. Athlete with interpersonal strengths",
     {**MENTOR, "Coordination": "I scheduled practice and informed teammates of changes.",
      "Social Perceptiveness": "I noticed a teammate was confused and asked what they needed."},
     ["Working with people", "Organizing projects"], ["Community and education"], {"completed": "Some college"}),
    ("E. Athlete with no clear interests", MENTOR, [], [], {}),
    ("F. Athlete with minimal evidence", {}, [], [], {}),
)


def evaluation():
    careers = pd.read_csv(ASSET_DIR / "nextplay_careers_ml.csv")
    embeddings = load_aligned_embeddings(careers)
    matcher = CareerMatcher(careers, embeddings, job_zones=(2, 3, 4))
    training = load_training_context()
    engine = CareerDecisionEngine(matcher, training)
    records = []
    for persona, confirmed, interests, topics, education in PROFILES:
        before = recommend_by_readiness(matcher, confirmed, interests, topics, education, training=training)
        after = engine.recommend(confirmed, interests, topics, education)

        def summarize(buckets):
            rows = []
            indices = []
            for group, items in buckets.items():
                for index, _ in items:
                    check = engine.assess(index, confirmed, interests, topics, education)
                    decision = dict(items)[index]
                    indices.append(index)
                    rows.append({
                        "occupation": careers.at[index, "Title"], "group": group,
                        "passes_updated_group_gate": check.category == group,
                        "confirmed_connections": {skill: confirmed[skill] for skill in check.transfers},
                        "occupation_task_anchors": dict(check.bridge_tasks),
                        "interest_work": check.work, "interest_topics": check.topics,
                        "qualification_gaps": check.gaps, "education_alignment": check.education,
                        "typical_education": careers.at[index, "Typical Education"],
                        "typical_experience": careers.at[index, "Typical Experience"],
                        "preparation": check.preparation, "next_step": check.next_step,
                        "adjacent": getattr(decision, "adjacent", None),
                    })
            vectors = embeddings[indices]
            pairs = (vectors @ vectors.T)[np.triu_indices(len(indices), 1)]
            return {
                "recommendations": rows,
                "weak_by_updated_rules": sum(not row["passes_updated_group_gate"] for row in rows),
                "pathways_without_bridge": sum(row["group"] == PATHWAY and not row["confirmed_connections"] for row in rows),
                "starting_points_without_interest": sum(row["group"] == STARTING and not (row["interest_work"] or row["interest_topics"]) for row in rows),
                "soc_major_groups": int(careers.loc[indices, CODE].str[:2].nunique()),
                "mean_pairwise_cosine": round(float(pairs.mean()), 3) if len(pairs) else None,
            }

        records.append({
            "persona": persona, "confirmed_evidence": confirmed, "interests": interests,
            "topics": topics, "education": education, "previous": summarize(before),
            "updated": summarize(after),
        })
    return {"review": {
        "objective": "Counts are computed from local occupation records and rule outcomes.",
        "heuristic": "Weak flags use the updated gates and do not independently measure career quality.",
        "human_review": "No external athlete, counselor, or employer review was conducted.",
    }, "personas": records}


if __name__ == "__main__":
    print(json.dumps(evaluation(), indent=2, ensure_ascii=False))
