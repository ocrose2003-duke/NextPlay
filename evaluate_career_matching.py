"""Reproduce the offline comparison with synthetic profiles and local data."""

import json

import numpy as np

from career_interests import INTEREST_TERMS, OUTSIDE_INTERESTS
from career_matching import CODE, CareerMatcher, load_aligned_embeddings
from careers import load_career_index, match_careers

PROFILES = [
    ("College soccer, technology interests", {
        "Judgment and Decision Making": "I chose how to respond when time was limited during competition.",
        "Time Management": "I planned how to balance training with school commitments.",
    }, "I changed our approach after noticing what an opponent was doing. I set a training goal and tracked my own progress.",
     ["Creative problem-solving", "Analyzing data", "Learning new technologies"], ["Technology and games", "Business and entrepreneurship"]),
    ("Athlete, no stated interests", {
        "Instructing": "I demonstrated a technique to a teammate during practice.",
        "Coordination": "I arranged practice times with my teammates.",
    }, "", [], []),
    ("Limited work, interpersonal interests", {
        "Social Perceptiveness": "I noticed newer teammates were confused by the drill and checked in with them.",
        "Instructing": "I showed new volunteers how to register participants.",
    }, "", ["Working with people"], ["Community and education"]),
    ("Athlete, creative interests", {
        "Complex Problem Solving": "I compared several training changes and tested which addressed the repeated issue.",
    }, "", ["Creative problem-solving", "Building things"], ["Arts and media"]),
    ("Different interests and demonstrated skills", {
        "Operations Monitoring": "I watched the timing display and flagged equipment readings outside the expected range.",
    }, "", ["Working with people"], ["Arts and media"]),
    ("Vague responses and minimal evidence", {}, "I played sports and was on a team.", [], []),
]


def comparison():
    careers, vectorizer, matrix = load_career_index()
    embeddings = load_aligned_embeddings(careers)
    matcher = CareerMatcher(careers, embeddings)
    rows = []
    for name, evidence, extra, activities, topics in PROFILES:
        baseline_text = " ".join([
            *evidence.values(), extra,
            *(INTEREST_TERMS[key] for key in activities),
            *(OUTSIDE_INTERESTS[key] for key in topics),
        ])
        baseline_skills = [f"Skill: {skill}" for skill in evidence if f"Skill: {skill}" in careers]
        baseline = match_careers(baseline_text, baseline_skills, careers, vectorizer, matrix, limit=None)
        if not baseline_skills:
            comparison_vector = vectorizer.transform([baseline_text])
            baseline = baseline[(matrix[baseline.index] @ comparison_vector.T).toarray().ravel() > 0]
        new = matcher.recommend(evidence, activities, topics)
        scores = matcher.score(evidence, activities, topics)

        def report(indices):
            selected = careers.loc[indices]
            similarity = embeddings[indices] @ embeddings[indices].T
            upper = similarity[np.triu_indices(len(indices), 1)]
            mean = lambda metric: (
                round(float(scores.reindex(indices)[metric].fillna(0).mean()), 3)
                if metric in scores.columns and len(indices) else None
            )
            return {
                "titles": selected["Title"].tolist(),
                "soc_codes": selected[CODE].tolist(),
                "soc_major_group_count": int(selected[CODE].str[:2].nunique()),
                "mean_pairwise_embedding_cosine": round(float(upper.mean()), 3) if len(upper) else None,
                "mean_skill_demand_percentile": mean("skills"),
                "mean_configured_interest_signal": mean("interests"),
            }

        rows.append({
            "persona": name, "confirmed_evidence": evidence, "additional_reported_text": extra,
            "work_interests": activities, "outside_interests": topics,
            "baseline": report(baseline.head(5).index.to_numpy()),
            "relevance_only": report(scores.head(5).index.to_numpy()),
            "improved": report(new.index.to_numpy()),
            "improved_explanations": [
                {"title": careers.at[index, "Title"], **matcher.explain(index, evidence, activities, topics)}
                for index in new.index
            ],
        })
    return {"embedding_audit": {"lookup_rows": 1016, "matched_ranking_rows": len(embeddings),
                                "vector_dimensions": embeddings.shape[1]},
            "metrics_note": "Skill and interest scores are implementation diagnostics, not user fit or independent quality ratings.",
            "profiles": rows}


if __name__ == "__main__":
    print(json.dumps(comparison(), indent=2, ensure_ascii=False))
