"""Session transitions and edits shared by the workspace and discovery."""

from hashlib import sha256
from uuid import uuid4

from profile_skills import decision_key

CATEGORIES = {
    "Athletic": "reported_detail",
    "Academic": "reported_education",
    "Professional": "reported_other",
    "Other": "reported_other",
}
SOURCE_CATEGORY = {
    "reported_behavior": "Athletic", "reported_detail": "Athletic",
    "athletic_behavior_label": "Athletic",
    "athletic_followup_option": "Athletic", "athletic_followup_text": "Athletic",
    "guided_followup_option": "Athletic", "reported_education": "Academic",
    "reported_other": "Other", "confirmed_resume": "Professional",
}
VIEWS = ("overview", "experiences", "skills", "saved", "actions", "identity")


def navigate_home(state):
    stage = state.get("onboarding_stage", "home")
    if stage == "workspace":
        stage = state.get("workspace_return_stage", "home")
    if stage != "home":
        state["home_resume_stage"] = stage
    state["onboarding_stage"] = "home"


def resume_from_home(state):
    state["onboarding_stage"] = state.get("home_resume_stage", "starting_point")


def open_workspace(state, view="overview"):
    stage = state.get("onboarding_stage", "home")
    if stage == "experiences" and state.pop("workspace_guided_experience", False):
        view = "experiences"
    elif stage != "workspace":
        state["workspace_return_stage"] = state.get("home_resume_stage", stage) if stage == "home" else stage
    state["workspace_view"] = view
    state["onboarding_stage"] = "workspace"


def continue_discovery(state):
    stage = state.get("workspace_return_stage", "home")
    if state.get("career_applied_profile") is not None:
        stage = "careers"
    elif stage == "home":
        stage = "starting_point"
    elif stage == "careers" and state.get("workspace_pending_review"):
        start_skill_review(state)
        return
    if stage == "skills" and state.get("workspace_pending_review"):
        start_skill_review(state)
        return
    state["onboarding_stage"] = stage


def start_skill_review(state):
    state["workspace_skill_review"] = True
    state["onboarding_stage"] = "skills"


def experience_category(turn):
    if turn.get("role") != "user" or turn.get("skipped") or not turn.get("content"):
        return None
    return turn.get("workspace_category") or SOURCE_CATEGORY.get(turn.get("source"))


def _turn_key(turn):
    return sha256(f'{turn.get("source")}\n{turn.get("behavior", "")}\n{turn["content"]}'.encode()).hexdigest()


def preserve_workspace_turns(previous, generated):
    removed = previous.get("workspace_removed_turns", set())
    saved = [turn for turn in previous.get("conversation", []) if turn.get("workspace_category")]
    if not removed and not saved:
        return generated
    saved_text = {(turn["source"], turn["content"]) for turn in saved}
    return [turn for turn in generated if _turn_key(turn) not in removed
            and (turn.get("source"), turn["content"]) not in saved_text] + saved


def finish_guided_workspace_experience(state, previous, current):
    before = previous.get("conversation", [])
    after = current["conversation"]
    if before != after:
        remaining = {turn["content"] for turn in after if experience_category(turn)}
        for turn in before:
            if experience_category(turn) and turn["content"] not in remaining:
                _invalidate_evidence(state, turn["content"], after)
        state["workspace_pending_review"] = True
    if before != after or previous.get("athletic_enjoyment_preferences") != current["athletic_enjoyment_preferences"]:
        state["workspace_pending_refresh"] = True
    state.pop("workspace_guided_experience", None)
    state["workspace_view"] = "experiences"
    state["onboarding_stage"] = "workspace"


def update_experience(state, category=None, content="", *, index=None, remove=False, resume=False):
    content = content.strip()[:1200] if isinstance(content, str) else ""
    if not remove and (not isinstance(category, str) or category not in CATEGORIES or not content):
        return False
    profile = state.setdefault("experience_profile", {})
    turns = profile.setdefault("conversation", [])
    original = None
    if index is not None:
        if type(index) is not int or not 0 <= index < len(turns) or not experience_category(turns[index]):
            return False
        original = turns[index]
        if not remove and original["content"] == content and experience_category(original) == category:
            return False
    if remove and original is None:
        return False
    source = None if remove else "confirmed_resume" if resume else CATEGORIES[category]
    if index is None and any(turn["content"] == content and experience_category(turn) == category for turn in turns):
        return False
    if original and not original.get("workspace_category"):
        profile.setdefault("workspace_removed_turns", set()).add(_turn_key(original))
    if remove:
        del turns[index]
    else:
        turn = {"role": "user", "content": content, "source": source, "workspace_category": category}
        if index is None:
            turns.append(turn)
        else:
            turns[index] = turn
    if original and original["content"] != content:
        _invalidate_evidence(state, original["content"], turns)
    state["workspace_pending_review"] = True
    state["workspace_pending_refresh"] = True
    return True


def _invalidate_evidence(state, removed_text, turns):
    remaining = [turn["content"] for turn in turns if experience_category(turn)
                 and turn.get("source") != "athletic_behavior_label"]
    decisions = state.get("skill_decisions", {})

    def still_supported(entry):
        citations = [entry["evidence"], *entry.get("supporting_evidence", [])]
        if any(text in removed_text and not any(text in other for other in remaining) for text in citations):
            key = decision_key(entry["skill"], entry["evidence"])
            if key in decisions:
                decisions[key]["decision"] = "Needs review"
                state.pop(f"skill_decision_{key}_True", None)
            return False
        return True

    if "active_skill_evidence" in state:
        state["active_skill_evidence"] = [entry for entry in state["active_skill_evidence"] if still_supported(entry)]
        state["confirmed_skills"] = [
            entry["skill"] for entry in state["active_skill_evidence"]
            if decisions.get(decision_key(entry["skill"], entry["evidence"]), {}).get("decision") == "Confirm"
            and entry["skill"] in state.get("confirmed_skills", [])
        ]
    review = state.get("skill_review")
    if review:
        review["evidence"] = [entry for entry in review.get("evidence", []) if still_supported(entry)]


def set_career_interest(state, index, *, group=None):
    feedback = state.setdefault("career_feedback", {})
    groups = state.setdefault("saved_career_assessments", {})
    if feedback.get(index) == "Interested":
        feedback[index] = "Undecided"
        groups.pop(index, None)
    elif feedback.get(index) != "Not for me":
        feedback[index] = "Interested"
        groups[index] = group


def add_action_task(state, text, *, code=None, career=None):
    text = text.strip()[:400] if isinstance(text, str) else ""
    if not text:
        return
    tasks = state.setdefault("career_action_plan", {})
    if code and any(task.get("code") == code and task["text"] == text for task in tasks.values()):
        return
    tasks[uuid4().hex] = {"text": text, "done": False, "code": code, "career": career}
