# Career task similarity, Phase 1

This standalone experiment compares two ways to rank occupational tasks against an athlete’s reported actions and confirmed evidence quotes. Its occupation rankings cover the full task catalog and do not use the live readiness or diversity rules. Neither method is connected to Stage 5.

## Reproduce the experiment

```bash
python3 -B train_career_task_similarity.py
PYTHON_DOTENV_DISABLED=1 python3 -B evaluate_career_task_similarity.py > career_task_similarity_evaluation.json
PYTHON_DOTENV_DISABLED=1 python3 -B -m unittest discover -s tests -p 'test_career_task_similarity.py'
```

The training script writes `models/career_task_lsa/v1/model.joblib` and its metadata. The bundle contains the fitted TF-IDF vectorizer, fitted SVD projection, and the original task text indexed by occupation code and title. The metadata records model and dataset hashes, the task-splitter hash, package versions, seed, configuration, and the development sweep. The loader verifies the checksum and scikit-learn version before deserializing. Load only trusted bundles. Inference rebuilds the normalized task indexes from the bundle and needs no API, credentials, or dataset file.

A local retrain reproduced the fitted parameters, diagnostics, held-out rankings, tasks, and scores exactly. The serialized bundle differed byte-for-byte across the two training invocations, so the checksum identifies the specific saved bundle.

```python
from career_task_similarity import CareerTaskSimilarity

model = CareerTaskSimilarity.load()
result = model.score(
    actions=["I recorded lap times and compared the measurements across sessions."],
    confirmed={"Monitoring": "I tracked stroke counts and reported changes to my coach."},
    method="lsa",  # Use "tfidf" for the lexical baseline.
)
for match in result.occupations[:3]:
    print(match.code, match.title, match.score, match.contributions[0].task)
```

## Training and scoring

- Fit on the `Core Tasks` field of the local O*NET-derived `nextplay_careers_ml.csv`, using `career_matching.occupation_tasks()`. The snapshot has 910 occupation IDs and 5,386 task entries. One occupation (`51-3023.00`) has no tasks and receives no score. There are 5,173 unique exact task strings. Repeated text stays associated with its original occupation and can influence model fitting. The underlying O*NET release is unverified.
- Both methods start with corpus-wide L2-normalized TF-IDF using English stop words, unigrams and bigrams, a minimum document frequency of two, and sublinear term frequency. The vocabulary has 9,138 terms. LSA adds randomized TruncatedSVD with seven iterations and seed 42, then L2-normalizes projected task and query vectors for cosine similarity.
- Score athlete-reported actions and the quotes behind confirmed skills. Deduplicate quotes across both sources and require at least three distinct known unigrams. For each quote, take a fractional mean over the strongest half of an occupation’s tasks, clipping negative similarities to zero and retaining zeros in the denominator. Then average across accepted quotes. This reduces the advantage of having more opportunities for a single high-scoring task. It does not remove every task-count effect, especially for occupations with very few tasks. Each returned contribution retains the original evidence quote, catalog task, cosine, and weighted share of the score.

## Configuration selection

Eight authored task-analogy probes specify one plausible reference SOC each. Select the LSA dimensionality by mean reciprocal rank (MRR) on those probes, breaking ties in favor of fewer components. This criterion measures retrieval of the specified reference, with no judgment about other valid occupations. The model and selection criteria were held fixed before evaluating the profiles below.

| Method | Components | TF-IDF matrix variance explained | Development MRR |
|---|---:|---:|---:|
| TF-IDF | — | — | 0.750 |
| LSA | 32 | 8.64% | 0.141 |
| LSA | **64** | **13.33%** | **0.473** |
| LSA | 128 | 20.30% | 0.330 |
| LSA | 256 | 30.54% | 0.450 |

64 dimensions had the highest development MRR among the tested LSA configurations. TF-IDF alone retrieved the chosen references better on these eight probes. The probes contain occupational vocabulary and may favor lexical matching. Explained variance describes the task representation, while MRR here describes retrieval on a small development sample.

## Held-out evaluation

The evaluation uses four existing Stage 5 fixtures and seven additional examples, including two paraphrase pairs and three low-evidence or irrelevant inputs. These profiles were separate from the eight development probes. The JSON report contains each input, top five occupation IDs and scores, up to three original task contributions per occupation, and score quantiles across all 910 occupations, including zeros.

| Held-out example | TF-IDF top three | LSA top three |
|---|---|---|
| Swimmer tracking lap times and strokes | Heat Treating Equipment Setters, Operators, and Tenders → Tutors → Art Therapists | Chemical Technicians → Ophthalmic Medical Technicians → Ophthalmic Medical Technologists |
| Volleyball player demonstrating technique and giving feedback | Gambling and Sports Book Writers and Runners → Video Game Designers → Gambling Dealers | Adapted Physical Education Specialists → Athletes and Sports Competitors → Dancers |
| Volleyball paraphrase about showing novices and adjusting form | Tax Preparers → Baristas → Umpires, Referees, and Other Sports Officials | Pressers, Textile, Garment, and Related Materials → Cutting and Slicing Machine Setters, Operators, and Tenders → Sewing Machine Operators |

For the volleyball example, the strongest contribution to the lexical leader was collecting cards or tickets from players. The LSA leader drew most strongly from giving students positive feedback in physical education. The paraphrase moved LSA into textile work. The top five shared one occupation across the swimmer pair for TF-IDF and zero for LSA. Both methods shared zero across the volleyball pair.

For the swimmer, TF-IDF assigned positive scores to 47 occupations, with a median of 0 and a 95th percentile of 0.021. LSA assigned positive scores to 899 occupations, with a median of 0.135 and a 95th percentile of 0.308. The two methods operate on different score distributions. A positive latent cosine is too broad to serve as an eligibility threshold.

Both methods abstained for the empty Stage 5 fixture, a short generic team statement, and an out-of-vocabulary input. An unrelated sentence about changing a display color still produced 156 positive lexical scores and 905 positive LSA scores. Vocabulary coverage is a basic abstention check. The caller needs to establish that an input describes the athlete’s own experience.

These results are diagnostics and qualitative examples. There are no independent relevance or readiness judgments for the held-out profiles, so the experiment does not establish recommendation accuracy or an improvement in it.

## Integration decision

Keep LSA offline for now. Its denser matches sometimes surface plausible parallels, but development retrieval, paraphrase stability, and the unrelated-input case give insufficient support for live reranking. A follow-up experiment can score both methods after the existing readiness and evidence gates, using fixed LLM hypotheses and blind human judgments on a fresh profile set. Compare within-group nDCG@3 against the existing Stage 5 rankings. If a method reliably improves task fit while preserving preparation and evidence checks, use its score as a bounded within-group ranking signal with a zero contribution for unscorable inputs.
