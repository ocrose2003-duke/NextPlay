"""Conservative readiness checks based on occupational evidence, separate from fit."""

from dataclasses import dataclass
import re

import pandas as pd

from career_matching import ASSET_DIR, CODE

STARTING = "Strong Starting Points"
PATHWAY = "Transferable Pathways"
STRETCH = "Stretch Opportunities"
READINESS_GROUPS = (STARTING, PATHWAY, STRETCH)

# Attainment levels used for general education comparisons. Credentials are
# not interchangeable with an employer's specific trade or professional license.
ATTAINMENT = {
    "Less than high school": 1, "High school diploma": 2, "GED or equivalent": 2,
    "Some college": 4, "Associate degree": 5, "Bachelor’s degree": 6,
    "Master’s degree": 8, "Professional degree": 10, "Doctoral degree": 11,
}
FOUNDATIONAL_SKILLS = {
    "Programming", "Technology Design", "Installation", "Repairing", "Equipment Maintenance",
    "Operation and Control", "Quality Control Analysis", "Science", "Mathematics",
}
POSTSECONDARY_CERTIFICATES = {3, 7, 9}
TRAINING_TYPES = {"On-Site or In-Plant Training", "On-the-Job Training"}
SPECIALTY_GROUPS = {"29", "31", "33"}


@dataclass(frozen=True)
class Readiness:
    category: str
    summary: str
    education: str
    foundational_gaps: tuple
    uncertainty: tuple
    next_step: str


def _education_status(category, education):
    completed = education.get("completed")
    pursuing = education.get("in_progress")
    if pd.isna(category):
        return "unknown", "Typical education is unavailable for this occupation."
    if category == 3 and completed == "Postsecondary certificate":
        return "aligned", "You report completing a postsecondary certificate. Verify that its field and content are relevant to this occupation."
    if category == 3 and pursuing == "Postsecondary certificate":
        return "pursuing", "You report pursuing a postsecondary certificate. Verify the specific training employers accept."
    if category in POSTSECONDARY_CERTIFICATES:
        return "unknown", "The typical pathway includes a certificate. Check the specific certificate or training employers accept."
    if category >= 10:
        if (category == 10 and completed == "Professional degree") or (category == 11 and completed == "Doctoral degree"):
            return "uncertain_specialty", "Your reported degree is at the typical level. Its specialty and any professional credentials still need review."
        if (category == 10 and pursuing == "Professional degree") or (
            category == 11 and pursuing == "Doctoral degree"
        ):
            return "pursuing", "A degree at the typical level is in progress. Check specialty and credential expectations."
        if completed in ATTAINMENT:
            return "gap", "The typical pathway calls for specialized education your profile has yet to demonstrate."
        return "unknown", "Specialized education may matter here. The profile has not established the typical preparation."
    if ATTAINMENT.get(completed, 0) >= category:
        return "aligned", "Your reported completed education is at or above the typical level. Check any field-specific expectations."
    if ATTAINMENT.get(pursuing, 0) >= category:
        return "pursuing", "You report pursuing education at the typical level. It is still in progress."
    if completed in ATTAINMENT:
        return "gap", "The most commonly reported education level exceeds what you reported completing."
    return "unknown", "Your profile has not established how your education compares with the typical level."


def load_training_context(directory=ASSET_DIR):
    """Find the modal nonsuppressed training category by occupation and type."""
    fields = [CODE, "Element Name", "Category", "Data Value", "Recommend Suppress"]
    data = pd.read_csv(directory / "training_and_experience.csv", usecols=fields)
    data = data[data["Element Name"].isin(TRAINING_TYPES) & data["Recommend Suppress"].eq("N")]
    modes = (data.dropna(subset=["Category", "Data Value"])
             .sort_values(["Data Value", "Category"], ascending=False)
             .drop_duplicates([CODE, "Element Name"]))
    return modes.groupby(CODE)["Category"].max().to_dict()


def assess_readiness(occupation, confirmed, education, columns, *, training_category=None):
    zone = occupation["Job Zone"]
    level = occupation.get("Education Category")
    education_status, education_text = _education_status(level, education)
    experience = occupation.get("Experience Category")
    family = str(occupation[CODE]).split("-")[0]
    specialty_checks = family in SPECIALTY_GROUPS or str(occupation[CODE]).startswith("43-5031.")
    senior = family == "11" or bool(re.search(r"\b(?:Managers?|Supervisors?)\b", str(occupation["Title"])))
    management_evidence = "Management of Personnel Resources" in confirmed
    top = {name.strip() for name in str(occupation.get("Top Skills", "")).split(",")}
    foundational = sorted(
        (name for name in FOUNDATIONAL_SKILLS & set(columns)
         if name in top and occupation[columns[name]] >= 3.5),
        key=lambda name: (-occupation[columns[name]], name),
    )
    gaps = tuple(name for name in foundational if name not in confirmed)
    transfer = any(name in top and occupation[columns[name]] >= 3 for name in confirmed if name in columns)
    unknowns = []
    if education_status in {"unknown", "uncertain_specialty"}:
        unknowns.append("Education or credential alignment is uncertain.")
    share = occupation.get("Education Percentage")
    if pd.notna(share) and share < 50:
        unknowns.append("The most common education response represented less than half of survey responses.")
    if pd.isna(experience):
        unknowns.append("Typical related experience is unavailable.")
    elif experience > 1:
        unknowns.append("Your profile has not established occupation-specific work experience.")
    if not transfer:
        unknowns.append("The available profile does not show a confirmed skill among this role’s top-rated transferable skills.")
    if specialty_checks:
        unknowns.append("Check occupation-specific training, screening, or credential expectations for this health or protective-service role.")
    longer_training = pd.notna(training_category) and training_category >= 6
    if pd.isna(training_category):
        unknowns.append("Typical on-the-job or on-site training data is unavailable.")
    elif longer_training:
        unknowns.append("The most common response for at least one type of on-the-job or on-site training exceeded one year.")

    if senior:
        category = PATHWAY if management_evidence and education_status == "aligned" and not gaps else STRETCH
        summary = "This is a management or supervisory occupation. Check role-specific responsibility and experience expectations."
    elif gaps:
        category, summary = STRETCH, "The occupation places substantial importance on foundational skills your profile has yet to demonstrate."
    elif education_status == "gap" and (zone >= 4 or level >= 6):
        category, summary = STRETCH, "The typical pathway involves substantial additional education, though individual entry routes may vary."
    elif education_status == "unknown" and zone >= 4 and pd.notna(level) and level >= 6:
        category, summary = STRETCH, "This occupation usually involves substantial preparation. Your education alignment is uncertain."
    elif (zone in (2, 3) and not specialty_checks and education_status == "aligned" and transfer
          and pd.notna(experience) and experience <= 5 and pd.notna(training_category) and not longer_training):
        category, summary = STARTING, "The occupation reports a shorter typical experience pathway, and your profile shows relevant skills and education."
    else:
        category, summary = PATHWAY, "This direction is worth exploring. Training, relevant work, or additional evidence may still be needed."

    if gaps:
        step = f"Review beginner tasks or training that build {gaps[0].lower()}, then check how employers assess it."
    elif senior or longer_training or (pd.notna(experience) and experience >= 7):
        step = "Look for related assistant, trainee, or specialist roles and compare their experience expectations."
    elif education_status != "aligned":
        step = "Compare entry routes and check which training or credentials are needed for actual roles."
    else:
        step = "Review a few entry-level descriptions and compare their typical tasks with your confirmed experience."
    return Readiness(category, summary, education_text, gaps, tuple(unknowns), step)


def recommend_by_readiness(matcher, confirmed, work_interests, outside_interests, education,
                           *, limit=3, excluded=(), training=None):
    """Keep fit and readiness separate. Return relevance-ranked results in each group."""
    ranked = matcher.score(confirmed, work_interests, outside_interests).drop(
        index=list(excluded), errors="ignore",
    )
    assessments = {}
    for index in ranked.index:
        occupation = matcher.careers.loc[index]
        assessments[index] = assess_readiness(
            occupation, confirmed, education, matcher.skills,
            training_category=(training or {}).get(occupation[CODE]),
        )
    buckets = {}
    for group in READINESS_GROUPS:
        candidates = [index for index, result in assessments.items() if result.category == group]
        selected = matcher.diversify(ranked.loc[candidates], limit)
        buckets[group] = [(index, assessments[index]) for index in selected.index]
    return buckets
