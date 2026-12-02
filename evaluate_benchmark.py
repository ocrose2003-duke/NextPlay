import pandas as pd

v1 = pd.read_csv("benchmark_v1_results.csv")
v2 = pd.read_csv("benchmark_v2_results.csv")

print(f"V1: {len(v1)} test cases")
print(f"V2: {len(v2)} test cases")

comparison = v1.merge(v2, on="id", suffixes=("_v1", "_v2"))
print(f"Matched cases: {len(comparison)}")

rows = []

for _, case in comparison.iterrows():
    for version in ["v1", "v2"]:
        skills = str(case[f"extracted_skills_{version}"]).split(";")
        for skill in skills:
            if skill and skill != "nan":
                rows.append({
                    "id": case["id"],
                    "version": version,
                    "experience": case["experience_v1"],
                    "extracted_skill": skill,
                    "grounding_score": ""
                })

evaluation = pd.DataFrame(rows)
evaluation.to_csv("benchmark_grounding_review.csv", index=False)

print(f"Created {len(evaluation)} skill evaluations.")
print("Saved to benchmark_grounding_review.csv")

scored = pd.read_csv("benchmark_grounding_scored.csv")

summary = scored.groupby("version")["grounding_score"].agg(["mean", "count"])
summary["grounding_percent"] = summary["mean"] / 2 * 100

print("\nEvidence Grounding Results:")
print(summary)