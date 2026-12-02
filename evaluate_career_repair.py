"""Run the Stage 5 pipeline against synthetic profiles without onboarding."""
import argparse
import inspect
import json
import logging
import os
from pathlib import Path
from unittest.mock import patch

import pandas as pd


SOCCER_INTERESTS = ("Creative problem-solving", "Analyzing data", "Working with people")
SOCCER_TOPICS = ("Technology and games", "Business and entrepreneurship", "Arts and media")


def _soccer_background():
    return {
        "athlete_background": {"sports": ["Soccer"], "level": "NCAA Division I", "years": 4},
        "education": {"completed": "Bachelor’s degree", "field": "Communications"},
    }


def _soccer_preferences():
    return {"interests": list(SOCCER_INTERESTS), "outside_interests": list(SOCCER_TOPICS)}


def _skill_review_inputs(confirmed):
    from profile_skills import decision_key

    entries = [{"skill": skill, "evidence": quote, "support": "demonstrated"}
               for skill, quote in confirmed.items()]
    decisions = {decision_key(skill, quote): {"decision": "Confirm"} for skill, quote in confirmed.items()}
    return entries, decisions


def _athletic_records(branches):
    from athletic_library import LIBRARY, athletic_records

    return athletic_records(branches, {
        label: {"asked": True, "choices": [LIBRARY[label].options[i] for i in indexes]}
        for label, indexes in branches.items()
    })


def athlete_a_session():
    """Return the original Athlete A inputs in the shape consumed by Stage 5."""
    from athletic_library import LIBRARY, evidence_turns

    film = "Analyzing game film"
    mistakes = "Learning from mistakes"
    records = _athletic_records({film: (0, 1, 2, 4), "Taking initiative": (1,), mistakes: (2, 3)})
    confirmed = {"Critical Thinking": LIBRARY[film].options[1],
                 "Monitoring": LIBRARY[film].options[4],
                 "Learning Strategies": LIBRARY[mistakes].options[2]}
    entries, decisions = _skill_review_inputs(confirmed)
    experience = {
        **_soccer_background(),
        "athletic_records": records,
        "conversation": evidence_turns(records),
        "athletic_enjoyment_preferences": ["Finding patterns and solving problems",
            "Developing strategies and new approaches", "Trying new ideas and seeing what works"],
    }
    return {"experience_profile": experience, "work_preferences": _soccer_preferences(),
            "active_skill_evidence": entries, "skill_decisions": decisions}


def fixtures():
    from athletic_library import LIBRARY, evidence_turns
    from evaluate_product_quality import PROFILES
    from profile_skills import build_matching_profile

    _, programming, work, topics, education = PROFILES[2]
    _, minimal, minimal_work, minimal_topics, minimal_education = PROFILES[-1]

    def build(experience, preferences, confirmed):
        entries, decisions = _skill_review_inputs(confirmed)
        return build_matching_profile(experience, preferences, entries, decisions)

    demo = athlete_a_session()
    people = "Coordinating teammates"
    return {
        "A": build_matching_profile(demo["experience_profile"], demo["work_preferences"],
                                    demo["active_skill_evidence"], demo["skill_decisions"]),
        "B": build({**_soccer_background(), "conversation": evidence_turns(_athletic_records({
                        people: (0, 1, 2), "Explaining techniques": (0, 1),
                        "Mentoring teammates": (0, 2), "Communicating under pressure": (0, 2)})),
                    "athletic_enjoyment_preferences": ["Teaching or helping others improve",
                                                     "Bringing people together toward a goal"]},
                   _soccer_preferences(), {"Coordination": LIBRARY[people].options[0],
                       "Instructing": LIBRARY["Explaining techniques"].options[0]}),
        "C": build({"education": education, "conversation": [
                    {"role": "user", "source": "reported_education", "content": programming["Programming"]}]},
                   {"interests": work, "outside_interests": topics}, programming),
        "D": build({"education": minimal_education},
                   {"interests": minimal_work, "outside_interests": minimal_topics}, minimal),
    }


def evaluate(mode="offline"):
    from career_decisions import CareerDecisionEngine
    from career_matching import ASSET_DIR, CODE, CareerMatcher, load_aligned_embeddings
    from career_readiness import load_training_context
    import career_reasoning as reasoning

    careers = pd.read_csv(ASSET_DIR / "nextplay_careers_ml.csv")
    engine = CareerDecisionEngine(CareerMatcher(careers, load_aligned_embeddings(careers), job_zones=(2, 3, 4)),
                                  load_training_context())
    original_agent = reasoning.reason_about_careers
    output = {}
    for name, profile in fixtures().items():
        api = {"status": "not_called"}
        def capture(payload):
            try:
                result = original_agent(payload) if mode == "live" else {"hypotheses": []}
            except Exception as error:
                api.update(status="failed", error=type(error).__name__, code=getattr(error, "status_code", None))
                raise
            api.update(status="success" if mode == "live" else "simulated_empty", response=result)
            return result

        with patch.object(reasoning, "reason_about_careers", side_effect=capture):
            hypotheses = reasoning.propose_careers(engine, profile)
        kwargs = {"profile": profile} if "profile" in inspect.signature(engine.recommend).parameters else {}
        assessments = {}
        baseline = engine.recommend(profile["confirmed"], profile["work_interests"], profile["outside_interests"],
                                    profile["education"], limit=4, assessments=assessments,
                                    additional_indices=[row[0] for row in hypotheses], **kwargs)
        ranked = reasoning.evaluate_hypotheses(engine, hypotheses, assessments)
        merged = reasoning.merge_recommendations(baseline, ranked, set(), careers[CODE])

        def card(index, decision, connection=None):
            tasks = getattr(decision, "action_tasks", ())
            return {"title": careers.at[index, "Title"], "gaps": decision.gaps, "prep": decision.preparation,
                    "education": decision.education, "transfers": decision.transfers,
                    "task": connection[1] if connection else (tasks[0][1] if tasks else
                                                             str(careers.at[index, "Core Tasks"]).split(". ")[0]),
                    "evidence": connection[0]["text"] if connection else tasks[0][0] if tasks else None,
                    "display_source": "agent" if connection else "deterministic"}

        targets = {"Market Research Analysts and Marketing Specialists", "Management Analysts",
                   "Business Operations Specialists, All Other", "Project Management Specialists",
                   "Graphic Designers", "Security Managers"}
        output[name] = {"api": api, "grounded": [careers.at[row[0], "Title"] for row in hypotheses],
                        "accepted": {g: [careers.at[row[0], "Title"] for row in rows] for g, rows in ranked.items()},
                        "baseline": {g: [card(i, d) for i, d in rows[:3]] for g, rows in baseline.items()},
                        "visible": {g: [card(*row) for row in rows[:3]] for g, rows in merged.items()},
                        "considered": [{**card(i, d), "group": d.category}
                                       for i, d in assessments.items() if name == "A" and careers.at[i,"Title"] in targets],
                        "unavailable_catalog_targets": sorted(targets - set(engine.matcher.eligible.Title)) if name == "A" else []}
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    if not options.live:
        os.environ["PYTHON_DOTENV_DISABLED"] = "1"
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    options.output.write_text(json.dumps(evaluate("live" if options.live else "offline"), ensure_ascii=False, indent=2))
