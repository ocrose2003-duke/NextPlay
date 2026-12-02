"""Explain conceptual athletic connections without changing occupational scores."""

import re


ACTION_LINKS = {
    "Spotted recurring patterns in opponents’ play": (
        "Analyzing Data or Information", ("data", "patterns", "trends", "statistical"),
        "Looking for repeated patterns is a form of analysis you’ve practiced in sports.",
    ),
    "Suggested a tactical adjustment based on film": (
        "Making Decisions and Solving Problems", ("analyze", "evaluate", "recommend", "develop"),
        "You used observations to recommend a change. This role also draws on interpreting information before acting.",
    ),
    "Compared outcomes before choosing what to keep": (
        "Analyzing Data or Information", ("compare", "data", "results", "evaluate"),
        "Comparing outcomes before deciding on a change is familiar from your athletic experience.",
    ),
    "Tried more than one approach under similar conditions": (
        "Analyzing Data or Information", ("test", "testing", "measure", "evaluate"),
        "You tested different approaches before settling on one. The role also involves testing or evaluation.",
    ),
    "Demonstrated a technique to a teammate": (
        "Training and Teaching Others", ("train", "teaching", "instruct", "demonstrate"),
        "You’ve helped someone learn by demonstrating a technique.",
    ),
    "Observed a practice attempt and gave specific feedback": (
        "Training and Teaching Others", ("feedback", "train", "teaching", "instruct"),
        "You observed someone’s work and gave specific feedback, an approach also used in this occupation.",
    ),
    "Scheduled a practice and communicated when it would happen": (
        "Organizing, Planning, and Prioritizing Work", ("schedule", "scheduling", "coordinate"),
        "You’ve planned an activity and made sure others knew when to act.",
    ),
    "Tracked what was and wasn’t working": (
        "Analyzing Data or Information", ("analyze", "review", "monitor", "evaluate"),
        "You tracked what was working before deciding what to change.",
    ),
    "Recorded results and adjusted what I practiced": (
        "Analyzing Data or Information", ("data", "results", "review", "evaluate"),
        "You used recorded results to adjust what you did next.",
    ),
}


def athletic_connections(actions, occupation, *, limit=2):
    """Return only action/activity links supported by occupation text and ratings."""
    text = f'{occupation.get("Description", "")} {occupation.get("Core Tasks", "")}'.casefold()
    links = []
    for turn in actions:
        action = turn["content"]
        if action not in ACTION_LINKS:
            continue
        activity, terms, explanation = ACTION_LINKS[action]
        rating = occupation.get(f"Activity: {activity}")
        if rating is None or not rating >= 3.5:
            continue
        if any(re.search(rf"\b{re.escape(word)}\b", text) for word in terms):
            links.append((action, explanation))
        if len(links) == limit:
            break
    return links
