"""Curated branches for self-reported athletic behavior. No skill assignments."""

from dataclasses import dataclass
from hashlib import sha256


BEHAVIORAL_TAXONOMY = {
    "analysis": "Analytical reasoning and pattern recognition",
    "strategy": "Strategic planning and evaluating alternatives",
    "experimentation": "Creative problem-solving and experimentation",
    "communication": "Communication and persuasion",
    "awareness": "Collaboration and interpersonal awareness",
    "coordination": "Coordination and organizing work",
    "teaching": "Teaching, mentoring, and developing others",
    "initiative": "Initiative and ownership",
    "adaptability": "Adaptability and decisions under pressure",
    "monitoring": "Progress monitoring and continuous improvement",
}


@dataclass(frozen=True)
class Answer:
    id: str
    label: str
    behavioral_signals: tuple[str, ...]


@dataclass(frozen=True)
class Branch:
    category: str
    question: str
    facets: tuple
    answers: tuple[Answer, ...]

    @property
    def options(self):
        return tuple(answer.label for answer in self.answers)


STRATEGY = "Strategy & Analysis"
TEAM = "Communication & Teamwork"
INITIATIVE = "Leadership & Initiative"
GROWTH = "Discipline & Personal Growth"
EXECUTION = "Execution & Adaptability"


def _branch(category, question, facets, *answers):
    return Branch(category, question, tuple(facets.split()), tuple(
        Answer(answer_id, label, tuple(tags.split("+"))) for answer_id, label, tags in answers
    ))


LIBRARY = {
    "Analyzing game film": _branch(STRATEGY, "When you reviewed film, what did you do with what you noticed?", "observation interpretation tactics teaching",
        ("film_pattern", "Spotted recurring patterns in opponents’ play", "analysis"),
        ("film_alternatives", "Compared two possible responses to the same pattern", "strategy"),
        ("film_recommend", "Suggested a tactical adjustment based on film", "communication+strategy"),
        ("film_clips", "Used clips to explain a technique to teammates", "teaching+communication"),
        ("film_verify", "Checked later footage to see if an adjustment helped", "monitoring+experimentation"),
    ),
    "Studying opponents": _branch(STRATEGY, "How did you turn what you noticed about an opponent into preparation?", "observation interpretation tactics",
        ("opponents_tendencies", "Identified recurring formations or tendencies", "analysis"),
        ("opponents_exception", "Flagged a situation where their usual pattern changed", "analysis"),
        ("opponents_comparison", "Compared how opponents responded to different tactics", "strategy"),
        ("opponents_share", "Used a specific example to explain what teammates could prepare for", "communication+strategy"),
    ),
    "Adjusting tactics": _branch(STRATEGY, "What did you do when the original tactic stopped working?", "tactics decisions evaluation",
        ("tactics_positioning", "Changed positioning after seeing a recurring weakness", "adaptability+analysis"),
        ("tactics_options", "Weighed more than one viable response", "strategy"),
        ("tactics_test_change", "Suggested a change and checked how it worked", "experimentation+monitoring"),
        ("tactics_tradeoff", "Explained the trade-off behind a change I suggested", "communication+strategy"),
    ),
    "Testing new approaches": _branch(STRATEGY, "What did you do to test a different approach in practice or competition?", "experiment evaluation decisions",
        ("test_trial", "Tried more than one approach under similar conditions", "experimentation"),
        ("test_metric", "Picked a result to compare before trying the change", "monitoring"),
        ("test_isolate", "Changed one element at a time", "experimentation"),
        ("test_decide", "Kept, changed, or dropped the approach based on what I observed", "monitoring+adaptability"),
    ),
    "Evaluating performance": _branch(STRATEGY, "What did you compare when evaluating performance?", "evaluation observation teaching",
        ("evaluate_target", "Compared performance with a specific goal", "monitoring"),
        ("evaluate_mistakes", "Looked for recurring mistakes across sessions", "analysis"),
        ("evaluate_separate", "Separated execution problems from the game outcome", "analysis"),
        ("evaluate_explain", "Shared an example to explain what could improve", "communication+teaching"),
    ),
    "Giving feedback": _branch(TEAM, "How did you make feedback useful to a teammate?", "teaching observation communication",
        ("feedback_actionable", "Pointed to a specific action they could change", "communication"),
        ("feedback_demonstrate", "Demonstrated the adjustment", "teaching"),
        ("feedback_adjust", "Changed my explanation when the first one did not help", "teaching+adaptability"),
        ("feedback_verify", "Checked whether the feedback improved the next attempt", "monitoring+teaching"),
    ),
    "Explaining techniques": _branch(TEAM, "What did you do to help someone understand a technique?", "teaching communication adaptation",
        ("explain_demonstrate", "Demonstrated a technique to a teammate", "teaching"),
        ("explain_steps", "Broke a movement into manageable steps", "teaching"),
        ("explain_adjust", "Changed an explanation after observing confusion", "teaching+awareness"),
        ("explain_observe", "Observed a practice attempt and gave specific feedback", "monitoring+teaching"),
    ),
    "Coordinating teammates": _branch(TEAM, "What did you do to help teammates stay coordinated?", "coordination planning communication",
        ("coordinate_schedule", "Scheduled a practice and communicated when it would happen", "coordination"),
        ("coordinate_assign", "Helped divide tasks based on what teammates did well", "coordination+awareness"),
        ("coordinate_update", "Updated the group when plans changed", "communication+adaptability"),
        ("coordinate_dependencies", "Checked where one person’s task depended on another’s", "coordination+strategy"),
        ("coordinate_clarify", "Cleared up confusion about who was doing what", "communication+coordination"),
        ("coordinate_followthrough", "Checked which tasks still needed someone to finish them", "monitoring+coordination"),
    ),
    "Resolving disagreements": _branch(TEAM, "What did you personally do to help resolve a disagreement?", "conflict listening decisions",
        ("disagree_listen", "Listened to different accounts before suggesting a solution", "awareness"),
        ("disagree_restate", "Restated what each person needed", "communication+awareness"),
        ("disagree_compromise", "Proposed a compromise the group could try", "awareness+strategy"),
        ("disagree_followup", "Checked whether the agreement worked afterward", "monitoring+awareness"),
    ),
    "Communicating under pressure": _branch(TEAM, "How did you communicate when time was limited?", "communication pressure coordination",
        ("pressure_priority", "Relayed the most urgent information first", "adaptability+communication"),
        ("pressure_signal", "Used a short signal teammates could act on", "communication"),
        ("pressure_verify", "Checked that the message had been understood", "awareness+communication"),
        ("pressure_reword", "Changed my wording when the situation shifted", "adaptability+communication"),
    ),
    "Receiving feedback": _branch(TEAM, "How did you act on feedback you received?", "listening adaptation evaluation",
        ("receive_clarify", "Asked for an example to understand the feedback", "awareness"),
        ("receive_test", "Tested a change during practice", "experimentation"),
        ("receive_compare", "Compared different ways to apply the feedback", "strategy"),
        ("receive_verify", "Checked back to see whether the adjustment helped", "monitoring"),
    ),
    "Mentoring teammates": _branch(INITIATIVE, "What did you do to help a teammate improve on their own?", "teaching feedback support",
        ("mentor_show", "Showed a newer player how to practice a technique", "teaching"),
        ("mentor_review", "Reviewed a teammate’s performance before offering feedback", "analysis+teaching"),
        ("mentor_drill", "Set up a drill so they could try one specific adjustment", "teaching+experimentation"),
        ("mentor_followup", "Followed up after they tried it independently", "teaching+monitoring"),
    ),
    "Organizing extra practice": _branch(INITIATIVE, "What did you take responsibility for when organizing practice?", "planning coordination initiative",
        ("extra_schedule", "Found a time that worked for several teammates", "coordination"),
        ("extra_drill", "Chose drills for a specific skill need", "strategy+teaching"),
        ("extra_resources", "Arranged equipment or space", "coordination"),
        ("extra_adjust", "Changed the plan when attendance or resources shifted", "adaptability+coordination"),
    ),
    "Taking initiative": _branch(INITIATIVE, "What did you do when you noticed something needed attention?", "initiative planning decisions",
        ("initiative_own", "Noticed an unassigned task and handled it", "initiative"),
        ("initiative_suggest", "Proposed a change to fix a recurring problem", "initiative+strategy"),
        ("initiative_start", "Started a practice activity others could join", "initiative+coordination"),
        ("initiative_finish", "Checked back to make sure the task was finished", "initiative+monitoring"),
    ),
    "Contributing without a title": _branch(INITIATIVE, "What did you personally contribute without a formal role?", "initiative support coordination",
        ("contribute_own", "Took responsibility for a task the group needed done", "initiative"),
        ("contribute_practice", "Helped a teammate practice outside scheduled sessions", "teaching"),
        ("contribute_share", "Shared information that helped teammates coordinate", "communication+coordination"),
        ("contribute_setup", "Prepared equipment or space so others could get started", "coordination+initiative"),
    ),
    "Supporting teammates": _branch(INITIATIVE, "What kind of support did you provide?", "support listening teaching",
        ("support_ask", "Asked what a teammate needed and listened to their response", "awareness"),
        ("support_practice", "Practiced alongside someone who wanted extra repetitions", "awareness"),
        ("support_steps", "Helped a teammate break a difficult task into steps", "teaching"),
        ("support_routine", "Helped someone rejoin a routine after a setback", "awareness+adaptability"),
    ),
    "Setting training goals": _branch(GROWTH, "How did you turn a training goal into action?", "planning monitoring evaluation",
        ("goals_measure", "Chose a concrete progress measure", "monitoring"),
        ("goals_milestones", "Broke the goal into shorter training milestones", "strategy"),
        ("goals_adjust", "Compared progress against the goal and adjusted it", "monitoring+adaptability"),
        ("goals_schedule", "Revised the schedule when a milestone was missed", "coordination+adaptability"),
    ),
    "Tracking progress": _branch(GROWTH, "How did you use what you tracked to decide what to practice next?", "monitoring evaluation interpretation",
        ("track_record", "Recorded a measure across several sessions", "monitoring"),
        ("track_pattern", "Looked across sessions for a pattern in what was holding me back", "analysis"),
        ("track_compare", "Compared results before and after a change", "monitoring+experimentation"),
        ("track_adjust", "Used what I tracked to revise training", "adaptability+monitoring"),
    ),
    "Balancing commitments": _branch(GROWTH, "What did you do when training competed with other commitments?", "planning priorities decisions",
        ("balance_plan", "Planned how to balance training with school or work", "strategy"),
        ("balance_schedule", "Rescheduled tasks around a fixed deadline", "coordination"),
        ("balance_prioritize", "Chose what to prioritize when I could not do everything", "strategy"),
        ("balance_revise", "Revised my schedule after checking what was slipping", "monitoring+adaptability"),
    ),
    "Responding to setbacks": _branch(GROWTH, "What did you do when things weren’t going as planned?", "adaptation monitoring recovery",
        ("setback_change", "Changed my training approach", "adaptability"),
        ("setback_ask", "Asked for feedback on what to change", "awareness"),
        ("setback_plan", "Created a recovery or improvement plan", "strategy"),
        ("setback_help", "Helped teammates adapt to the setback", "awareness+adaptability"),
        ("setback_track", "Tracked what was and wasn’t working", "monitoring"),
        ("setback_persist", "Stayed consistent with a revised routine", "initiative"),
    ),
    "Practicing independently": _branch(GROWTH, "How did you decide what to work on by yourself?", "initiative monitoring learning",
        ("independent_target", "Selected a specific technique to improve", "initiative"),
        ("independent_isolate", "Designed repetitions to isolate the problem", "experimentation"),
        ("independent_adjust", "Recorded results and adjusted what I practiced", "monitoring+adaptability"),
        ("independent_example", "Found an example and tested it during practice", "experimentation"),
    ),
    "Learning new techniques": _branch(GROWTH, "What did you do when a technique was new to you?", "learning experiment evaluation",
        ("learn_steps", "Broke the technique into smaller parts", "strategy"),
        ("learn_compare", "Compared demonstrations or instructions", "analysis"),
        ("learn_isolate", "Practiced a weak step in isolation", "experimentation"),
        ("learn_verify", "Checked which variation worked best for me", "monitoring"),
    ),
    "Making quick decisions": _branch(EXECUTION, "What did you personally do when you had to decide quickly?", "pressure decisions observation",
        ("quick_cue", "Used a cue I had practiced recognizing", "analysis+adaptability"),
        ("quick_risk", "Weighed an immediate risk against a possible benefit", "strategy+adaptability"),
        ("quick_update", "Adjusted my response as new information appeared", "adaptability"),
        ("quick_reversible", "Chose an option I could reverse if the situation changed", "strategy+adaptability"),
    ),
    "Responding to unexpected changes": _branch(EXECUTION, "What was your part in responding when the plan changed suddenly?", "adaptation pressure coordination",
        ("unexpected_cover", "Helped agree who would cover a task after the change", "coordination+adaptability"),
        ("unexpected_alternative", "Chose a workable alternative with available resources", "adaptability+strategy"),
        ("unexpected_communicate", "Communicated the revised plan so others could act", "communication"),
        ("unexpected_review", "Reviewed afterward which parts of the response worked", "monitoring"),
    ),
    "Coordinating complex plays": _branch(EXECUTION, "What was your contribution to coordinating a play?", "coordination communication monitoring",
        ("play_confirm", "Confirmed timing or responsibilities before execution", "coordination"),
        ("play_cue", "Watched for a cue that triggered the next action", "analysis"),
        ("play_alert", "Alerted teammates when timing or positioning shifted", "communication+adaptability"),
        ("play_review", "Reviewed where coordination broke down afterward", "analysis+coordination"),
    ),
    "Managing preparation": _branch(EXECUTION, "How did you make sure you were ready to perform?", "planning monitoring priorities",
        ("prep_checklist", "Used a checklist to prepare equipment or information", "coordination"),
        ("prep_contingency", "Planned for likely changes before competition", "strategy"),
        ("prep_verify", "Checked that a preparation step was complete", "monitoring"),
        ("prep_revise", "Reworked preparation after noticing a repeated issue", "monitoring+adaptability"),
    ),
    "Following a detailed game plan": _branch(EXECUTION, "What did you do to carry out a detailed plan?", "execution monitoring adaptation",
        ("plan_rehearse", "Practiced the sequence beforehand", "strategy"),
        ("plan_audit", "Checked my actions against a specific cue or requirement", "monitoring"),
        ("plan_flag", "Noticed when we were deviating from the plan", "analysis"),
        ("plan_adjust", "Changed one part of the plan to fit a new situation", "adaptability"),
    ),
    "Learning from mistakes": _branch(EXECUTION, "What did you do between a mistake and your next attempt?", "evaluation learning adaptation",
        ("mistakes_review", "Reviewed what happened before selecting an adjustment", "analysis"),
        ("mistakes_control", "Separated what I could change from what I could not", "strategy"),
        ("mistakes_test", "Tested a correction in practice", "experimentation"),
        ("mistakes_track", "Tracked whether the same mistake happened again", "monitoring"),
    ),
}
CATEGORIES = tuple(dict.fromkeys(branch.category for branch in LIBRARY.values()))
CATEGORY_LABELS = {**{category: category for category in CATEGORIES}, GROWTH: "Discipline & Growth"}


def select_branches(behaviors, limit=4):
    """Prefer rich branches that add distinct evidence dimensions."""
    pending = list(dict.fromkeys(label for label in behaviors if label in LIBRARY))
    chosen, covered, categories = [], set(), set()
    while pending and len(chosen) < limit:
        def value(label):
            branch = LIBRARY[label]
            overlap = len(covered.intersection(branch.facets))
            return 2 * (len(branch.facets) - overlap) - 2 * overlap + (branch.category not in categories)
        best = max(pending, key=value)
        if chosen and not set(LIBRARY[best].facets).difference(covered):
            break
        if value(best) < 0:
            break
        chosen.append(best)
        covered.update(LIBRARY[best].facets)
        categories.add(LIBRARY[best].category)
        pending.remove(best)
    return chosen


def selected_answers(label, response):
    """Resolve IDs and retain the exact wording the athlete selected."""
    by_id = {answer.id: answer for answer in LIBRARY[label].answers}
    by_label = {answer.label: answer for answer in by_id.values()}
    ids = response.get("answer_ids", ())
    answers = []
    for i, text in enumerate(response.get("choices", ())):
        answer = by_id.get(ids[i]) if i < len(ids) else by_label.get(text)
        if answer:
            answers.append(Answer(answer.id, text, answer.behavioral_signals))
        else:
            legacy_id = "legacy_" + sha256(f"{label}\n{text}".encode()).hexdigest()[:16]
            answers.append(Answer(legacy_id, text, ()))
    return answers


def available_answers(label, response):
    saved = {answer.id: answer for answer in selected_answers(label, response)}
    current = [saved.pop(answer.id, answer) for answer in LIBRARY[label].answers]
    return [*current, *saved.values()]


def athletic_records(behaviors, responses):
    records = []
    for label in behaviors:
        branch = LIBRARY[label]
        response = responses.get(label, {})
        answers = selected_answers(label, response)
        options = [answer.label for answer in answers]
        detail = response.get("detail", "").strip()
        records.append({
            "category": branch.category, "behavior": label, "source": "athlete_selection",
            "question": branch.question if response.get("asked") else None,
            "selected_actions": options,
            "structured_actions": [
                {"answer_id": answer.id, "behavioral_signals": list(answer.behavioral_signals)}
                for answer in answers
            ],
            "optional_text": detail,
            "uncertainty": None if options or detail else "Broad behavior without action detail",
        })
    return records


def evidence_turns(records):
    turns = []
    for record in records:
        context = {key: record[key] for key in ("category", "behavior")}
        turns.append({"role": "user", "content": record["behavior"], "source": "athletic_behavior_label", **context})
        metadata = record.get("structured_actions", ())
        turns.extend(
            {"role": "user", "content": action, "source": "athletic_followup_option", **context,
             "question": record["question"], **(metadata[i] if i < len(metadata) else {})}
            for i, action in enumerate(record["selected_actions"])
        )
        if record["optional_text"]:
            turns.append({"role": "user", "content": record["optional_text"], "source": "athletic_followup_text", **context})
    return turns


def interpret_saved_turns(turns):
    """Recognize exact older option text without guessing what the athlete meant."""
    interpreted = []
    for turn in turns:
        label = turn.get("behavior")
        if (turn.get("source") == "athletic_followup_option" and "answer_id" not in turn
                and label in LIBRARY):
            answer, = selected_answers(label, {"choices": [turn["content"]]})
            turn = {**turn, "answer_id": answer.id, "behavioral_signals": list(answer.behavioral_signals)}
        interpreted.append(turn)
    return interpreted


FOLLOWUP_BUDGET = 4


def guided_branches(category, choices, plan, responses):
    """Keep saved questions and choose additional prompts for distinct contributions."""
    selected = set(choices)
    pinned = [label for label in plan.get(category, ()) if label in selected]
    other = [label for group, labels in plan.items() if group != category for label in labels]
    # Keep one slot available for Execution even when earlier dimensions offer several prompts.
    limit = FOLLOWUP_BUDGET - (category != EXECUTION and not plan.get(EXECUTION))
    available = limit - len(other) - len(pinned)
    covered = {
        facet for label in other if responses.get(label, {}).get("choices") or responses.get(label, {}).get("detail")
        for facet in LIBRARY[label].facets
    }
    for label in pinned:
        covered.update(LIBRARY[label].facets)

    def strength(label):
        branch = LIBRARY[label]
        signals = {signal for answer in branch.answers for signal in answer.behavioral_signals}
        return -len(branch.facets), -len(signals), min(answer.id for answer in branch.answers)

    candidates = selected.difference(pinned)
    for _ in range(available):
        novelty_floor = 2 if pinned else 1
        distinct = {label: set(LIBRARY[label].facets) - covered for label in candidates}
        eligible = [label for label, facets in distinct.items() if len(facets) >= novelty_floor]
        if not eligible:
            break
        label = min(eligible, key=lambda label: (-len(distinct[label]), *strength(label)))
        pinned.append(label)
        candidates.remove(label)
        covered.update(LIBRARY[label].facets)
    return pinned
