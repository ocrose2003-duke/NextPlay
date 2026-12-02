"""Compare the previous fit ranker and the readiness-grouped presentation offline."""

import json
from dataclasses import asdict

import pandas as pd

from career_matching import ASSET_DIR, CareerMatcher, load_aligned_embeddings
from career_readiness import assess_readiness, load_training_context, recommend_by_readiness

TECH = ["Analyzing data", "Learning new technologies"]
PEOPLE = ["Working with people", "Organizing projects"]
PROFILES = (
    ("Division I athlete, technology interest",
     {"Judgment and Decision Making": "I decided how to respond when time was limited."},
     TECH, ["Technology and games"], {"completed": "High school diploma", "in_progress": "Bachelor’s degree"}),
    ("Computer science student with projects",
     {"Programming": "I wrote and tested a Python program that validated input records.",
      "Judgment and Decision Making": "I decided how to respond when time was limited."},
     TECH, ["Technology and games"], {"completed": "High school diploma", "in_progress": "Bachelor’s degree", "field": "Computer science"}),
    ("Communications major, limited work",
     {"Speaking": "I presented our research and answered classmates’ questions.",
      "Instructing": "I demonstrated a technique to a teammate during practice."},
     PEOPLE, ["Community and education"], {"completed": "Bachelor’s degree", "field": "Communications"}),
    ("High school graduate, no college",
     {"Instructing": "I demonstrated a technique to a teammate during practice.",
      "Coordination": "I scheduled practice and told teammates when to attend."},
     PEOPLE, [], {"completed": "High school diploma"}),
    ("Experienced professional and graduate",
     {"Management of Personnel Resources": "I hired and supervised staff for the service team.",
      "Coordination": "I coordinated assignments across work teams.",
      "Judgment and Decision Making": "I decided which staffing plan met our service needs."},
     PEOPLE, ["Business and entrepreneurship"], {"completed": "Master’s degree", "field": "Business administration"}),
)


def comparison():
    careers = pd.read_csv(ASSET_DIR / "nextplay_careers_ml.csv")
    embeddings = load_aligned_embeddings(careers)
    previous = CareerMatcher(careers, embeddings)
    expanded = CareerMatcher(careers, embeddings, job_zones=(2, 3, 4))
    training = load_training_context()
    software = careers[careers["Title"] == "Software Developers"].iloc[0]
    results = []
    for persona, evidence, interests, topics, education in PROFILES:
        baseline = previous.recommend(evidence, interests, topics)
        groups = recommend_by_readiness(expanded, evidence, interests, topics, education, training=training)
        results.append({
            "persona": persona, "education": education, "confirmed_skill_evidence": evidence,
            "work_interests": interests, "outside_interests": topics,
            "previous_recommendations": careers.loc[baseline.index, "Title"].tolist(),
            "updated_recommendations": {
                group: [{"title": careers.at[index, "Title"], "job_zone": int(careers.at[index, "Job Zone"]),
                         **asdict(readiness)}
                        for index, readiness in entries]
                for group, entries in groups.items()
            },
            "software_developer_check": asdict(assess_readiness(
                software, evidence, education, expanded.skills,
                training_category=training.get(software["O*NET-SOC Code"]),
            )),
        })
    return results


if __name__ == "__main__":
    print(json.dumps(comparison(), indent=2, ensure_ascii=False))
