"""Athlete background and user-reported behavior choices."""

import streamlit as st

SPORTS = (
    "Baseball", "Basketball", "Cross country", "Field hockey", "Football",
    "Golf", "Gymnastics", "Ice hockey", "Lacrosse", "Rowing", "Rugby",
    "Soccer", "Softball", "Swimming and diving", "Tennis", "Track and field",
    "Volleyball", "Wrestling",
)
BEHAVIORS = (
    "I demonstrated a technique to a teammate during practice.",
    "I chose how to respond when time was limited during competition.",
    "I helped people agree on what to do after a disagreement.",
    "I changed our approach after noticing what an opponent was doing.",
    "I scheduled a practice and communicated when it would happen.",
    "I changed my training plan after a setback.",
    "I planned how to balance training with school, work, or other commitments.",
    "I set a training goal and tracked my own progress.",
    "Without an official leadership role, I took responsibility for a task the group needed done.",
)
BEHAVIOR_THEMES = dict(zip(BEHAVIORS, (
    "helping someone learn", "deciding under pressure", "working through disagreements",
    "adapting a strategy", "organizing activities", "responding to setbacks",
    "balancing commitments", "tracking progress", "taking responsibility",
)))


def show_athlete_background(state):
    profile = state.setdefault("athlete_background", {})
    sport, years = st.columns(2)
    saved_sports = profile.get("sports", [])
    profile["sports"] = sport.multiselect(
        "Sport or sports played", tuple(dict.fromkeys([*SPORTS, "Other", *saved_sports])),
        default=saved_sports,
        accept_new_options=True, key="athlete_sports",
        placeholder="Choose a sport or type one that isn’t listed",
    )
    profile["years"] = years.number_input(
        "Total years of participation", min_value=0, max_value=80, step=1,
        value=profile.get("years"), key="athlete_years",
        placeholder="Enter years if known",
    )
    fields = (
        ("level", "Competitive level", ("College varsity", "College club", "Recreational or intramural", "High school", "Professional or national", "Other")),
        ("status", "Athlete status", ("Currently competing", "Previously competed", "Taking a break")),
    )
    for column, (field, label, options) in zip(st.columns(2), fields):
        previous = profile.get(field)
        if previous and previous not in options:
            options = (*options, previous)
        profile[field] = column.selectbox(
            label, options, index=options.index(previous) if previous else None,
            key=f"athlete_{field}", placeholder="Select if it applies",
        )
