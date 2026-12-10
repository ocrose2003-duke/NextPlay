"""Work preferences, evidence review, and career discovery screens."""

import hashlib
import json
import logging
import time
from copy import deepcopy

import streamlit as st
from openai import OpenAIError

from agent import extract_skill_evidence
from athletic_library import interpret_saved_turns
from journey_ui import footer_columns, section_intro, select_tiles
import pandas as pd

from career_interests import INTERESTS, OUTSIDE_INTERESTS
from career_matching import ASSET_DIR, CODE, CareerMatcher, load_aligned_embeddings, skill_columns
from career_readiness import load_training_context
from career_decisions import CareerDecisionEngine
from career_reasoning import evaluate_hypotheses, merge_recommendations, propose_careers, reasoning_fingerprint
from experiences import prepare_athletic_enjoyment
from profile_skills import build_matching_profile, decision_key, explicitly_denied

from stage_five import render_career_groups, show_career_canvas
from workspace_state import start_skill_review

logger = logging.getLogger("nextplay")


def _go(state, target):
    state.onboarding_stage = target
    st.rerun()


def _navigation(state, previous, following, label="Continue", *, on_back=None):
    left, right = footer_columns()
    if left.button("Back", width="stretch"):
        if on_back is not None:
            on_back(state)
        _go(state, previous)
    if right.button(label, type="primary", width="stretch"):
        _go(state, following)


def _clear_tradeoff():
    st.session_state.drivers_tradeoff = None
    st.session_state.work_preferences["tradeoff"] = None


def show_drivers():
    state = st.session_state
    preferences = state.setdefault("work_preferences", {})
    section_intro("What Drives You", "Pick the work that gives you energy. Leave anything blank.")
    groups = (
        ("interests", "What kinds of work do you enjoy?", INTERESTS),
        ("outside_interests", "What interests you outside sports?", tuple(OUTSIDE_INTERESTS)),
        ("styles", "How do you like to work?", ("Independently", "On a team", "With a clear routine", "With variety")),
        ("priorities", "What matters in your next role?", ("Learning and growth", "Stability", "Flexibility", "Helping others", "Earning potential")),
    )
    with st.container(key="np_preference_grid"):
        for first in (0, 2):
            for column, (field, label, options) in zip(st.columns(2, gap="small"), groups[first:first + 2]):
                with column, st.container(border=True, key=f"preference_card_{field}"):
                    preferences[field] = select_tiles(
                        label, options, default=preferences.get(field, []), key=f"drivers_{field}",
                    )
    with st.container(border=True, key="np_tradeoff"):
        preferences["tradeoff"] = st.radio(
            "If you had to choose, which would you prefer?",
            ("A familiar role with clear expectations", "A less familiar role with room to experiment"),
            index=None if preferences.get("tradeoff") is None else (
                0 if preferences["tradeoff"] == "A familiar role with clear expectations" else 1
            ),
            key="drivers_tradeoff",
        )
        if preferences["tradeoff"]:
            st.button("Clear this choice", on_click=_clear_tradeoff)
    _navigation(state, "experiences", "skills", "Review skills", on_back=prepare_athletic_enjoyment)


@st.cache_resource
def _career_matcher():
    careers = pd.read_csv(ASSET_DIR / "nextplay_careers_ml.csv")
    try:
        embeddings = load_aligned_embeddings(careers)
    except (OSError, ValueError, KeyError) as error:
        logger.warning("NextPlay embedding alignment unavailable (%s)", type(error).__name__)
        embeddings = None
    return CareerMatcher(careers, embeddings, job_zones=(2, 3, 4))


@st.cache_data
def _occupation_training():
    try:
        return load_training_context()
    except (OSError, ValueError, KeyError) as error:
        logger.warning("NextPlay occupational training data unavailable (%s)", type(error).__name__)
        return {}


@st.cache_resource
def _decision_engine():
    return CareerDecisionEngine(_career_matcher(), _occupation_training())


def _matching_profile(state, entries, decisions):
    profile = state.get("experience_profile", {})
    return build_matching_profile(
        {"education": state.get("education_profile", {}), **profile},
        state.get("work_preferences", {}), entries, decisions,
    )


def _reevaluate_skill(skill, note, transcript):
    source = {"role": "user", "content": note, "source": "clarification"}
    suggestions = extract_skill_evidence("", [skill], conversation=[*transcript, source], include_reason=True)
    return next((item for item in suggestions
                 if item["support"] == "demonstrated" and item["evidence"] in note), None)


def skill_review_signature(transcript):
    evidence_only = [
        {key: value for key, value in turn.items()
         if key not in {"answer_id", "behavioral_signals", "question"}}
        for turn in transcript
    ]
    return hashlib.sha256(
        json.dumps({"athlete_review_v4": evidence_only}, sort_keys=True).encode()
    ).hexdigest()


def _skill_review(state):
    transcript = state.get("experience_profile", {}).get("conversation", [])
    signature = skill_review_signature(transcript)
    review = state.get("skill_review")
    if review is None or review["signature"] != signature:
        review = {"signature": signature, "status": "pending", "evidence": []}
        if state.get("workspace_pending_review"):
            decisions = state.get("skill_decisions", {})
            review["evidence"] = [
                entry for entry in state.get("active_skill_evidence", [])
                if decisions.get(decision_key(entry["skill"], entry["evidence"]), {}).get("decision") == "Confirm"
            ]
        state.skill_review = review
    if review["status"] == "pending":
        if any(turn["role"] == "user" and not turn.get("skipped")
               and turn.get("source") != "athletic_behavior_label" for turn in transcript):
            try:
                careers = _career_matcher().careers
                with st.spinner("Finding supported transferable skills…"):
                    suggested = extract_skill_evidence(
                        "", skill_columns(careers), conversation=interpret_saved_turns(transcript), include_reason=True,
                    )
                review["evidence"] = list({
                    decision_key(entry["skill"], entry["evidence"]): entry
                    for entry in [*review.get("evidence", []), *suggested]
                }.values())
            except (OpenAIError, ValueError, OSError) as error:
                logger.error("NextPlay skill review failed (%s)", type(error).__name__)
                review["status"] = "error"
                return review
        review["status"] = "done"
    return review


def show_skills():
    state = st.session_state
    section_intro("Your Skills Profile", "Check each skill against your actions. Only the skills you confirm affect matching.")
    review = _skill_review(state)
    decisions = state.setdefault("skill_decisions", {})
    if review["status"] == "error":
        st.warning("Skill suggestions are unavailable. Your experiences are saved, and you can continue.")
        if st.button("Retry skill review"):
            review["status"] = "pending"
            st.rerun()
    elif not review["evidence"]:
        st.info("There isn’t enough specific evidence to suggest a skill yet. You can still explore careers using your interests.")

    profile = state.get("experience_profile", {})
    transcript = profile.get("conversation", [])
    reported = profile.get("education", {}).get("reported_skills", [])
    if reported:
        with st.container(border=True, key="reported_skills_card"):
            st.caption("Self-reported learning skills · separate from confirmed evidence")
            st.text(", ".join(reported))
    active = [decisions.get(decision_key(item["skill"], item["evidence"]), {}).get("replacement", item)
              for item in review["evidence"]]
    denied = _matching_profile(state, active, decisions)["explicit_denials"]
    batch = {
        item["skill"]: decision_key(item["skill"], item["evidence"])
        for item in active if item.get("support") == "demonstrated" and item["skill"] not in denied
    }
    if len(batch) > 1:
        with st.expander("Confirm several supported skills at once"):
            picked = st.multiselect("Skills the evidence accurately describes", list(batch), key="bulk_skill_review")
            if st.button("Confirm selected skills") and picked:
                for name in picked:
                    key = batch[name]
                    decisions.setdefault(key, {})["decision"] = "Confirm"
                    state.pop(f"skill_decision_{key}_True", None)
                st.rerun()
    for original, entry in zip(review["evidence"], active):
        skill, evidence = entry["skill"], entry["evidence"]
        demonstrated = entry.get("support") == "demonstrated" and skill not in denied
        key = decision_key(skill, evidence)
        decision = decisions.setdefault(key, {})
        decision.setdefault("decision", "Needs review")
        decision.setdefault("correction", "")
        decision["skill"] = skill
        with st.container(border=True, key=f"skill_card_{key}"):
            st.subheader(skill)
            st.caption("Evidence of this skill in your account" if demonstrated else "Possible strength · needs more evidence")
            with st.container(key=f"np_skill_evidence_{key}"):
                for citation in (evidence, *entry.get("supporting_evidence", [])):
                    action = next((turn for turn in transcript if turn["content"] == citation
                                   and turn.get("source") in {"athletic_followup_option", "guided_followup_option"}), None)
                    if action:
                        st.text(f'{action.get("behavior", "Follow-up")} · Selected action: {citation}')
                    else:
                        st.text(f'“{citation}”')
                if entry.get("reason"):
                    st.caption(entry["reason"])
            options = ("Needs review", "Confirm", "Reject", "Clarify") if demonstrated else (
                "Needs review", "Reject", "Clarify"
            )
            if decision["decision"] not in options:
                decision["decision"] = "Needs review"
            decision["decision"] = st.radio(
                f"Review {skill}", options, index=options.index(decision["decision"]),
                horizontal=True, key=f"skill_decision_{key}_{demonstrated}", label_visibility="collapsed",
            )
            if decision["decision"] in {"Reject", "Clarify"}:
                if decision["decision"] == "Clarify":
                    st.caption("Add what you personally did or correct the quote. A new assessment can leave the skill unconfirmed.")
                decision["correction"] = st.text_input(
                    f"Correction or clarification for {skill} (optional)",
                    value=decision["correction"], max_chars=500, key=f"skill_note_{key}",
                )
                decision["denied"] = st.checkbox(
                    "I did not demonstrate this skill", value=decision.get("denied", False),
                    key=f"skill_denied_{key}",
                )
                if decision["decision"] == "Clarify" and decision["correction"].strip() and not decision["denied"]:
                    note = decision["correction"].strip()
                    if decision.get("last_review") != note and st.button(f"Reassess {skill}", key=f"reassess_{key}"):
                        try:
                            replacement = _reevaluate_skill(skill, note, transcript)
                        except (OpenAIError, ValueError):
                            st.warning("Reassessment is unavailable. Your correction is saved.")
                        else:
                            decision["last_review"] = note
                            if replacement and not explicitly_denied(
                                [{"role": "user", "content": note}], [skill]
                            ):
                                origin = decisions[decision_key(original["skill"], original["evidence"])]
                                origin["replacement"] = replacement
                                decisions[decision_key(skill, replacement["evidence"])] = {
                                    "decision": "Needs review", "correction": note, "skill": skill,
                                    "last_review": note,
                                }
                                st.rerun()
                    if decision.get("last_review") == note:
                        st.info("This skill remains unconfirmed. Review the supporting evidence before confirming.")
    current = _matching_profile(state, active, decisions)
    state.confirmed_skills = list(current["confirmed"])
    state.active_skill_evidence = active
    if state.get("workspace_skill_review"):
        applied = state.get("career_applied_profile")
        if applied is not None and reasoning_fingerprint(current) != reasoning_fingerprint(applied):
            state.workspace_pending_refresh = True
        left, right = footer_columns()
        if left.button("Back to My Profile", width="stretch"):
            state.workspace_view = "skills"
            state.pop("workspace_skill_review", None)
            _go(state, "workspace")
        if right.button("Refresh recommendations" if applied is not None else "See recommendations",
                        type="primary", width="stretch"):
            state.pop("workspace_skill_review", None)
            state.pop("workspace_pending_review", None)
            state.pop("workspace_pending_refresh", None)
            _go(state, "careers")
    elif state.get("workspace_pending_review"):
        left, right = footer_columns()
        if left.button("Back", width="stretch"):
            _go(state, "drivers")
        if right.button("Discover careers", width="stretch", type="primary"):
            state.pop("workspace_pending_review", None)
            state.pop("workspace_pending_refresh", None)
            _go(state, "careers")
    else:
        _navigation(state, "drivers", "careers", "Discover careers")


def show_careers():
    show_career_canvas()
    with st.container(key="np_stage_five"):
        _show_careers()


def _show_careers():
    state = st.session_state
    if state.get("workspace_pending_review") and state.get("career_applied_profile") is None:
        start_skill_review(state)
        st.rerun()
    entries = state.get("active_skill_evidence", state.get("skill_review", {}).get("evidence", []))
    decisions = state.get("skill_decisions", {})
    profile = _matching_profile(state, entries, decisions)
    applied = state.get("career_applied_profile")
    if state.get("workspace_pending_refresh") and applied is not None:
        profile = applied
    else:
        if applied is None:
            state.pop("workspace_pending_refresh", None)
        state.career_applied_profile = deepcopy(profile)
    evidence = profile["confirmed"]
    interests = profile["work_interests"]
    topics = profile["outside_interests"]
    matcher = _career_matcher()
    feedback = state.setdefault("career_feedback", {})
    hidden = {index for index, reaction in feedback.items() if reaction == "Not for me"}
    education = profile["education"]
    limit = state.get("readiness_display_limit", 3)
    engine = _decision_engine()
    fingerprint = reasoning_fingerprint(profile)
    retry_after = state.get("career_hypotheses_retry_after")
    entering = not state.get("career_stage_active")
    state.career_stage_active = True
    if state.get("career_reasoning_profile") != fingerprint or (
        entering and retry_after and time.monotonic() >= retry_after
    ):
        request_status = {}
        with st.spinner("Considering your experience and interests…"):
            state.career_hypotheses = propose_careers(engine, profile, request_status=request_status)
        state.career_reasoning_profile = fingerprint
        state.pop("career_matches_cache", None)
        state.career_hypotheses_retry_after = (
            time.monotonic() + 60 if request_status.get("outcome") in {"failed", "invalid_response"} else None
        )
    cache_key = (fingerprint, limit, frozenset(hidden))
    cached = state.get("career_matches_cache")
    if cached and cached[0] == cache_key:
        matches = cached[1]
    else:
        hypotheses = state.career_hypotheses
        assessments = {}
        baseline = engine.recommend(
            evidence, interests, topics, education, limit=limit + 1, excluded=hidden,
            additional_indices=[index for index, *_ in hypotheses], assessments=assessments, profile=profile,
        )
        expanded = evaluate_hypotheses(engine, hypotheses, assessments)
        matches = merge_recommendations(baseline, expanded, hidden, matcher.careers[CODE])
        state.career_matches_cache = (cache_key, matches)
        if logger.isEnabledFor(logging.INFO):
            logger.info("Career reranked: %s", {group: [matcher.careers.at[row[0], "Title"] for row in rows]
                                              for group, rows in expanded.items()})
            logger.info("Career displayed (title, agent cited): %s", {
                group: [(matcher.careers.at[row[0], "Title"], row[2] is not None) for row in rows[:limit]]
                for group, rows in matches.items()
            })
    render_career_groups(matches, limit, matcher.careers, profile, feedback)
