"""Reproducible comparison of what the Stage 2 selection-only paths record."""

from itertools import combinations
import json

from athletic_library import LIBRARY, athletic_records, select_branches
from athlete_profile import BEHAVIORS

PERSONAS = (
    ("Film analyst", [0, 3], {
        "Analyzing game film": ["Spotted recurring patterns in opponents’ play", "Suggested a tactical adjustment based on film"],
        "Studying opponents": [],
    }),
    ("Performance mentor", [0], {
        "Mentoring teammates": ["Reviewed a teammate’s performance before offering feedback"],
        "Explaining techniques": ["Demonstrated a technique to a teammate", "Observed a practice attempt and gave specific feedback"],
    }),
    ("Strategic experimenter", [3, 5], {
        "Testing new approaches": ["Tried more than one approach under similar conditions", "Compared outcomes before choosing what to keep", "Revised a tactic based on the results"],
    }),
    ("Resilient athlete", [5, 7], {
        "Responding to setbacks": ["Changed my training approach", "Tracked what was and wasn’t working"],
        "Tracking progress": ["Compared results before and after a change"],
    }),
    ("Quiet contributor", [0, 7, 8], {
        "Practicing independently": ["Recorded results and adjusted what I practiced"],
        "Supporting teammates": ["Practiced alongside someone who wanted extra repetitions"],
        "Contributing without a title": ["Took responsibility for a task the group needed done"],
    }),
    ("Minimal evidence", [8], {"Taking initiative": []}),
)


def evaluate():
    results = []
    for name, baseline, choices in PERSONAS:
        branches = select_branches(choices)
        records = athletic_records(choices, {
            label: {"asked": True, "choices": choices[label]} for label in branches
        })
        old = [BEHAVIORS[index] for index in baseline]
        actions = [action for record in records for action in record["selected_actions"]]
        results.append({
            "persona": name, "previous_selection_evidence": old,
            "updated_evidence": records, "updated_action_count": len(actions),
            "questions_offered": len(branches),
            "distinct_question_facets": sorted({facet for label in branches for facet in LIBRARY[label].facets}),
            "answered_distinct_facets": sorted({
                facet for label in branches if choices[label] for facet in LIBRARY[label].facets
            }),
        })
    old_collision = sum(
        bool(set(left["previous_selection_evidence"]) & set(right["previous_selection_evidence"]))
        for left, right in combinations(results, 2)
    )
    def all_actions(result):
        return {action for record in result["updated_evidence"] for action in record["selected_actions"]}
    new_collision = sum(bool(all_actions(left) & all_actions(right)) for left, right in combinations(results, 2))
    return {
        "scope": "Synthetic click-only responses; previous optional free text and AI follow-up are outside this comparison.",
        "interpretation": "Facet labels measure question design, not demonstrated skills. Shared labels are a coarse differentiation metric and do not imply indistinguishable profiles.",
        "profile_pairs_sharing_at_least_one_evidence_label": {"previous": old_collision, "updated": new_collision},
        "validation": "No live model, timing study, or independent human assessment.",
        "same_behavior_contrast": {
            "behavior": "Analyzing game film",
            "opponent_analysis": LIBRARY["Analyzing game film"].options[0],
            "tactical_recommendation": LIBRARY["Analyzing game film"].options[2],
            "teammate_instruction": LIBRARY["Analyzing game film"].options[3],
        },
        "personas": results,
    }


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2, ensure_ascii=False))
