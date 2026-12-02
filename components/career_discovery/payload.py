"""Project ranked careers and their existing evidence into browser display data."""

import re

import pandas as pd

from athletic_connections import athletic_connections
from career_matching import CODE


def _transfer(skill, quote, task, profile):
    action = next((turn for turn in profile["selected_athletic_actions"]
                   if turn["content"] == quote), None)
    source = next((label for label, field in (
        ("Athletics", "athletic_actions"), ("Education", "academic_evidence"),
        ("Other experience", "other_experience"),
    ) if any(quote in statement for statement in profile[field])), "Your account")
    return {
        "skill": skill, "quote": quote, "task": task, "source": source,
        "behavior": action["behavior"] if action else None,
    }


def career_payload(group, row, career, profile, feedback):
    index, readiness, connection = row
    confirmed = profile["confirmed"]
    bridge_tasks = dict(readiness.bridge_tasks)
    priority = connection[2] if connection else None
    if connection:
        signal, task, _ = connection
        evidence = {"label": signal["kind"], "text": signal["text"], "task": task,
                    "interest": signal.get("interest")}
    elif readiness.action_tasks:
        action, task, _ = readiness.action_tasks[0]
        evidence = {"label": "Reported action", "text": action, "task": task}
    else:
        evidence = None
    tasks = career["Core Tasks"]
    experience = career["Experience Category"]
    description = str(career["Description"]) if pd.notna(career["Description"]) else ""
    return {
        "code": str(career[CODE]),
        "title": str(career["Title"]),
        "description": description,
        "summary": re.split(r"(?<=\.)\s+", description, maxsplit=1)[0],
        "group": group,
        "interested": feedback.get(index) == "Interested",
        "evidence": evidence,
        "work": list(readiness.work[:2]),
        "topics": list(readiness.topics[:2]),
        "transfers": [
            _transfer(skill, confirmed[skill], bridge_tasks.get(skill), profile)
            for skill in readiness.transfers[:3]
        ],
        "athleticLinks": athletic_connections(profile["selected_athletic_actions"], career),
        "priority": priority,
        "gaps": [skill for skill in readiness.gaps if f"Build and demonstrate {skill}." != priority],
        "education": readiness.education if readiness.education != priority else None,
        "preparation": [item for item in readiness.preparation if item != priority],
        "nextStep": readiness.next_step,
        "adjacent": readiness.adjacent,
        "typicalEducation": str(career["Typical Education"]) if pd.notna(career["Typical Education"]) else None,
        "typicalExperience": ("None, most common survey response" if pd.notna(experience) and experience == 1
                              else str(career["Typical Experience"]) if pd.notna(career["Typical Experience"])
                              else None),
        "tasks": re.split(r"(?<=\.)\s+", str(tasks).strip())[:3] if pd.notna(tasks) and str(tasks).strip() else [],
    }
