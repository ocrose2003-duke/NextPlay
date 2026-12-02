"""Evidence gates for career recommendations. The previous rankers remain reproducible."""

from dataclasses import dataclass, replace
import re

import pandas as pd

from career_matching import CODE, task_concepts
from career_readiness import POSTSECONDARY_CERTIFICATES, PATHWAY, READINESS_GROUPS, STARTING, STRETCH, _education_status

GENERIC_SKILLS = {
    "Judgment and Decision Making", "Critical Thinking", "Time Management", "Active Learning",
    "Active Listening", "Reading Comprehension", "Monitoring", "Speaking",
    "Writing", "Complex Problem Solving",
}
WORK_SIGNALS = {
    "Creative problem-solving": ("Thinking Creatively", ()),
    "Analyzing data": ("Analyzing Data or Information", ("data", "statistics", "datasets", "analytics", "statistical")),
    "Working with people": ("Establishing and Maintaining Interpersonal Relationships", ()),
    "Organizing projects": ("Organizing, Planning, and Prioritizing Work", ("schedule", "budgets", "project", "projects", "schedules", "logistics")),
    "Building things": ("Drafting, Laying Out, and Specifying Technical Devices, Parts, and Equipment", ("build", "construct", "assemble", "prototype", "fabricate")),
    "Learning new technologies": ("Working with Computers", ("software", "computers", "computer", "digital", "programming", "database", "applications", "information technology")),
}
TOPIC_SIGNALS = {
    "Technology and games": ("software", "database", "video games", "computers", "computer systems", "web applications", "information technology"),
    "Business and entrepreneurship": ("business strategy", "business plans", "market research", "financial reports", "business operations", "sales", "marketing", "entrepreneurship"),
    "Arts and media": ("graphic design", "illustration", "journalism", "broadcast", "film", "writing", "artwork", "publishing"),
    "Science and nature": ("scientific research", "laboratory", "ecosystems", "wildlife", "conservation", "environmental science"),
    "Community and education": ("students", "teaching", "instruction", "curriculum", "community outreach", "community services"),
    "Health and wellness": ("patients", "clinical", "medical treatment", "health care", "healthcare", "physical therapy"),
}
TECHNICAL = {
    "Programming", "Systems Analysis", "Technology Design", "Science", "Mathematics",
    "Operations Analysis", "Operation and Control", "Equipment Maintenance", "Installation",
    "Repairing", "Troubleshooting", "Quality Control Analysis",
}
# Specialty families use occupational domain, typical preparation and task evidence.
FIELD_SIGNALS = {
    "15": ("computer science", "software", "information technology", "information systems", "computing", "data science", "mathematics"),
    "17": ("engineering", "architecture"),
    "19": ("science", "statistics", "psychology", "economics", "geology", "biology", "chemistry", "physics"),
    "25": ("education", "teaching", "curriculum", "library science"),
    "29": ("nursing", "medicine", "health sciences", "therapy"),
    "31": ("nursing", "health sciences", "therapy"),
}
COMPUTING_CORE = {"Programming", "Systems Analysis", "Troubleshooting", "Technology Design"}
TRANSFER_TASK_TERMS = {
    "Instructing": ("teach", "teaches", "instruct", "instruction", "training", "train",
                    "coach", "coaching", "demonstrate", "explain", "lead groups", "lead activities"),
    "Coordination": ("coordinate", "coordinating", "schedule", "scheduling", "arrange", "organize"),
    "Social Perceptiveness": ("assess needs", "advise", "counsel", "interview", "respond to concerns",
                              "individual needs", "observe", "assess"),
    "Programming": ("software", "programming", "code", "scripts"),
}


@dataclass(frozen=True)
class Decision:
    category: str | None
    work: tuple
    topics: tuple
    transfers: tuple
    bridge_tasks: tuple
    gaps: tuple
    education: str
    preparation: tuple
    next_step: str
    adjacent: str | None = None
    action_tasks: tuple = ()
    relevance: float = 0.0


class CareerDecisionEngine:
    def __init__(self, matcher, training):
        self.matcher = matcher
        self.training = training
        eligible = matcher.eligible
        self.skill_ranks = eligible[list(matcher.skills.values())].rank(pct=True)
        self.work_ranks = {
            name: eligible[f"Activity: {activity}"].rank(pct=True)
            for name, (activity, _) in WORK_SIGNALS.items()
            if f"Activity: {activity}" in eligible
        }
        self.task_text = {
            index: " ".join(f"{row['Description']} {row['Core Tasks']}".casefold().split())
            for index, row in eligible.iterrows()
        }

    @staticmethod
    def action_evidence(profile):
        structured = {turn["content"]: set(turn.get("behavioral_signals", ()))
                      for turn in profile.get("selected_athletic_actions", ())}
        actions = dict.fromkeys([*profile.get("athletic_actions", ()), *profile.get("academic_evidence", ()),
                                *profile.get("other_experience", ()), *profile.get("confirmed", {}).values()])
        return [(text, structured.get(text, set()) | task_concepts(text)) for text in actions]

    def assess(self, index, confirmed, interests, topics, education, *, actions=()):
        role = self.matcher.careers.loc[index]
        text = self.task_text[index]
        work = []
        for interest in interests:
            if interest not in self.work_ranks:
                continue
            activity, markers = WORK_SIGNALS[interest]
            if (self.work_ranks[interest].at[index] >= .76
                and role[f"Activity: {activity}"] >= 3.5
                and (not markers or any(_has(text, marker) for marker in markers))):
                work.append((interest, activity))
        topical = []
        for topic in topics:
            matched = [word for word in TOPIC_SIGNALS.get(topic, ()) if _has(text, word)]
            if matched:
                topical.append((topic, tuple(matched[:3])))
        # Broad creativity/people ratings alone do not make an unrelated field a stretch.
        specific_work = any(name not in {"Creative problem-solving", "Working with people"} for name, _ in work)
        interest_connection = bool(work or topical)
        compelling_interest = bool((work and topical) or specific_work or len(work) >= 2
                                   or any(len(markers) >= 2 for _, markers in topical))
        top = set(str(role["Top Skills"]).split(", "))
        columns = self.matcher.skills
        transfers = tuple(sorted(
            (name for name in confirmed if name in columns and role[columns[name]] >= 3.25
             and (self.skill_ranks.at[index, columns[name]] >= .65 or name in top)),
            key=lambda name: (-role[columns[name]], name),
        ))
        sentences = re.split(r"(?<=\.)\s+", str(role["Core Tasks"]))
        anchors = {}
        for skill in transfers:
            markers = TRANSFER_TASK_TERMS.get(skill, ())
            if markers:
                match = next((task for task in sentences if any(_has(task.casefold(), marker)
                                                                for marker in markers)), None)
                if match:
                    anchors[skill] = match[:240]
        distinctive = {skill for skill in transfers if skill not in GENERIC_SKILLS
                       and (skill in anchors or skill not in TRANSFER_TASK_TERMS)}
        action_tasks = {}
        for quote, tags in actions:
            for task, concepts in self.matcher.task_index[index]:
                for tag in sorted(tags & concepts):
                    action_tasks.setdefault(tag, (quote, task, tag))
        # Broad skills contribute through independent action/task parallels.
        analog = (len(action_tasks) >= 2 and len({row[0] for row in action_tasks.values()}) >= 2
                  and len({row[1] for row in action_tasks.values()}) >= 2)
        bridge = bool(distinctive or (analog and transfers))
        code = role[CODE]
        family = code[:2]
        zone = role["Job Zone"]
        experience = role["Experience Category"]
        training = self.training.get(code)
        education_status, education_text = _education_status(role["Education Category"], education)
        field = f'{education.get("field", "")} {education.get("minor", "")}'.casefold()
        field_fit = any(_has(field, marker) for marker in FIELD_SIGNALS.get(family, ()))
        technical = {name for name in top & TECHNICAL if name in columns
                     and role[columns[name]] >= 3.25 and self.skill_ranks.at[index, columns[name]] >= .75}
        programming = "Programming" in technical
        if family == "15":
            technical = technical & COMPUTING_CORE or technical
        primary = str(role["Description"]).casefold()
        technical_tasks = any(_has(primary, marker) for marker in (
            "optimization", "network modeling", "technical systems", "engineering",
            "install", "installing", "repair", "laboratory", "equipment",
        ))
        specialized = (
            (family in FIELD_SIGNALS and zone >= 4)
            or (family in {"15", "17", "19"} and bool(technical))
            or (technical_tasks and bool(technical))
            or family in {"29", "31", "33"} or code.startswith("43-5031.")
        )
        # Preparation must come from demonstrated activity. A matching major is context only.
        relevant_technical = set(transfers) & technical
        if family == "15" and programming and "Programming" not in confirmed:
            gaps = ("Programming",)
        elif specialized and technical and not relevant_technical:
            gaps = tuple(sorted(technical, key=lambda name: (-role[columns[name]], name))[:3])
        else:
            gaps = ()
        specialty_gap = specialized and (
            (family in {"17", "19"} and (not field_fit or not relevant_technical))
            or (family == "15" and zone >= 4 and not relevant_technical)
            or (family in {"25", "29", "31", "33"} and not field_fit)
            or bool(gaps)
        )
        responsibility = ("Management of Personnel Resources" in top
                          and any(_has(text, marker) for marker in (
                              "supervise", "direct work crews", "direct and coordinate", "supervisory",
                          )))
        supervisor = family == "11" or responsibility or (
            pd.notna(experience) and experience >= 6
            and bool(re.search(r"\b(?:managers?|supervisors?|directors?)\b", role["Title"], re.I))
        )
        distinct_domain = any(_has(primary, marker) for marker in (
            "religious", "denominational", "medical", "clinical", "hospitals",
            "health education", "health care", "healthcare", "public health",
            "child care", "childcare", "care for children",
        ))
        performance_domain = family == "27" and any(
            _has(primary, marker) for marker in ("dance", "dances", "music", "musical performances")
        )
        domain_supported = (
            "Arts and media" in topics if performance_domain
            else not distinct_domain or bool(topical) or field_fit
        )
        if not domain_supported:
            compelling_interest = False
        long_experience = pd.notna(experience) and experience >= 8
        long_training = pd.notna(training) and training >= 6
        prep = []
        if specialized:
            prep.append("Field-specific preparation and any applicable credentials need checking.")
            if field_fit:
                prep.append("Your reported field is related; it does not establish technical proficiency or credentials.")
        if pd.isna(experience):
            prep.append("Typical related work experience is unavailable.")
        elif experience >= 6:
            prep.append("The most common related experience response exceeded one year.")
        if pd.isna(training):
            prep.append("Typical on-the-job or on-site training is unavailable.")
        elif long_training:
            prep.append("The most common response for at least one type of on-site or on-the-job training exceeded one year.")
        if supervisor:
            prep.append("This direction involves management or supervision; check the scope of responsibility expected.")
        attainable = education_status == "aligned" and role["Education Category"] not in {3, 7, 9}
        shorter = pd.notna(experience) and experience <= 5 and pd.notna(training) and not long_training
        people_work = any(name == "Working with people" for name, _ in work)
        faith_specific = _has(primary, "religious") or _has(primary, "denominational")
        contextual_fit = domain_supported or (people_work and not faith_specific and not performance_domain)
        relevant = contextual_fit and (compelling_interest or (analog and (interest_connection or transfers))
                                       or (distinctive and (interest_connection or not interests and not topics)))
        if actions and specialty_gap and family in {"17", "19", "25", "29", "31", "33"}:
            # Practicing a broadly analogous process does not establish interest in
            # an unrelated specialty, including roles that merely mention software.
            domain_topic = {"17": "Science and nature", "19": "Science and nature",
                            "25": "Community and education", "29": "Health and wellness",
                            "31": "Health and wellness"}.get(family)
            relevant = relevant and bool(field_fit or relevant_technical
                                         or any(name == domain_topic for name, _ in topical))
        if actions and distinct_domain and supervisor and not field_fit:
            relevant = relevant and any(name in {"Health and wellness", "Community and education"}
                                        for name, _ in topical)
        starting = (relevant and interest_connection and distinctive and bridge and contextual_fit and attainable
                    and shorter and not specialized and not supervisor and zone <= 3)
        # The app does not verify occupation-specific years, so a long typical
        # experience response is a stretch signal rather than a direct bridge.
        pathway = (bridge and contextual_fit and not specialty_gap and not supervisor
                   and not long_training and not long_experience and education_status != "gap"
                   and role["Education Category"] not in POSTSECONDARY_CERTIFICATES)
        if starting:
            category = STARTING
        elif pathway and relevant:
            category = PATHWAY
        elif relevant and (actions or compelling_interest):
            category = STRETCH
        else:
            category = None
        if gaps:
            next_step = f"Explore a small project or introductory training in {gaps[0].lower()}, then compare it with actual role descriptions."
        elif category == STRETCH:
            next_step = "Compare the occupation’s core tasks with related roles that report shorter preparation."
        elif category == PATHWAY and analog:
            next_step = "Try a small project based on one of the occupation’s tasks and check the role-specific preparation employers request."
        else:
            next_step = "Compare the typical tasks with actual role descriptions and check the preparation employers request."
        return Decision(category, tuple(work), tuple(topical), transfers, tuple(anchors.items()),
                        gaps, education_text, tuple(prep), next_step, action_tasks=tuple(action_tasks.values()))

    def recommend(self, confirmed, interests, topics, education, *, limit=3, excluded=(),
                  interest_slots=0, additional_indices=(), assessments=None, profile=None):
        ranked = self.matcher.score(confirmed, interests, topics).drop(index=list(excluded), errors="ignore")
        pool_indices = dict.fromkeys([*ranked.index, *additional_indices])
        actions = self.action_evidence(profile) if profile is not None else ()
        combined = {index: self.assess(index, confirmed, interests, topics, education, actions=actions)
                    for index in pool_indices}
        if profile is not None:
            scores = self.matcher.profile_relevance(ranked, {i: combined[i] for i in ranked.index}, profile)
            ranked["relevance"] = scores
            combined = {index: replace(decision, relevance=float(scores.get(index, 0)))
                        for index, decision in combined.items()}
        if assessments is not None:
            assessments.update(combined)
        decisions = {index: combined[index] for index in ranked.index}
        bridge_options = [index for index, decision in decisions.items()
                          if decision.category in {STARTING, PATHWAY} and (decision.work or decision.topics)
                          and self.matcher.careers.at[index, "Job Zone"] <= 3
                          and pd.notna(self.matcher.careers.at[index, "Experience Category"])
                          and self.matcher.careers.at[index, "Experience Category"] <= 6]
        groups = {}
        for category in READINESS_GROUPS:
            candidates = [index for index, decision in decisions.items() if decision.category == category]
            pool = ranked.loc[candidates]
            selected = []
            if interest_slots and "interests" in pool:
                aligned = [index for index in candidates if decisions[index].work or decisions[index].topics]
                interest_rank = pool.loc[aligned].copy()
                # Reward convergence of specific work and topic signals in the reasoning pool.
                interest_rank["relevance"] = .5 * interest_rank["interests"] + .5 * pd.Series({
                    index: (len(decisions[index].work) + len(decisions[index].topics))
                    / (len(interests) + len(topics)) for index in aligned
                }, dtype=float)
                selected = list(self.matcher.diversify(interest_rank, min(interest_slots, limit)).index)
            selected.extend(self.matcher.diversify(pool.drop(index=selected), limit - len(selected)).index)
            groups[category] = [
                (index, self._add_adjacent(index, decisions, bridge_options)) for index in selected
            ]
        return groups

    def _add_adjacent(self, index, decisions, bridge_options):
        decision = decisions[index]
        if decision.category == STARTING or self.matcher.embeddings is None:
            return decision
        general = {"Creative problem-solving", "Working with people"}
        shared = {name for name, _ in (*decision.work, *decision.topics)} - general
        candidates = [item for item in bridge_options if item != index
                      and shared & {name for name, _ in (*decisions[item].work, *decisions[item].topics)}
                      and self.matcher.careers.at[item, "Job Zone"] < self.matcher.careers.at[index, "Job Zone"]]
        if not candidates:
            return decision
        positions = self.matcher.careers.index.get_indexer(candidates)
        target = self.matcher.careers.index.get_loc(index)
        similarities = self.matcher.embeddings[positions] @ self.matcher.embeddings[target]
        best = similarities.argmax()
        if similarities[best] < .63:
            return decision
        return replace(decision, adjacent=self.matcher.careers.at[candidates[best], "Title"])


def _has(text, phrase):
    return bool(re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", text))
