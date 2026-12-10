# Occupational diversity with PCA and K-Means

**Decision.** Keep Stage 5 on the current production ranking. The PCA and K-Means experiment changed visible career lists, but it did not consistently broaden them. Both the Phase 1 LSA artifacts and this experiment remain available for review.

## Reproduce

Run from the repository root with the Python dependencies in `requirements.txt`. The portfolio PDF also requires R with `jsonlite`. These commands train locally and evaluate without an OpenAI request.

```bash
LOKY_MAX_CPU_COUNT=1 python3 -B train_occupational_diversity.py
PYTHON_DOTENV_DISABLED=1 python3 -B evaluate_occupational_diversity.py > occupational_diversity_evaluation.json
Rscript --vanilla plot_occupational_diversity.R
PYTHON_DOTENV_DISABLED=1 python3 -B -m unittest discover -s tests
```

The saved bundle contains the fitted StandardScaler, PCA, and K-Means objects. The metadata records the dataset and feature hashes, package versions, seeds, feature diagnostics, dimensionality and clustering sweeps, and cluster profiles. The mapping CSV includes the SOC code, title, new cluster ID, and the first two PC coordinates. A local retrain reproduced the selected diagnostics, PCA scores, and membership assignments. The loader verifies feature alignment and the saved bundle checksum. Load only trusted joblib artifacts.

## Occupational features and model choice

The model uses 910 occupations from the local O*NET-derived `nextplay_careers_ml.csv` snapshot. Its 128 features are 10 essential skills, 25 transferable skills, 52 abilities, and 41 work activities. The input excludes IDs, titles, preparation data, embeddings, and the legacy PCA and cluster columns. The dataset’s exact upstream O*NET release is unverified. No athlete profiles were used to fit the occupational model.

All 128 features were complete, finite, and within the 1–5 importance scale. Feature means ranged from 1.14 to 4.23, standard deviations from 0.23 to 1.03, and sample skewness from −0.95 to 3.16. StandardScaler gives each attribute unit variance so a higher-variance attribute does not dominate solely through its scale. This still treats the rating distances as comparable, and groups with more or more strongly correlated attributes can have more influence. There were 220 of 8,128 feature pairs with absolute Pearson correlation of at least 0.80. Equipment Maintenance and Repairing correlated at 0.976.

Full PCA without whitening retained 66.7% of variance at 4 components, 80.5% at 12, 83.6% at 16, **87.4% at 24**, and 90.0% at 32. I selected 24 as the smallest tested choice reaching 85%. K-Means uses Euclidean distance on the unwhitened scores, preserving the greater influence of the high-variance PCs. PCA-space reranking separately uses cosine on L2-normalized projections.

Each K-Means candidate used 20 restarts for each of five seeds (42–46). The selected seed-42 model had the highest silhouette among candidates with every cluster at least 3% of the catalog across seeds and mean pairwise adjusted Rand index (ARI) of at least 0.70. The table reports inertia and sizes from seed 42. I used ARI to check sensitivity to initialization on this catalog. This says nothing about stability on a different occupation dataset.

| Clusters | Silhouette | Inertia | Cluster sizes | Mean pairwise ARI |
|---:|---:|---:|---|---:|
| **4** | **0.184** | 52,279 | 143, 308, 227, 232 | **0.970** |
| 6 | 0.163 | 45,231 | 196, 169, 135, 108, 125, 177 | 0.943 |
| 8 | 0.150 | 41,312 | 149, 156, 120, 81, 115, 109, 103, 77 | 0.908 |
| 10 | 0.139 | 38,592 | 82, 73, 138, 106, 89, 77, 63, 105, 74, 103 | 0.880 |
| 12 | 0.141 | 36,488 | 62, 95, 138, 73, 71, 66, 64, 56, 59, 92, 73, 61 | 0.830 |
| 16 | 0.133 | 33,683 | 59, 67, 40, 56, 39, 54, 46, 72, 37, 107, 56, 63, 77, 48, 47, 42 | 0.654 |

Inertia falls as the number of clusters grows. The 16-cluster model failed the stability minimum. Although the 4-cluster solution was comparatively stable, its low silhouette indicates considerable overlap. Its strongest contrasts are interpretable as group averages. Cluster IDs are arbitrary and carry no readiness meaning.

| Cluster | Largest standardized contrasts with the full catalog | Nearest occupations to the centroid |
|---:|---|---|
| 0 | Lower decision-making and problem-solving (−1.30 SD), complex problem-solving (−1.27), and deductive reasoning (−1.25) | Amusement and Recreation Attendants, Mail Clerks and Mail Machine Operators |
| 1 | Lower multilimb coordination (−1.09), arm-hand steadiness (−1.07), and manual dexterity (−1.07) | Logistics Analysts, Climate Change Policy Analysts |
| 2 | Higher problem sensitivity (+0.66), time sharing (+0.65), and documenting information (+0.65) | Occupational Health and Safety Technicians, Conservation Scientists |
| 3 | Higher equipment maintenance (+1.29), repairing (+1.27), and mechanical equipment maintenance (+1.24) | Print Binding and Finishing Workers, Aircraft Structure, Surfaces, Rigging, and Systems Assemblers |

## Stage 5 diversity experiment

The benchmark calls the existing Stage 5 profile, matching, readiness, hypothesis-validation, merge, and card-payload functions. Production retains its existing embedding/SOC diversity. Each alternative operates on those same merged candidates, which isolates the effect of adding diversity to the final visible list and also limits the experiment to candidates the production shortlist already surfaced. Replay mode supplies fixed synthetic hypotheses through the normal validator and exercises a dismissal. The replay is a controlled software test. It does not represent live LLM performance.

The alternatives pin the first result and choose the rest of the top three from each readiness group. A candidate’s existing raw relevance can fall at most 0.05 below either the best remaining candidate or the corresponding production slot. The selection applies a penalty for maximum similarity to an already selected candidate, retaining the existing validated-pick bonus in the comparison. Each alternative preserves the approved candidate set and original card objects. The similarity measures were:

- **PCA** uses PCA-space cosine rescaled to [0, 1].
- **K-Means** applies a same-cluster penalty.
- **Hybrid** blends 50% of the production embedding/SOC similarity, 25% PCA similarity, and 25% same-cluster similarity.
- **Controls** apply the same final-stage policy with either production embedding/SOC similarity or relevance alone.

The development set uses four profiles, including Stage 5 fixtures A and B. I swept penalty weights 0.04, 0.08, and 0.12 there and froze the weights before evaluating the ten held-out profiles, including fixtures C and D. Selection prioritized passing the gates, then decreasing full-attribute cosine, gaining cluster coverage, preserving relevance, and using the lower weight. The hybrid at 0.08 was the highest-ranked development ML comparator, but it failed the development gate. The held-out comparison likewise did not support integration.

The gate required at least +0.10 mean cluster coverage and −0.015 mean full-attribute cosine, no mean SOC or evidence-rate loss, at most +0.015 embedding cosine, and relevance loss no greater than 0.01 on average or 0.025 in any group. These are experiment decision thresholds, not validated thresholds for what users value. Each score below averages across 32 nonempty held-out profile/mode/readiness groups. Pairwise averages omit groups with fewer than two cards.

| Held-out method | Clusters per group ↑ | SOC major groups ↑ | Full-attribute cosine ↓ | Embedding cosine ↓ | Current relevance ↑ |
|---|---:|---:|---:|---:|---:|
| Production | 1.469 | 1.969 | 0.474 | 0.550 | 0.332 |
| Final relevance control | 1.438 | 1.844 | 0.486 | 0.557 | 0.333 |
| Final embedding control, 0.08 | 1.406 | 1.906 | 0.495 | 0.552 | 0.333 |
| PCA, 0.08 | 1.469 | 1.750 | 0.481 | 0.560 | 0.333 |
| K-Means, 0.04 | 1.531 | 1.813 | 0.475 | 0.557 | 0.333 |
| Hybrid, 0.08 | 1.531 | 1.813 | 0.475 | 0.556 | 0.333 |

The hybrid gained 0.063 clusters per group but lost 0.156 SOC groups and increased full-attribute cosine by 0.001. Mean existing relevance rose 0.0010, with a worst group loss of 0.0022. All methods retained the readiness and grounding gates, dismissed no roles back into the results, and averaged 93.75% action-or-confirmed evidence coverage per visible group. The no-evidence fixture stayed empty. The fixed replays yielded 31 approved hypotheses before dismissal filtering. No independent athlete or counselor ratings were collected. The sample is small, and the reused modes are paired tests of the same profiles, not independent observations.

### Visible examples

For the volleyball profile’s offline Transferable Pathways, production displayed **Special Education Teachers, Secondary School → Recreation Workers → Training and Development Specialists**. The hybrid displayed **Special Education Teachers, Secondary School → Recreation Workers → Tutors**. Both lists covered two fitted clusters. A Streamlit test verified the real card payload with the counterfactual injected only during the test.

For the programming profile’s fixed-replay Stretch Opportunities, production displayed **Computer Systems Analysts → Database Administrators → Geoscientists, Except Hydrologists and Geographers**. The hybrid displayed **Computer Systems Analysts → Web and Digital Interface Designers → Database Administrators**. The mean relevance was higher, but cluster and SOC counts each dropped by one. Across the full held-out set, the hybrid changed order or membership in 9 of 32 groups and changed membership in 5. It changed membership in 4 groups relative to the relevance-only control. These changes establish that the learned signals can affect Stage 5 output in the experiment. The current app has no dependency on the trial model or its artifacts.

## Relation to Phase 1

The Phase 1 task model had weaker development retrieval than TF-IDF (MRR 0.473 versus 0.750), unstable paraphrase results, and overly broad positive similarities for irrelevant inputs. PCA and K-Means address a different problem and are better suited to *measuring occupational differences* from structured O*NET attributes. This experiment does not establish that adding them improves NextPlay’s recommendations. Its evidence supports retaining the current production method, with the new artifacts, report, and portfolio figures documenting the tradeoffs.
