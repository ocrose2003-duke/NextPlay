"""User-reported skill labels and explicit confirmation policy."""

import hashlib
import re
from functools import lru_cache

import pandas as pd
from athletic_library import interpret_saved_turns

from career_matching import ASSET_DIR, skill_columns

EXTRA_SKILLS = (
    "Presenting ideas", "Public speaking", "Presentation design", "Academic writing", "Editing",
    "Literature review", "Source evaluation", "Qualitative research", "Quantitative research",
    "Survey design", "Interviewing", "Experimental design", "Statistical analysis", "Data visualization",
    "Data cleaning", "Data analysis", "Spreadsheets", "Microsoft Excel", "Google Sheets",
    "Microsoft PowerPoint", "Tableau", "Power BI", "Python", "Java", "JavaScript", "C++", "R",
    "SQL", "Database design", "Git", "Software testing", "Web development", "Technical writing",
    "CAD", "3D modeling", "Prototyping", "Graphic design", "Figma", "Adobe Photoshop",
    "Video editing", "Audio production", "User research", "Visual storytelling", "Copywriting",
    "Financial modeling", "Bookkeeping", "Budgeting", "Market research", "Business analysis",
    "Inventory tracking", "Event planning", "Project planning", "Customer support",
    "Conflict resolution", "Facilitation", "Peer tutoring", "Team communication",
    "Laboratory techniques", "Mechanical assembly", "Information security", "Network troubleshooting",
)
ALIASES = {"excel": "Microsoft Excel", "powerpoint": "Microsoft PowerPoint", "google sheets": "Google Sheets"}
# Narrow label equivalences only. Tools and interests stay distinct from O*NET skills.
ONET_EQUIVALENTS = {"Public speaking": "Speaking", "Presenting ideas": "Speaking"}


@lru_cache(maxsize=1)
def skill_catalog():
    columns = skill_columns(pd.read_csv(ASSET_DIR / "nextplay_careers_ml.csv", nrows=0))
    names = tuple(sorted(set(columns) | set(EXTRA_SKILLS), key=str.casefold))
    return names, {**{item: item for item in columns}, **ONET_EQUIVALENTS}


def normalize_reported(values):
    names, _ = skill_catalog()
    lookup = {name.casefold(): name for name in names}
    unique = {}
    for value in values:
        clean = " ".join(value.split())[:100]
        if clean:
            canonical = ALIASES.get(clean.casefold(), lookup.get(clean.casefold(), clean))
            unique.setdefault(canonical.casefold(), canonical)
    return list(unique.values())


def decision_key(skill, evidence):
    return hashlib.sha256(f"{skill}\n{evidence}".encode()).hexdigest()


def denied_skills(profile, decisions):
    _, equivalents = skill_catalog()
    denied = set(profile.get("denied_skills", []))
    denied.update(equivalents.get(name, name) for name in list(denied))
    for decision in decisions.values():
        if decision.get("denied") and decision.get("skill"):
            denied.add(decision["skill"])
    return denied


def confirmed_evidence(entries, decisions, denied=()):
    """Only present, demonstrated, user-confirmed quotes can affect ranking."""
    denied = {item.casefold() for item in denied}
    return {
        entry["skill"]: entry["evidence"] for entry in entries
        if entry.get("support") == "demonstrated" and entry["skill"].casefold() not in denied
        and decisions.get(decision_key(entry["skill"], entry["evidence"]), {}).get("decision") == "Confirm"
    }


def explicitly_denied(transcript, skills):
    """Recognize narrow first-person negations containing an exact skill label."""
    texts = [turn["content"] for turn in transcript if turn["role"] == "user" and not turn.get("skipped")]
    prefix = r"\b(?:i (?:have no|have never|never|cannot|can’t|can't|do not know|don’t know|don't know)|no)\s+"
    names = {"Programming": ("programming", "programmed", "coding", "coded", "program", "code")}
    return {
        skill for skill in skills if any(
            re.search(prefix + r"(?:how to\s+|experience (?:with|in)\s+)?" + re.escape(label)
                      + r"(?:\s+(?:experience|before|skills?))?(?=\s*(?:[.,!?;]|$))", text, re.I)
            for text in texts for label in names.get(skill, (skill,))
        )
    }


def build_matching_profile(experience, preferences, entries, decisions):
    transcript = interpret_saved_turns(experience.get("conversation", []))
    notes = [{"role": "user", "content": item["correction"]}
             for item in decisions.values() if item.get("correction")]
    denied = denied_skills(experience, decisions) | explicitly_denied(
        [*transcript, *notes], [item["skill"] for item in entries],
    )
    education = experience.get("education", {})
    return {
        "athlete_background": experience.get("athlete_background", {}),
        "athletic_enjoyment_preferences": experience.get("athletic_enjoyment_preferences", []),
        "athletic_behaviors": [turn["content"] for turn in transcript
                               if turn.get("source") == "athletic_behavior_label"],
        "athletic_actions": [turn["content"] for turn in transcript
                             if turn.get("source") in {"reported_behavior", "reported_detail",
                                                      "athletic_followup_option", "athletic_followup_text",
                                                      "guided_followup_option"}],
        "selected_athletic_actions": [turn for turn in transcript
                                      if turn.get("source") == "athletic_followup_option"],
        "academic_evidence": [turn["content"] for turn in transcript
                              if turn.get("source") == "reported_education"],
        "other_experience": [turn["content"] for turn in transcript
                             if turn.get("source") in {"reported_other", "confirmed_resume"}],
        "education": education,
        "self_reported_skills": education.get("reported_skills", []),
        "confirmed": confirmed_evidence(entries, decisions, denied),
        "explicit_denials": sorted(denied),
        "work_interests": preferences.get("interests", []),
        "outside_interests": preferences.get("outside_interests", []),
        "work_preferences": {key: preferences.get(key) for key in ("styles", "priorities", "tradeoff")},
    }
