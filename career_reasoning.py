"""Expand Stage 5 candidates before applying local O*NET readiness rules."""

import hashlib
import json
import logging
import re

import pandas as pd
from openai import OpenAIError
from sklearn.feature_extraction.text import TfidfVectorizer

from agent import CAREER_HYPOTHESIS_MODEL, reason_about_careers
from athletic_library import BEHAVIORAL_TAXONOMY
from career_matching import CODE, occupation_tasks, task_concepts
from career_readiness import STRETCH

logger = logging.getLogger("nextplay")


RECOMMENDATION_VERSION = "career-expansion-v4"


def reasoning_fingerprint(profile):
    payload = [RECOMMENDATION_VERSION, CAREER_HYPOTHESIS_MODEL, profile]
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def _ground_task(query, role):
    tasks = occupation_tasks(role)
    if not tasks or not isinstance(query, str) or not 3 <= len(query.split()) <= 15:
        return None

    def normalize(word):
        for ending in ("ing", "ed", "ies", "s"):
            if word.endswith(ending) and len(word) > len(ending) + 3:
                return word[:-len(ending)] + ("y" if ending == "ies" else "")
        return word

    analyzer = TfidfVectorizer(stop_words="english").build_analyzer()
    query = query[:180]
    words = {normalize(word) for word in analyzer(query)}
    concepts = task_concepts(query)
    vectorizer = TfidfVectorizer(stop_words="english")
    try:
        vectors = vectorizer.fit_transform([*tasks, query])
    except ValueError:
        return None
    lexical = (vectors[:-1] @ vectors[-1].T).toarray().ravel()
    candidates = []
    for task, similarity in zip(tasks, lexical):
        shared = words & {normalize(word) for word in analyzer(task)}
        meaning = concepts & task_concepts(task)
        if (len(shared) >= 2 and similarity >= .16) or (meaning and shared) or len(meaning) >= 2:
            candidates.append((float(similarity) + .20 * len(meaning), task))
    return max(candidates, key=lambda candidate: candidate[0])[1] if candidates else None


def propose_careers(engine, profile, *, request_status=None):
    def status(value):
        if request_status is not None:
            request_status["outcome"] = value
        logger.info("Career hypothesis request: %s", value)

    status("not_called")
    # The readiness gate needs confirmed evidence or an interest signal to show a role.
    if not (profile["confirmed"] or profile["work_interests"] or profile["outside_interests"]):
        return []
    signals = {}

    def add(kind, texts, *, skill=None):
        for text in dict.fromkeys(texts):
            if isinstance(text, str) and text.strip():
                key = str(len(signals))
                signals[key] = {"kind": kind, "text": text.strip()[:800]}
                if skill:
                    signals[key]["skill"] = skill

    for skill, quote in profile["confirmed"].items():
        add("Confirmed skill evidence", [f"{skill} · {quote}"], skill=skill)
    for kind, field in (
        ("Reported athletic behavior", "athletic_behaviors"),
        ("Reported athletic action", "athletic_actions"),
        ("Reported academic experience", "academic_evidence"),
        ("Reported other experience", "other_experience"),
        ("Self-reported ability", "self_reported_skills"),
        ("Work interest", "work_interests"),
        ("Topic interest", "outside_interests"),
    ):
        add(kind, profile[field])
    for signal in signals.values():
        if signal["kind"] in {"Reported athletic action", "Confirmed skill evidence"}:
            action = signal["text"].partition(" · ")[2] if "skill" in signal else signal["text"]
            contexts = [
                {key: turn[key] for key in ("answer_id", "behavior", "category", "question", "behavioral_signals")
                 if key in turn}
                for turn in profile.get("selected_athletic_actions", []) if turn["content"] == action
            ]
            if contexts:
                signal["action_contexts"] = contexts
    if not signals:
        return []

    catalog = engine.matcher.eligible.sort_values("Title")
    occupation_index = dict(zip(catalog[CODE], catalog.index))
    # Give the model a manageable set of real tasks as well as the full catalog.
    previews = engine.recommend(
        profile["confirmed"], profile["work_interests"], profile["outside_interests"],
        profile["education"], profile=profile, limit=4,
    )
    task_choices = {}
    for rows in previews.values():
        for index, decision in rows:
            role = catalog.loc[index]
            tasks = dict.fromkeys([*(task for _, task, _ in decision.action_tasks), *occupation_tasks(role)])
            task_choices[role[CODE]] = list(tasks)[:5]
    payload = {
        "signals": signals, "education": profile["education"],
        "behavioral_taxonomy": BEHAVIORAL_TAXONOMY,
        "athlete_background": profile["athlete_background"],
        "athletic_enjoyment_preferences": profile.get("athletic_enjoyment_preferences", []),
        "work_preferences": profile["work_preferences"],
        "explicit_denials": profile["explicit_denials"],
        "catalog": list(catalog[[CODE, "Title"]].itertuples(index=False, name=None)),
        "task_choices": task_choices,
    }
    try:
        response = reason_about_careers(payload).get("hypotheses")
    except (OpenAIError, ValueError) as error:
        status("failed")
        logger.warning("NextPlay career reasoning unavailable (%s)", type(error).__name__)
        return []
    if not isinstance(response, list):
        status("invalid_response")
        return []

    grounded = []
    seen = set()
    for item in response[:10]:
        if not isinstance(item, dict):
            logger.info("Career hypothesis rejected: malformed record")
            continue
        code, signal_id = item.get("occupation_id"), item.get("signal_id")
        if type(signal_id) is int:
            signal_id = str(signal_id)
        title = catalog.at[occupation_index[code], "Title"] if isinstance(code, str) and code in occupation_index else "<unknown code>"
        logger.info("Career hypothesis proposed: %s", title)
        if (not isinstance(code, str) or code not in occupation_index or code in seen
                or not isinstance(signal_id, str) or signal_id not in signals):
            logger.info("Career hypothesis rejected: %s (occupation, duplicate or evidence ID)", title)
            continue
        index = occupation_index[code]
        role = catalog.loc[index]
        if item.get("title") != role["Title"]:
            logger.info("Career hypothesis rejected: %s (title mismatch)", title)
            continue
        task_id = item.get("task_id")
        if task_id is not None:
            offered = task_choices.get(code, [])
            task = offered[task_id] if type(task_id) is int and 0 <= task_id < len(offered) else None
        else:
            task = _ground_task(item.get("task_query"), role)
        if not task:
            logger.info("Career hypothesis rejected: %s (task grounding)", title)
            continue
        logger.info("Career hypothesis grounded: %s", title)
        seen.add(code)
        extra_interest = item.get("interest_id")
        interest = signals.get(extra_interest) if isinstance(extra_interest, str) else None
        grounded.append((index, signals[signal_id], task, interest))
    status("success" if grounded else "success_no_valid_hypotheses")
    return grounded


def evaluate_hypotheses(engine, grounded, assessments):
    ranked = {}
    for index, signal, task, interest in grounded:
        decision = assessments[index]
        title = engine.matcher.careers.at[index, "Title"]
        if not decision.category:
            logger.info("Career hypothesis rejected: %s (relevance/readiness)", title)
            continue
        interests = {name for name, _ in (*decision.work, *decision.topics)}
        if ("skill" in signal and signal["skill"] not in decision.transfers
                or signal["kind"].endswith("interest") and signal["text"] not in interests):
            logger.info("Career hypothesis rejected: %s (citation unsupported for this occupation)", title)
            continue
        if decision.relevance:
            cited = signal["text"].partition(" · ")[2] if "skill" in signal else signal["text"]
            specific = not signal["kind"].endswith("interest")
            matches_task = any(quote == cited and local_task == task for quote, local_task, _ in decision.action_tasks)
            tags = task_concepts(cited) | {tag for context in signal.get("action_contexts", ())
                                          for tag in context.get("behavioral_signals", ())}
            matches_task = matches_task or bool(tags & task_concepts(task))
            confirmed_anchor = "skill" in signal and dict(decision.bridge_tasks).get(signal["skill"]) == task[:240]
            if specific and not (matches_task or confirmed_anchor):
                logger.info("Career hypothesis rejected: %s (no action-to-task corroboration)", title)
                continue
            if not specific and (signal["text"] in {"Creative problem-solving", "Working with people"}
                                 or decision.action_tasks):
                logger.info("Career hypothesis rejected: %s (interest-only citation)", title)
                continue
        gap = f"Build and demonstrate {decision.gaps[0]}." if decision.gaps else (
            decision.preparation[0] if decision.preparation else decision.education
        )
        if interest and interest["kind"].endswith("interest") and interest["text"] in interests:
            signal = {**signal, "interest": interest["text"]}
        ranked.setdefault(decision.category, []).append((index, decision, signal, task, gap))

    # Use the existing embedding-based diversity penalty to break near ties in model order.
    for group, rows in ranked.items():
        by_index = {row[0]: row for row in rows}
        scores = pd.DataFrame({"relevance": [1 - .04 * i for i in range(len(rows))]}, index=list(by_index))
        if any(row[1].relevance for row in rows):
            scores["relevance"] = [row[1].relevance + .025 * (1 - i / len(rows)) for i, row in enumerate(rows)]
        ranked[group] = [by_index[index] for index in engine.matcher.diversify(scores, 6).index]
    return ranked


def merge_recommendations(baseline, ranked, hidden, occupation_codes):
    """Apply only validated picks and retain deterministic results underneath."""
    merged = {}
    for group, rows in baseline.items():
        picks = [(index, decision, (signal, task, gap))
                 for index, decision, signal, task, gap in ranked.get(group, []) if index not in hidden]
        chosen = {index for index, _, _ in picks}
        combined = picks + [(index, decision, None) for index, decision in rows if index not in chosen]
        if picks and any(decision.relevance for _, decision, _ in combined):
            combined.sort(key=lambda row: row[1].relevance + (.035 if row[2] else 0), reverse=True)
        # Keep at least two lines of work in the initial stretch preview when available.
        if group == STRETCH and picks and len(combined) > 3:
            families = [occupation_codes.at[index][:2] for index, _, _ in combined]
            if len(set(families[:3])) == 1:
                alternative = next((i for i, family in enumerate(families) if family != families[0]), None)
                if alternative is not None:
                    combined.insert(2, combined.pop(alternative))
        merged[group] = combined
    return merged
