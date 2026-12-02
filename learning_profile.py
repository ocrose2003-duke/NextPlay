"""Optional education and learning inputs and evidence sources."""

import streamlit as st

from profile_skills import normalize_reported, skill_catalog

LEVELS = (
    "Less than high school", "High school diploma", "GED or equivalent",
    "Trade school or vocational training", "Postsecondary certificate", "Some college", "Associate degree",
    "Bachelor’s degree", "Master’s degree", "Professional degree",
    "Doctoral degree", "Other learning",
)


def show_learning_background(state):
    profile = state.setdefault("education_profile", {})
    with st.expander("Education & Learning (optional)"):
        st.caption("Include formal education, on-the-job training, or independent learning.")
        levels = (("completed", "Highest level completed"), ("in_progress", "Currently pursuing"))
        for column, (key, label) in zip(st.columns(2), levels):
            options = LEVELS if key == "completed" else (*LEVELS, "Not currently enrolled")
            previous = profile.get(key)
            profile[key] = column.selectbox(
                label, options, index=options.index(previous) if previous in options else None,
                placeholder="Select if applicable", key=f"education_{key}",
            )
        profile["field"] = st.text_input(
            "Major / area of study", value=profile.get("field", ""), max_chars=120, key="education_field",
        )
        catalog, _ = skill_catalog()
        reported = profile.get("reported_skills", [])
        selected = st.multiselect(
            "Skills you’ve developed (self-reported)", tuple(dict.fromkeys([*catalog, *reported])),
            default=reported, accept_new_options=True, key="education_reported_skills",
            placeholder="Search or add a skill",
        )
        profile["reported_skills"] = normalize_reported(selected)
        profile["project"] = st.text_input(
            "Add a skill you used or one thing you did on a project (optional)",
            value=profile.get("project", ""), max_chars=250, key="education_project",
        )
        with st.popover("Additional education details"):
            for key, label in (
                ("minor", "Minor (optional)"),
                ("completed_training", "Completed certifications or training"),
                ("training_in_progress", "Certifications or training in progress"),
            ):
                profile[key] = st.text_input(
                    label, value=profile.get(key, ""), max_chars=120, key=f"education_{key}",
                )


def learning_evidence(profile):
    note = profile.get("project", "").strip()
    return [{"role": "user", "content": note, "source": "reported_education"}] if note else []
