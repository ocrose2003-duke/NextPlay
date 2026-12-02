import pandas as pd

benchmark = pd.read_csv("benchmark_cases.csv")

print(f"Loaded {len(benchmark)} benchmark cases.")
print(benchmark["category"].value_counts())

from agent import extract_transferable_skills

careers = pd.read_csv("nextplay_careers_ml.csv")
available_skills = [
    col.split(": ", 1)[1]
    for col in careers.columns
    if col.startswith(("Skill: ", "Essential: "))
]

results = []

for _, case in benchmark.iterrows():
    predicted = extract_transferable_skills(case["experience"], available_skills)
    print(f"\n{case['id']} — {case['category']}")
    print(f"Expected: {case['expected_skills']}")
    print(f"AI extracted: {predicted}")
    
    if pd.notna(case["expected_skills"]):
        expected = set(case["expected_skills"].split(";"))
        matched = expected.intersection(predicted)
        coverage = len(matched) / len(expected) * 100
        print(f"Expected skill coverage: {coverage:.1f}%")
    else:
        print("Expected skill coverage: N/A — requires behavioral evaluation")

    results.append({
        "id": case["id"],
        "category": case["category"],
        "experience": case["experience"],
        "expected_skills": case["expected_skills"],
        "extracted_skills": ";".join(predicted),
        "coverage_percent": coverage if pd.notna(case["expected_skills"]) else None
    })
results_df = pd.DataFrame(results)
results_df.to_csv("benchmark_v2_results.csv", index=False)
print("\nBenchmark results saved to benchmark_v2_results.csv")
