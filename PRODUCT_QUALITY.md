# NextPlay product-quality stabilization

## Audit

The previous Stage 5 combined the 65/35 fit score with a readiness classifier
that fell back to Transferable Pathways even when it could not identify a
confirmed skill. Strong Starting Points could qualify through a low Job Zone,
a generic skill, and a comparable degree level without meaningful interest
alignment. Broad vocabulary and occupation titles or families were insufficient
to distinguish specialized work from transferable work. Existing tests validated
data alignment and that results existed, but did not forbid those promotions.

Stages 1–4 now preserve academic and athletic evidence separately. Résumé
excerpts still require confirmation. Self-reported skill labels are saved but
do not enter skill extraction or confirmed-skill ranking. Optional project
statements can provide evidence. Confirmed suggestions require a traceable
quote, a demonstrated result from the reviewer, the user’s confirmation, and
no explicit denial. Reassessment requires a new note and leaves replacements
pending until the user confirms them.

## Decision rules

- The previous score and readiness implementation remain available to the
  offline comparison. Production uses the same 65/35 fit scores and
  embedding diversification within each readiness group. Fit alone never
  establishes a group.
- Work interest evidence requires a top-quartile O*NET activity rating of at
  least 3.5, with task corroboration for interests such as data and computing.
  Outside-interest topic anchors use descriptions and tasks. Occupation
  titles are excluded from interest matching.
- A skill connection requires confirmed evidence, O*NET top-skill membership,
  an importance rating of at least 3.25, and at least the 65th percentile for
  that skill among eligible careers. Generic skills alone cannot establish a
  bridge. Common transferable skills also need a corroborating task phrase.
- Strong Starting Points require both interest and a distinctive bridge,
  general education alignment, shorter typical preparation, and no unresolved
  specialty or supervisory concerns. Transferable Pathways require a confirmed
  bridge and a plausible transition. Long training, substantial related
  experience, and unsupported specialized preparation can block the pathway.
  Stretch Opportunities need a compelling interest signal and a substantial
  preparation issue. The app can omit any group.
- An adjacent occupation must itself pass a starting point or pathway gate,
  have shorter typical preparation, share a specific interest signal, and be
  sufficiently close in embedding space. These are local occupation records
  and exploratory options, without a guaranteed career progression.

## Verification and limits

Reproduce the comparison with
`python3 evaluate_product_quality.py > product_quality_evaluation.json`.
It measures six synthetic personas against the previous Stage 5 engine.
Programmatic outputs include recommendation count, group-gate failures,
missing bridges, SOC major groups, and mean embedding similarity. Gate
failures are judged by the new rules and are not an independent measure
of career quality. The report includes supporting tasks, evidence,
training concerns, and adjacent options per returned occupation.

The nontechnical soccer replay produces six recommendations rather than
nine. Seven of the old recommendations fail the new rules for their original
groups. There is no Strong Starting Point, and Logistics Engineers moves from
Transferable to Stretch. Training and Development Specialists is supported
by instruction evidence and actual training tasks. Some remaining results,
such as tutoring or group fitness, rely more on the reported teaching action
than on the athlete’s technology and business interests. The user still needs
to establish subject or domain fit. The shorter lists can be less diverse
by SOC codes or embedding similarity. The minimal-evidence profile produces
no results.

Occupation evidence can miss alternate entry routes and does not enumerate
current licenses, employer requirements, or chances of hiring. Field and
task mappings are curated heuristics. The narrow negation parser is not
general language understanding. Work conditions and pay remain unscored.
Agent-generated judgments can still overinterpret evidence, so user
confirmation is material. These checks used mocked model responses and
synthetic profiles. No independent user, counselor, or employer validation
was conducted.
