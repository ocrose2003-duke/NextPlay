from pathlib import Path
import json
import pandas as pd
from openai import OpenAI
from dotenv import load_dotenv

GROUNDING_MODEL = "gpt-4o-mini"


def evaluate_skill(experience, skill, *, client):
    response = client.chat.completions.create(
        model=GROUNDING_MODEL,
        messages=[
            {"role": "system", "content": """You are evaluating whether a professional skill is supported by a user's described experience.

Score using this rubric:
2 = Clearly supported by a specific action or responsibility.
1 = Plausible inference, but not directly established.
0 = Unsupported, contradicted, or fabricated.

Evaluate only the evidence provided. Distinguish carefully between related but different professional skills.

For example:
- Coordinating teammates does not automatically demonstrate Management of Personnel Resources.
- Being a team captain does not automatically establish formal personnel management responsibilities.
- Playing sports does not automatically demonstrate Instructing, Negotiation, or Critical Thinking.
- A supporting quote must demonstrate the specific skill being evaluated, not merely describe a related activity.
- If the evidence supports a different skill but not the one requested, assign 0.
- When evidence is ambiguous, prefer a score of 1 rather than 2.
Return a JSON object with:
"score": an integer from 0 to 2
"reason": one brief explanation
"evidence": an exact supporting quote from the experience, or an empty string if none exists."""},
            {"role": "user", "content": f"Experience: {experience}\nSkill: {skill}"}
        ],
        response_format={"type": "json_object"},
        temperature=0
    )
    return json.loads(response.choices[0].message.content)

def main():
    """Run the original archive-writing workflow."""
    load_dotenv()
    client = OpenAI()
    output_file = "benchmark_grounding_scored.csv"
    input_file = output_file if Path(output_file).exists() else "benchmark_grounding_review.csv"
    review = pd.read_csv(input_file)

    for index, row in review.iterrows():
        if pd.notna(row["grounding_score"]):
            continue

        result = evaluate_skill(row["experience"], row["extracted_skill"], client=client)

        review.at[index, "grounding_score"] = result["score"]
        review.at[index, "judge_reason"] = result["reason"]
        review.at[index, "judge_evidence"] = result["evidence"]
        review.to_csv(output_file, index=False)

    review.to_csv("benchmark_grounding_scored.csv", index=False)
    print("Saved evaluated results to benchmark_grounding_scored.csv")


if __name__ == "__main__":
    main()
