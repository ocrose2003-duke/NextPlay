"""Onboarding interest labels and the original baseline expansions."""

INTERESTS = (
    "Creative problem-solving", "Analyzing data", "Working with people",
    "Organizing projects", "Building things", "Learning new technologies",
)
INTEREST_TERMS = dict(zip(INTERESTS, (
    "design develop creative solutions solve problems", "analyze data research statistics",
    "advise teach support clients patients teams", "plan schedule coordinate projects",
    "build construct repair equipment products", "software technology systems programming",
)))
OUTSIDE_INTERESTS = {
    "Arts and media": "art media writing production",
    "Science and nature": "science environment research conservation",
    "Community and education": "community education learning outreach",
    "Technology and games": "technology software games interactive",
    "Business and entrepreneurship": "business customers operations entrepreneurship",
    "Health and wellness": "health wellness care prevention",
}
