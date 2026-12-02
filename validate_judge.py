import pandas as pd

reviewed = pd.read_csv("benchmark_human_review.csv")

agreement = (reviewed["ai_judge_score"] == reviewed["human_score"]).mean() * 100

print(f"Judge agreement: {agreement:.1f}%")
print(f"Cases reviewed: {len(reviewed)}")