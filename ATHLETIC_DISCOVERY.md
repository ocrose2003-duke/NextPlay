# Athletic experience discovery

Stage 2 offers 28 short behavior choices in five categories. Each entry in
`athletic_library.py` defines a question, exact answer options, and the
dimensions that the question can distinguish. The planner rewards uncovered
dimensions and category variety, penalizes overlap, and stops at four
questions. It can stop earlier when the selections overlap. These dimensions
schedule questions and do not assign skills.

Records retain the category, behavior, question presented, selected actions,
optional note, source, and uncertainty. Broad selections are topic context.
Empty answers are valid. Previously saved actions, supplemental text, and
confirmed résumé excerpts remain available. The résumé and supplemental
experience path can still use the existing optional AI follow-up when no
curated branch is shown.

Stage 4 uses one skill extraction request per changed evidence profile when
there is specific evidence to review. It requests one primary citation and up
to two corroborating citations per skill. The validator checks exact O*NET
names and transcript membership. Selection citations must match the displayed
option in full. Broad labels and interviewer questions are ineligible.
Checkbox-only proposals for formal management, programming, certain
professional technical skills, or complex problem solving are suppressed.
One action can support more than one distinct skill, and a skill can cite
actions from separate behaviors. The user still decides whether to confirm
the interpretation. Stage 5 uses only confirmed skills and their primary
evidence. The existing ranker and readiness rules remain in place.

## Offline comparison

Run `python3 evaluate_athletic_discovery.py > athletic_discovery_evaluation.json`.
The six synthetic personas are evaluated against the previous click-only
choices. The previous optional free-text and AI follow-up paths are outside
the comparison.

| Persona | Questions offered | Specific actions recorded |
| --- | ---: | ---: |
| Film analyst | 1 | 2 |
| Performance mentor | 2 | 3 |
| Strategic experimenter | 1 | 3 |
| Resilient athlete | 2 | 3 |
| Quiet contributor | 2 | 2 |
| Minimal evidence | 1 | 0 |

Seven of 15 persona pairs shared at least one exact evidence label in the
previous click-only flow. None shared an exact action label in this fixture.
That is a capture metric. It can be affected by wording and does not measure
semantic separation or real model judgment. The same-film comparison shows
how the same broad behavior can capture opponent analysis, tactical
recommendation, or teammate instruction, depending on the answer.

The test suite checks exact citations, multiple skills sharing evidence,
rejection, sparse evidence, navigation, and the historical ranker. Model
responses are mocked. Qualitative differences in the personas were reviewed
against their selected options. There has been no athlete usability study,
live-model quality measurement, or independent evidence review. Curated
questions will miss some sports or situations, and optional text is available
for evidence beyond the catalog.
