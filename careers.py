from pathlib import Path

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

def load_career_index():
    careers = pd.read_csv(Path(__file__).with_name("nextplay_careers_ml.csv"))
    career_text = (
        careers["Title"].fillna("") + " " + careers["Description"].fillna("")
        + " " + careers["Core Tasks"].fillna("")
    )
    vectorizer = TfidfVectorizer(stop_words="english", max_features=5000)
    return careers, vectorizer, vectorizer.fit_transform(career_text)


def match_careers(profile, skills, careers, vectorizer, description_matrix, *, limit=5):
    results = careers[["Title", "Description", "Typical Education", "Job Zone"]].copy()
    profile_vector = vectorizer.transform([profile])
    interest_scores = cosine_similarity(profile_vector, description_matrix).ravel()
    interest_rank = pd.Series(interest_scores, index=results.index).rank(pct=True)
    if skills:
        skill_relevance = careers[skills].mean(axis=1) / 5
        skill_rank = skill_relevance.rank(pct=True)
        results["Combined Score"] = 0.7 * interest_rank + 0.3 * skill_rank
    else:
        results["Combined Score"] = interest_rank
    results = results[results["Job Zone"].isin([3, 4])]
    ranked = results.sort_values("Combined Score", ascending=False)
    return ranked if limit is None else ranked.head(limit)


