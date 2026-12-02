"""Local, evidence-first career retrieval and diversity reranking."""

from dataclasses import dataclass
from pathlib import Path
import re

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import CountVectorizer

from career_interests import OUTSIDE_INTERESTS

CODE = "O*NET-SOC Code"
ASSET_DIR = Path(__file__).resolve().parent

# O*NET work activities are used for task interests, not employer conditions.
ACTIVITIES = {
    "Creative problem-solving": ("Thinking Creatively", "Making Decisions and Solving Problems"),
    "Analyzing data": ("Analyzing Data or Information",),
    "Working with people": ("Establishing and Maintaining Interpersonal Relationships", "Assisting and Caring for Others"),
    "Organizing projects": ("Organizing, Planning, and Prioritizing Work", "Scheduling Work and Activities"),
    "Building things": ("Handling and Moving Objects", "Drafting, Laying Out, and Specifying Technical Devices, Parts, and Equipment"),
    "Learning new technologies": ("Updating and Using Relevant Knowledge", "Working with Computers"),
}

# Exact vocabulary from descriptions and core tasks can indicate subject matter,
# but these terms are not industry classifications.
TOPIC_TERMS = {
    **OUTSIDE_INTERESTS,
    "Technology and games": "software programming computers games interactive technology",
    "Business and entrepreneurship": "business operations customers entrepreneurship",
}


# Task concepts describe operations and objects, independently of occupation titles.
TASK_PATTERNS = {
    "analysis": r"\b(?:analy[sz]\w*|interpret\w*|identif\w*|compar\w*|research\w*)\b.*?\b(?:data|patterns?|trends?|findings|survey\w*|results|information|records)\b",
    "strategy": r"\b(?:compar\w*|evaluat\w*|weigh\w*|assess\w*|develop\w*|recommend\w*)\b.*?\b(?:alternatives?|approaches|options|strategies|procedures|improvements?)\b",
    "experimentation": r"\b(?:test\w*|experiment\w*|validat\w*|pilot\w*|compar\w*)\b.*?\b(?:changes?|methods?|procedures|approaches|results|corrections?|solutions?|software|programs?|systems?)\b",
    "monitoring": r"\b(?:track\w*|monitor\w*|measur\w*|evaluat\w*|check\w*)\b.*?\b(?:performance|progress|results|effectiveness|outcomes?|indicators?|errors?|changes?|improvements?)\b",
    "coordination": r"\b(?:coordinat\w*|schedul\w*|organiz\w*|assign\w*|arrang\w*)\b.*?\b(?:tasks?|activities|schedules?|resources|responsibilities|staff|teams?|meetings?)\b",
    "teaching": r"\b(?:teach\w*|train\w*|instruct\w*|demonstrat\w*|coach\w*|explain\w*|feedback)\b.*?\b(?:methods?|procedures|techniques|skills|learners|employees|participants|students|staff|workers)\b",
    "communication": r"\b(?:communicat\w*|present\w*|explain\w*|report\w*|relay\w*)\b.*?\b(?:findings|results|recommendations?|information|plans?|updates|instructions)\b",
    "awareness": r"\b(?:listen\w*|consult\w*|interview\w*|assess\w*)\b.*?\b(?:needs|concerns|preferences|participants|stakeholders|customers)\b",
    "programming": r"\b(?:writ\w*|wrote|rewrit\w*|implement\w*|debug\w*|test\w*)\b.*?\b(?:programs?|code|scripts?|python|software applications?)\b",
}
TASK_PATTERNS = {name: re.compile(pattern, re.I) for name, pattern in TASK_PATTERNS.items()}


def task_concepts(text):
    return {name for name, pattern in TASK_PATTERNS.items() if pattern.search(text)}


def occupation_tasks(role):
    return tuple(task.strip() for task in re.split(r"(?<=\.)\s+", str(role["Core Tasks"]))
                 if task.strip() and task != "nan")


@dataclass(frozen=True)
class MatchingWeights:
    skills: float = 0.65
    interests: float = 0.35
    activities: float = 0.75
    diversity: float = 0.12

    def __post_init__(self):
        if self.skills <= 0 or self.interests <= 0:
            raise ValueError("Skill and interest weights must be positive.")
        if not 0 <= self.activities <= 1 or not 0 <= self.diversity <= 1:
            raise ValueError("Activity and diversity weights must be between 0 and 1.")


def skill_columns(careers):
    return {
        name.split(": ", 1)[1]: name for name in careers.columns
        if name.startswith(("Skill: ", "Essential: "))
    }


def load_aligned_embeddings(careers, directory=ASSET_DIR):
    """Verify file metadata, then align vectors to the ranking frame by SOC code."""
    augmented = pd.read_csv(directory / "nextplay_augmented.csv", usecols=[CODE, "Title"])
    lookup = pd.read_csv(directory / "nextplay_embedding_lookup.csv")
    vectors = np.load(directory / "nextplay_embeddings.npy", allow_pickle=False)
    if vectors.ndim != 2 or len(vectors) != len(lookup) or not np.isfinite(vectors).all():
        raise ValueError("Embedding shape or values do not match the lookup.")
    if not all(table[CODE].is_unique for table in (augmented, lookup, careers)):
        raise ValueError("Occupation codes must uniquely identify embedding rows.")
    lookup = lookup.sort_values("Embedding Row").reset_index(drop=True)
    if not np.array_equal(lookup["Embedding Row"], np.arange(len(vectors))):
        raise ValueError("Embedding row numbers must cover the matrix exactly.")
    if not lookup[[CODE, "Title"]].equals(augmented[[CODE, "Title"]]):
        raise ValueError("Lookup order or titles differ from the augmented dataset.")
    aligned = lookup.set_index(CODE).reindex(careers[CODE])
    if aligned["Embedding Row"].isna().any() or aligned["Title"].tolist() != careers["Title"].tolist():
        raise ValueError("Ranking occupations do not match the embedding lookup.")
    norms = np.linalg.norm(vectors, axis=1)
    if np.any(norms <= 0):
        raise ValueError("Embedding rows must have nonzero norm.")
    return (vectors[aligned["Embedding Row"].to_numpy(dtype=int)] /
            norms[aligned["Embedding Row"].to_numpy(dtype=int), None])


class CareerMatcher:
    def __init__(self, careers, embeddings=None, weights=MatchingWeights(), *, job_zones=(3, 4)):
        self.careers = careers
        self.weights = weights
        self.skills = skill_columns(careers)
        self.eligible = careers[careers["Job Zone"].isin(job_zones)]
        self.families = careers[CODE].str.split("-").str[0]
        self.embeddings = embeddings
        descriptions = careers["Description"].fillna("") + " " + careers["Core Tasks"].fillna("")
        vocabulary = sorted(set(" ".join(TOPIC_TERMS.values()).split()))
        self.terms = CountVectorizer(binary=True, vocabulary=vocabulary)
        self.topic_matrix = self.terms.transform(descriptions).toarray()
        self.task_index = {
            index: [(task, task_concepts(task)) for task in occupation_tasks(role)]
            for index, role in self.eligible.iterrows()
        }
        self.activities = {}
        for interest, names in ACTIVITIES.items():
            columns = [f"Activity: {name}" for name in names if f"Activity: {name}" in careers]
            if columns:
                values = self.eligible[columns].mean(axis=1)
                self.activities[interest] = (values.rank(pct=True), columns)

    def score(self, confirmed, work_interests, outside_interests):
        scores = pd.DataFrame(index=self.eligible.index)
        selected = [self.skills[name] for name in dict.fromkeys(confirmed) if name in self.skills]
        if selected:
            demand = self.eligible[selected].mean(axis=1)
            scores["skills"] = demand.rank(pct=True)

        activities = [self.activities[item][0] for item in dict.fromkeys(work_interests) if item in self.activities]
        topics = []
        for topic in dict.fromkeys(outside_interests):
            if topic in TOPIC_TERMS:
                indices = [self.terms.vocabulary_[word] for word in TOPIC_TERMS[topic].split()]
                hits = self.topic_matrix[:, indices].sum(axis=1)
                # Bound each topic, regardless of repeated words or description length.
                topics.append(pd.Series(np.minimum(hits / 2, 1), index=self.careers.index).loc[scores.index])
        if activities and topics:
            scores["interests"] = (self.weights.activities * pd.concat(activities, axis=1).mean(axis=1)
                                   + (1 - self.weights.activities) * pd.concat(topics, axis=1).mean(axis=1))
        elif activities or topics:
            scores["interests"] = pd.concat(activities or topics, axis=1).mean(axis=1)

        weights = {"skills": self.weights.skills, "interests": self.weights.interests}
        active = list(scores)
        if not active:
            return scores.assign(relevance=pd.Series(dtype=float)).iloc[:0]
        scores["relevance"] = sum(scores[key] * weights[key] for key in active) / sum(weights[key] for key in active)
        return scores[scores["relevance"] > 0].sort_values("relevance", ascending=False, kind="stable")

    def profile_relevance(self, ranked, decisions, profile):
        """Rank task evidence and corroborating interests ahead of broad skill demand."""
        relevance = {}
        background = " ".join(str(profile["education"].get(key, "")) for key in ("field", "minor"))
        background_terms = set(re.findall(r"[a-z]{4,}", background.casefold()))
        for index, decision in decisions.items():
            role = self.careers.loc[index]
            descriptions = f"{role['Description']} {role['Core Tasks']}".casefold()
            task_tags = {tag for _, _, tag in decision.action_tasks}
            total_tasks = len(self.task_index[index])
            density = sum(bool(tags & task_tags) for _, tags in self.task_index[index]) / max(total_tasks, 1)
            work = sum(name not in {"Creative problem-solving", "Working with people"} for name, _ in decision.work)
            topical = sum(min(2, len(markers)) for _, markers in decision.topics)
            context = bool(task_tags or work or topical or decision.transfers)
            education_match = bool(background_terms & set(re.findall(r"[a-z]{4,}", descriptions)))
            reported = any(
                isinstance(skill, str) and len(skill) > 2
                and re.search(r"(?<!\w)" + re.escape(skill.casefold()) + r"(?!\w)", descriptions)
                for skill in profile.get("self_reported_skills", [])
                if skill not in profile.get("explicit_denials", [])
            )
            relevance[index] = (
                .38 * min(len(task_tags), 4) / 4 + .10 * density
                + .15 * min(work, 2) / 2 + .18 * min(topical, 4) / 4
                + .12 * min(len(decision.transfers), 3) / 3
                + .04 * ranked.at[index, "relevance"]
                + .02 * (context and education_match) + .01 * (context and reported)
                - .05 * bool(decision.gaps)
            )
        return pd.Series(relevance, dtype=float)

    def recommend(self, confirmed, work_interests, outside_interests, *, limit=5, excluded=()):
        ranked = self.score(confirmed, work_interests, outside_interests).drop(index=list(excluded), errors="ignore")
        return self.diversify(ranked, limit)

    def diversify(self, ranked, limit):
        selected = []
        # The first result is the most relevant. Later picks balance relevance and novelty.
        pending = ranked.index.to_numpy(copy=True)
        positions = self.careers.index.get_indexer(pending)
        values = ranked["relevance"].to_numpy().copy()
        families = self.families.loc[pending].to_numpy()
        redundancy = np.zeros(len(pending))
        for _ in range(min(limit, len(pending))):
            best = np.argmax(values - self.weights.diversity * redundancy)
            selected.append(pending[best])
            same_family = (families == families[best]).astype(float)
            if self.embeddings is not None:
                cosine = self.embeddings[positions] @ self.embeddings[positions[best]]
                similarity = 0.85 * np.clip((cosine - 0.35) / 0.65, 0, 1) + 0.15 * same_family
            else:
                similarity = same_family
            redundancy = np.maximum(redundancy, similarity)
            values[best] = -np.inf
        return ranked.loc[selected]

    def explain(self, index, confirmed_evidence, work_interests, outside_interests):
        occupation = self.careers.loc[index]
        work = []
        for interest in work_interests:
            if interest in self.activities:
                ranks, columns = self.activities[interest]
                if ranks.loc[index] >= 0.65:
                    strongest = occupation[columns].idxmax()
                    work.append((interest, strongest.removeprefix("Activity: ")))
        topics = {}
        position = self.careers.index.get_loc(index)
        for interest in outside_interests:
            words = TOPIC_TERMS.get(interest, "").split()
            hits = [word for word in words if self.topic_matrix[position, self.terms.vocabulary_[word]]]
            if hits:
                topics[interest] = hits
        important = sorted(self.skills, key=lambda name: occupation[self.skills[name]], reverse=True)
        transfers = [
            (name, confirmed_evidence[name]) for name in important
            if name in confirmed_evidence and occupation[self.skills[name]] >= 3
        ][:3]
        gaps = [name for name in important if name not in confirmed_evidence][:3]
        return {"work": work, "topics": topics, "transfers": transfers, "gaps": gaps,
                "education": occupation["Typical Education"], "experience": occupation["Typical Experience"]}
