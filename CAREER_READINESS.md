# Education and career readiness

Education is optional in Stage 1. NextPlay stores completed and in-progress
levels separately from degree or program, field, certifications, and training.
Only learning actions or a specific project statement enter the skill evidence
transcript. A degree name, major, or training title cannot establish a skill.
The ranker checks broad attainment and explicitly reported certificate type
where comparable. It does not verify field-specific credentials or convert
free-text certification names into a qualification.

## Fit and readiness

The previous Job Zone 3–4 ranker is still available through the default
`CareerMatcher`. Stage 5 also considers Job Zone 2, so percentile comparisons
use a larger candidate pool. It keeps the 65% confirmed skill and 35% interest
model and embedding diversification. Readiness groups determine presentation
order; within each group, the existing fit and diversity logic orders results.
Education does not add points to the fit score.

- **Strong Starting Points:** Job Zone 2 or 3, a relevant confirmed skill
  among the occupation’s top skills, aligned completed education, and a modal
  related experience response of up to one year. Nonsuppressed modal training
  evidence must be present and must not indicate over one year. Management,
  supervisory, and selected health or public safety occupations are kept out
  of this group because generic skill and education data do not establish the
  specific preparation. Those occupations remain available in other groups.
- **Transferable Pathways:** Relevant career directions where a shorter,
  supported entry pathway has not been established. This can include a degree
  still in progress, extended training, or uncertain occupation-specific
  requirements. Management roles can appear here when personnel management
  evidence and broad education alignment are both present.
- **Stretch Opportunities:** Management or supervisory work without established
  preparation, substantial typical education gaps, higher-preparation roles
  with unknown education alignment, or missing evidence for a foundational
  skill. The foundational rule uses a curated technical skill list, an
  occupation’s `Top Skills`, and O*NET importance of at least 3.5 on the
  five-point scale.

Typical education, related experience, and job training are modal survey
responses. They can be low-consensus, occupation-wide estimates. The app
flags low-consensus education, missing data, and unclear specialty alignment.
It does not establish licenses, years in a specialty, employer requirements,
or hiring eligibility. The specialty and supervisory checks are conservative
heuristics and can place some accessible roles in Transferable Pathways.

## Reproduce the evaluation

Run `python3 evaluate_career_readiness.py > career_readiness_evaluation.json`.
The output contains the previous top five, the new groups, and a direct
Software Developer classification for each of five synthetic profiles. The
direct check is separate from whether a role appears in the displayed top
three of a group.

The technology-interested athlete without programming evidence receives a
Stretch classification for Software Developer. The computer science student
with confirmed programming evidence moves to Transferable Pathways while
their degree and occupation-specific experience remain unresolved. The
high school profile receives Job Zone 2 options excluded by the previous
candidate filter. The evaluation compares deterministic outputs. It does not
validate job readiness with employers or measure real hiring outcomes.
