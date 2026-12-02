# NextPlay career matching audit and evaluation

## What the original engine used

Stage 5 concatenated reported experience, expansions of selected work activities,
and expansions of outside interests into one TF-IDF query. Occupation text included
the title, description, and core tasks. The score was 70% percentile rank of text
cosine similarity and 30% percentile rank of mean confirmed transferable-skill
importance. With no matching skill columns, text supplied the entire score.
The old UI filtered to Job Zones 3 and 4 and hid zero-overlap occupations when
there were no skills. The original ranking function remains in `careers.py`.

This design favored literal overlaps such as technology terms in titles.
It also treated broad statements about sports as ranking text. The 70% weight was
for all query text, including experience, so it was not an isolated 70% interest
weight. Work style, priorities, and trade-offs were stored separately. Résumé
and athletic background affected matching only when their reported statements
or derived, confirmed skills reached the profile.

## Embedding alignment

The lookup has 1,016 unique occupation codes and contiguous row numbers from
0 through 1,015. Sorted by embedding row, its codes and titles agree with the
augmented dataset in file order. The matrix contains 1,016 finite, nonzero
vectors with 1,536 dimensions. All 910 ranking dataset occupations agree
with the lookup by code and title. The loader explicitly reorders vectors by
code. Tests check a reordered subset and reject title and row mismatches.

This validates the mapping recorded by the local assets. The original embedding
generation inputs and provenance are not independently recoverable from these
files. The engine uses occupation vectors to compare occupations, and it
does not attempt to embed user queries into an unverified model space. If the
assets fail validation, Stage 5 uses occupation major groups for diversity.

## Scoring and explanations

- The default relevance weights are **65% confirmed skills and 35% interests**.
  Confirmed O*NET Essential and Transferable Skills contribute their mean
  importance percentile among eligible occupations. When only one signal
  exists, it supplies the relevance score. When neither exists, the UI asks
  for a signal before recommending.
- If both interest types are present, **75%** of the interest score comes from
  work-activity percentiles and **25%** from outside-interest topic overlap.
  Each selected interest is averaged within its group. Topic overlap uses
  unique words in the description and core tasks, saturates at two words per
  topic, and excludes titles. Topic matches indicate subject matter, not a
  verified industry classification.
- The most relevant result stays first. Later selections subtract up to
  **0.12** from relevance according to their maximum similarity to a selected
  occupation. Similarity blends shifted embedding cosine (85%) and shared
  O*NET major group (15%). The cosine shift reduces the effect of common
  background similarity. There are no industry quotas.
- Explanations use selected interests, matching O*NET activity or topic terms,
  and verbatim evidence for confirmed skills that meet the relevance threshold.
  High-rated unconfirmed skills and typical education and experience are
  shown separately. These are occupation-level descriptors, not verified
  credential requirements or a judgment about readiness.
- Only the ranker knobs in `MatchingWeights` are configurable. The values are
  design defaults, not calibrated predictions. No model call is required
  for ranking or explanations.

The data does not reliably measure flexibility, compensation, stability,
growth, variety as a workplace condition, or individual work environments.
Those preferences and onboarding trade-offs remain saved and unscored.
Occupation importance ratings can favor senior roles with broad skill needs,
and Job Zones 3–4 exclude occupations outside the original candidate scope.
Topic vocabulary can miss relevant jobs or match generic words. The engine
does not verify credentials, infer technical ability from sport, or predict
hiring outcomes.

## Offline comparison

Run `python3 evaluate_career_matching.py > career_matching_evaluation.json`.
The output contains synthetic input evidence, all recommendations, raw
explanation components, and diagnostics for the baseline, the new relevance
score alone, and the final reranked results. These are six selected scenarios,
not a validation sample. The soccer scenario uses synthetic confirmations,
so its baseline is a replay of the formula on those inputs, not a reproduction
of the original user session.

| Synthetic profile | SOC major groups, old → new | Mean embedding cosine, old → new | Qualitative review |
| --- | --- | --- | --- |
| Soccer and technology | 4 → 4 | .520 → .517 | IT project management remains relevant to the stated interests. Logistics adds a different direction. Health services management illustrates the continued senior-role bias. |
| Skills and no interests | 4 → 5 | .456 → .529 | Teaching and development roles have clearer links to instructing; theme similarity rises despite broader occupational codes. Interest alignment is unavailable. |
| Interpersonal interests | 3 → 4 | .525 → .556 | Training and care activities provide an explanation, but no religious preference can be inferred from a role that happens to score well. |
| Creative interests | 2 → 3 | .610 → .530 | The list becomes less concentrated in engineering. Building and problem-solving have support, while art-specific subject alignment remains limited. |
| Interests differ from skills | 3 → 3 | .540 → .451 | A sound engineering role offers a bridge. Clinical and aviation roles expose the need to highlight training and credentials separately. |
| Vague evidence | 4 → 0 | .557 → unavailable | The baseline returned sports-adjacent roles on word overlap. The new engine requests more signal instead of assigning strengths. |

The diagnostics measure occupation diversity, skill demand, and the configured
interest signal. Skill and interest signals are computed by the same engine
for both lists, so they diagnose mechanism changes and do not independently
establish recommendation quality. In the head-to-head comparison, average
embedding similarity fell on three of five nonempty lists and rose on two.
Relative to the new relevance score alone, diversity reranking reduced
embedding similarity on three lists and left the other two unchanged.
Structured explanations provide traceable support and explicitly flag gaps.
The qualitative observations above are a manual review, not ratings from
athletes or career counselors.
