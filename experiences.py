"""Athletic behavior discovery, with optional résumé and other experience evidence."""

import hashlib
import logging

import streamlit as st
from openai import OpenAIError

from agent import assess_experience, suggest_resume_experiences
from athletic_library import CATEGORY_LABELS, CATEGORIES, LIBRARY, athletic_records, available_answers, evidence_turns, guided_branches
from learning_profile import learning_evidence
from journey_ui import footer_columns
from workspace_state import finish_guided_workspace_experience, preserve_workspace_turns

MAX_RESUME_CONTEXT = 12_000
NONE = "None of these apply"
ATHLETIC_ENJOYMENT_OPTIONS = (
    "Finding patterns and solving problems",
    "Developing strategies and new approaches",
    "Bringing people together toward a goal",
    "Teaching or helping others improve",
    "Organizing plans and making things happen",
    "Trying new ideas and seeing what works",
    "Building my own skills through practice",
    "Performing under pressure",
)
logger = logging.getLogger("nextplay")


def begin_experiences(state):
    state.onboarding_stage = "experiences"


def _review_resume(state):
    resume = state.resume_text[:MAX_RESUME_CONTEXT]
    source = hashlib.sha256(resume.encode()).hexdigest()
    review = state.get("athlete_resume_review")
    if not review or review["source"] != source:
        review = {"source": source, "status": "ready", "items": [], "confirmed": []}
        state.athlete_resume_review = review
    if not resume:
        return []
    if review["status"] == "ready" and st.button("Find experiences in my résumé"):
        review["status"] = "pending"
    if review["status"] == "pending":
        try:
            with st.spinner("Finding experiences in your résumé…"):
                review["items"] = suggest_resume_experiences(resume, state.experience_categories)
            review["status"] = "done"
        except (OpenAIError, ValueError) as error:
            logger.error("NextPlay résumé review failed (%s)", type(error).__name__)
            review["status"] = "error"
    if review["status"] == "error":
        st.warning("Résumé suggestions are unavailable. You can continue without them.")
        if st.button("Retry résumé review"):
            review["status"] = "pending"
            st.rerun()
    elif review["status"] == "done" and not review["items"]:
        st.info("There were no specific excerpts to confirm.")
    if review["items"]:
        st.write("Select only excerpts that accurately describe your own experience.")
        review["confirmed"] = [
            item["quote"] for index, item in enumerate(review["items"])
            if st.checkbox(item["quote"], value=item["quote"] in review["confirmed"],
                           key=f"athlete_resume_{source}_{index}")
        ]
    return review["confirmed"]


def _profile(state):
    return state.setdefault("athletic_evidence", {"behaviors": [], "extra": "", "detail": ""})


def prepare_athletic_enjoyment(state):
    """Enter the last Stage 2 screen, including from sessions saved before it existed."""
    profile = _profile(state)
    profile["step"] = len(CATEGORIES) - 1
    profile.pop("followup", None)
    profile["show_enjoyment"] = True
    state.athletic_enjoyment_completed = False
    profile.setdefault("enjoyment", list(state.get("experience_profile", {}).get(
        "athletic_enjoyment_preferences", [],
    )))


def _clarify(state, turns):
    profile = _profile(state)
    signature = tuple(turn["content"] for turn in turns)
    review = profile.get("clarification")
    if not review:
        if turns and st.button("Get one optional follow-up"):
            review = {"signature": signature, "status": "pending", "choices": [], "detail": ""}
            profile["clarification"] = review
        else:
            return None
    if review["signature"] != signature:
        return None
    if review["status"] == "pending":
        try:
            with st.spinner("Checking whether one detail would help…"):
                decision = assess_experience(
                    turns, category="Athletic experiences",
                    resume_context=state.resume_text[:MAX_RESUME_CONTEXT],
                    quick_choices=True,
                )
            review["decision"] = decision
            review["status"] = "done"
        except (OpenAIError, ValueError) as error:
            logger.error("NextPlay experience review failed (%s)", type(error).__name__)
            review["status"] = "error"
    if review["status"] == "error":
        st.warning("We couldn’t generate a follow-up. Your selections are saved.")
        if st.button("Retry follow-up"):
            review["status"] = "pending"
            st.rerun()
        return None
    decision = review["decision"]
    if not decision["needs_clarification"]:
        st.success("You’ve shared enough detail to move on.")
        return None
    st.text(decision["question"])
    if decision["options"]:
        review["choices"] = st.multiselect(
            "Select only what you actually did (optional)", decision["options"],
            default=review["choices"], key="athlete_clarification_choices",
        )
    review["detail"] = st.text_input(
        "Add a short answer (optional)", value=review["detail"], max_chars=250,
        key="athlete_clarification_detail",
    )
    detail = review["detail"].strip()
    answers = [
        {"role": "user", "content": option, "source": "guided_followup_option"}
        for option in review["choices"]
    ]
    if detail:
        answers.append({"role": "user", "content": detail, "source": "reported_detail"})
    return [{"role": "assistant", "content": decision["question"]}, *answers] if answers else None


CATEGORY_INTROS = (
    "Select all the ways you studied play or adjusted your strategy.",
    "Select all the ways you communicated or worked with teammates.",
    "Select all the ways you stepped in to help.",
    "Select all the ways you built habits or worked to improve.",
    "Select all the ways you prepared, executed a plan, or adapted under pressure.",
)


def _discovery_heading(step):
    with st.container(key="np_discovery_heading"):
        st.header("Your athletic experience", anchor=False)
        dimensions = []
        for index, category in enumerate(CATEGORIES):
            current = ' aria-current="step"' if index == step else ""
            dimensions.append(
                f'<li{current}><span class="np_dimension_index">{index + 1:02}</span> '
                f'<span class="np_dimension_name">{CATEGORY_LABELS[category]}</span></li>'
            )
        st.html(f'<ol class="np_dimensions" aria-label="Athletic experience dimensions">{"".join(dimensions)}</ol>')


def _clear_branch_widgets(state, index):
    state.pop(f"athletic_branch_{index}", None)
    state.pop(f"athletic_other_{index}", None)


def _set_branch_skipped(label, index, skipped):
    state = st.session_state
    _clear_branch_widgets(state, index)
    _profile(state)["responses"][label] = {"asked": True, "skipped": skipped}


def _show_branch(label, response):
    branch = LIBRARY[label]
    index = list(LIBRARY).index(label)
    answers = {answer.label: answer for answer in available_answers(label, response)}
    with st.container(key=f"stage2_question_{index}"):
        st.subheader(branch.question, anchor=False)
        if response.get("skipped"):
            st.caption(f"{label} · Skipped")
            st.button("Reopen follow-up", key=f"stage2_reopen_{index}", type="tertiary",
                      on_click=_set_branch_skipped, args=(label, index, False))
            return
        st.caption(f"{label} · Select any that apply, or skip.")
        selected = st.pills(
            branch.question, (*answers, "Something else"), selection_mode="multi",
            default=[*response.get("choices", []), *(["Something else"] if response.get("other") else [])],
            key=f"athletic_branch_{index}",
            label_visibility="collapsed", width="stretch",
        ) or []
        response["choices"] = [item for item in selected if item in answers]
        response["answer_ids"] = [answers[item].id for item in response["choices"]]
        response["other"] = "Something else" in selected
        response["detail"] = st.text_input(
            f"Something else about {label.lower()} (optional)", value=response.get("detail", ""),
            max_chars=200, key=f"athletic_other_{index}",
        ) if response["other"] else ""
        st.button("Skip follow-up", key=f"stage2_skip_followup_{index}", type="tertiary",
                  on_click=_set_branch_skipped, args=(label, index, True))


def show_experiences():
    with st.container(key="np_discovery"):
        _render_experiences()


def _supplemental_evidence(state, profile, plan, records):
    legacy = [item for item in profile.get("behaviors", []) if item != NONE]
    with st.expander("Add résumé or other experience evidence (optional)"):
        if legacy:
            legacy = st.multiselect(
                "Keep any actions that still apply", legacy,
                default=profile.get("kept_legacy", legacy), key="athletic_legacy_actions",
            )
            profile["kept_legacy"] = legacy
        profile["detail"] = st.text_input(
            "Anything specific you’d like to add? (optional)", value=profile["detail"],
            max_chars=250, key="athlete_behavior_detail",
        )
        confirmed = _review_resume(state)
        areas = [area for area in state.experience_categories if area != "Athletics"]
        if areas:
            st.text(", ".join(areas))
        profile["extra"] = st.text_input(
            "One action you took outside sports (optional)", value=profile["extra"],
            max_chars=250, key="athlete_extra_detail",
        )
        turns = [
            *({"role": "user", "content": behavior, "source": "reported_behavior"} for behavior in legacy),
            *({"role": "user", "content": quote, "source": "confirmed_resume"} for quote in confirmed),
            *({"role": "user", "content": profile[key].strip(), "source": source}
              for key, source in (("detail", "reported_detail"), ("extra", "reported_other"))
              if profile[key].strip()),
        ]
        if not plan and turns:
            turns.extend(_clarify(state, evidence_turns(records) + turns) or [])
    return turns


def _render_experiences():
    state = st.session_state
    profile = _profile(state)
    step = profile.setdefault("step", 0)
    category = CATEGORIES[step]
    last = step == len(CATEGORIES) - 1
    selections = profile.setdefault("selections", {})
    responses = profile.setdefault("responses", {})
    plan = profile.setdefault("branch_plan", {})
    # Sessions and demo fixtures may still store one label per category.
    for group, saved in plan.items():
        if isinstance(saved, str):
            plan[group] = [saved]
    choices = selections.get(category, [])
    if profile.get("show_enjoyment"):
        behaviors = [name for group in CATEGORIES for name in selections.get(group, []) if name in LIBRARY]
        _show_enjoyment(state, profile, athletic_records(behaviors, responses))
        return

    _discovery_heading(step)
    with st.container(key="np_discovery_options"):
        intro, grid = st.columns([2, 3], gap="medium")
        with intro:
            st.html(f'<p class="np_dimension_number" aria-hidden="true">{step + 1:02}</p>')
            st.subheader(CATEGORY_LABELS[category], anchor=False)
            st.write(CATEGORY_INTROS[step])
        with grid, st.container(key="stage2_category"):
            options = [name for name, branch in LIBRARY.items() if branch.category == category]
            choices = st.pills(
                "Which of these have you done?", options, selection_mode="multi", default=choices,
                key=f"athletic_group_{step}", label_visibility="collapsed", width="stretch",
            ) or []
        for removed_label in set(selections.get(category, ())) - set(choices):
            responses.pop(removed_label, None)
            _clear_branch_widgets(state, list(LIBRARY).index(removed_label))
        selections[category] = choices

        previous = plan.get(category, ())
        saved = [label for label in previous if label in choices]
        saved.extend(label for label in choices if label not in previous and responses.get(label, {}).get("asked"))
        if saved:
            plan[category] = saved
        else:
            plan.pop(category, None)
        questions = guided_branches(category, choices, plan, responses)
        if questions:
            # Every displayed question claims its slot, including unanswered questions.
            plan[category] = questions
            with st.container(key="guided_followup_card"):
                for label in questions:
                    response = responses.setdefault(label, {})
                    response["asked"] = True
                    _show_branch(label, response)

    behaviors = [name for group in CATEGORIES for name in selections.get(group, []) if name in LIBRARY]
    records = athletic_records(behaviors, responses)
    if last:
        profile["supplemental_turns"] = _supplemental_evidence(state, profile, plan, records)

    back, skip, forward = footer_columns(skip=True)
    go_back = back.button("Back", key="stage2_back", width="stretch")
    skip_step = skip.button("Skip category", key="stage2_skip", type="tertiary", width="stretch")
    go_forward = forward.button("Continue", key="stage2_continue", type="primary", width="stretch")

    if go_back:
        profile.pop("followup", None)
        if step:
            profile["step"] -= 1
        elif state.pop("workspace_guided_experience", False):
            state.workspace_view = "experiences"
            state.onboarding_stage = "workspace"
        else:
            state.onboarding_stage = "starting_point"
        st.rerun()
    if go_forward or skip_step:
        if skip_step:
            for removed_label in choices:
                responses.pop(removed_label, None)
            selections[category] = []
            plan.pop(category, None)
        profile.pop("followup", None)
        if not last:
            profile["step"] += 1
            st.rerun()
        prepare_athletic_enjoyment(state)
        st.rerun()


def _show_enjoyment(state, profile, records):
    with st.container(key="np_enjoyment"):
        st.html('<p class="np_reflection_label">Stage 02 / Reflection</p>')
        st.header("What did you enjoy most?", anchor=False)
        profile["enjoyment"] = st.multiselect(
            "Thinking about your experience as an athlete, which parts did you find most rewarding?",
            ATHLETIC_ENJOYMENT_OPTIONS,
            default=profile.get("enjoyment", []),
            max_selections=3,
            placeholder="Choose up to three (optional)",
            key="athletic_enjoyment",
        )
    back, skip, forward = footer_columns(skip=True)
    if back.button("Back", key="enjoyment_back", width="stretch"):
        profile.pop("show_enjoyment", None)
        st.rerun()
    skipped = skip.button("Skip", key="enjoyment_skip", type="tertiary", width="stretch")
    from_workspace = state.get("workspace_guided_experience")
    label = "Save athletic experience" if from_workspace else "Continue"
    if forward.button(label, key="enjoyment_continue", type="primary", width="stretch") or skipped:
        if skipped:
            profile["enjoyment"] = []
        education = dict(state.get("education_profile", {}))
        previous = state.get("experience_profile", {})
        transcript = evidence_turns(records)
        supplemental = profile.get("supplemental_turns", []) + learning_evidence(education)
        if from_workspace:
            guided_sources = {"athletic_behavior_label", "athletic_followup_option", "athletic_followup_text"}
            earlier = [turn for turn in previous.get("conversation", []) if turn.get("source") not in guided_sources]
            supplemental = list({(turn.get("role"), turn.get("source"), turn["content"]): turn
                                 for turn in earlier + supplemental}.values())
        transcript += supplemental
        state.experience_profile = {
            "athlete_background": dict(state.get("athlete_background", {})),
            "athletic_records": records,
            "athletic_enjoyment_preferences": list(profile.get("enjoyment", [])),
            "additional_categories": list(state.experience_categories),
            "education": education,
            "conversation": preserve_workspace_turns(previous, transcript),
        }
        if previous.get("workspace_removed_turns"):
            state.experience_profile["workspace_removed_turns"] = previous["workspace_removed_turns"]
        state.athletic_enjoyment_completed = True
        if from_workspace:
            finish_guided_workspace_experience(state, previous, state.experience_profile)
        else:
            state.onboarding_stage = "drivers"
        st.rerun()
