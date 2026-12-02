# Guided discovery and interface verification

## Journey

Stage 2 always visits Strategy & Analysis, Communication & Teamwork,
Leadership & Initiative, Discipline & Growth, and Execution & Adaptability.
Native multi-select tiles expose each category without requiring a selection.
A category can be skipped by continuing with its tiles blank. The final
category includes an optional review of the selected actions and résumé
or supplemental evidence.

A category receives at most one guided question. The first four categories
share three slots, and a fourth is reserved for Execution & Adaptability.
Question candidates are ranked by the evidence dimensions they add beyond
earlier answers, with library order as a tie-breaker. The chosen question stays
visible while its behavior remains selected. Removing a behavior removes its
answers and any derived evidence from the next skill review. Answers saved
in other categories survive Back and Continue.

The skill extractor uses the existing exact-citation and O*NET validation.
The prompt explicitly compares distinct actions within the same experience
before choosing how many skills are supported. Stage 5 can separately
recognize a selected action as conceptually related to an occupation when both
its O*NET activity rating and actual description or tasks support the link.
These explanations do not change scores, readiness, or adjacent occupation
selection. Adjacent occupations still come from the existing evidence-gated
ranker, which can return no adjacent role.

## Interface

The design uses a centered reading width, serif headlines, a warm neutral
canvas, pine selection controls, restrained rust accents, and native widget
focus. A shared five-stage indicator marks the current stage. Stage 2 adds
category progress, Stage 3 separates preferences into their own choice cards,
and Stage 4 groups each skill with its evidence and review controls. Career
cards keep long occupation descriptions and tasks behind optional disclosure.

## Run locally

1. From the repository root, run `streamlit run app.py`.
2. Continue from Stage 1. Education and résumé uploads can be left blank.
3. Select **Analyzing game film**, then choose the recurring-pattern and
   tactical-adjustment options. Continue through all five categories.
4. Go back to verify a saved answer, then deselect its behavior and verify
   the answer disappears from the final category’s review.
5. Choose **Analyzing data** and **Learning new technologies** on Stage 3.
   Review the exact evidence on Stage 4 and confirm or reject each skill.
6. In Stage 5, look for the athletic-action connection on analytical roles.
   Check that preparation gaps and readiness labels are still shown even
   when there is a conceptual link.
7. Run `PYTHON_DOTENV_DISABLED=1 python3 -m unittest discover -s tests -v`
   for the automated suite. Model responses are mocked in the walkthroughs.

The two-minute interaction target and live model quality have not been
measured with athletes.
