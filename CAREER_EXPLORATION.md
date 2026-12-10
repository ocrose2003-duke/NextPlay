# Explore Similar Careers

Stage 5 shows **Explore Similar Careers** below **Your next play** on any displayed career the athlete has marked **Interested**. Select a related career to open its occupational details in the existing detail layout. The destination shows the shared O*NET attributes, description, typical education and experience, and core tasks. The athlete can return to the saved career or the directions list. Related careers stay outside the recommendation list, readiness groups, and profile evidence. No compatibility or success score appears in the interface.

## Model and data flow

`career_exploration.CareerExploration.load()` reads the existing v1 artifact via the shared checksum and catalog validation in `occupational_diversity.load_fitted_occupation_model()`. It uses the fitted StandardScaler on the canonical 128 O*NET ratings, then transforms them with the fitted PCA estimator. It L2-normalizes all 24 component scores and uses cosine similarity to order eligible neighbors. The fitted models, training data, and original PCA and cluster columns were not regenerated. Retrieval uses neither K-Means assignments nor an athlete embedding.

The section shows three or four results, excluding the anchor, dismissed SOC codes, roles outside Job Zones 2–4, and repeated title families. The title check collapses punctuation, trailing comma or parenthesis qualifiers, and common seniority modifiers. It can still miss synonym titles or group meaningful subtypes. To keep the explanations grounded, candidates need at least one attribute rated 3.25 or higher in both occupations with ratings no more than 0.75 apart. Up to three shared attributes are ordered by the smaller standardized value, which favors attributes rated unusually high in both occupations. These attributes describe the pair; they are not PCA loadings or a causal decomposition of the distance.

Stage 5 builds the exploration payload separately after ranking and only for saved careers already visible in the session. It aligns by SOC code. A missing file, invalid bundle, or catalog mismatch leaves the section unavailable while career details and recommendations keep working. An unknown anchor or fewer than three explainable neighbors yields no links. The occupational comparison runs locally and requires no additional LLM request.

## Neighbor preservation

I used the same Job Zone, title, and explainability filters to compare nearest neighbors in the fitted PCA space and the full standardized feature space. Each method produced four results for all **761 eligible occupations**. This is a catalog-level preservation test, and the reference is another model of occupation similarity.

| Diagnostic | Result |
|---|---:|
| Average overlap with the standardized top four | **74.08%** |
| Same first neighbor | **62.42%** |
| Three or four shared neighbors | **562 of 761** |
| All four neighbors shared | **193 of 761** |
| Mean full-space cosine of PCA selections | **0.74595** |
| Mean full-space cosine of full-space selections | **0.75215** |

The mean reference cosine gap was 0.00621, although individual roles can move substantially. For 22 anchors, the lists shared only one neighbor. The reported overlap measures how much the projection changes retrieval. It does not establish that either method identifies pathways athletes would find useful or attainable.

| Anchor | What the PCA neighbors show |
|---|---|
| Graphic Designers | Both spaces returned the same four occupations in a different order. The link to Special Effects Artists and Animators shares thinking creatively, originality, and visual color discrimination. |
| Carpenters | Both spaces surfaced the same four trades in a different order. Stonemasons share visualization, static strength, and trunk strength. Actual trade preparation can differ. |
| Special Education Teachers, Secondary School | Both methods surfaced ordinary classroom teaching and training as alternatives. Middle School Teachers share learning strategies, instructing, and time management. Grade-level variants of the anchor were filtered out. |
| Market Research Analysts and Marketing Specialists | Both spaces returned Business Intelligence Analysts first and included Search Marketing Strategists. The Geographers link is a weaker career analogy. Ratings support overlap in data analysis, interpretation, and writing, with little indication of a common industry. |
| Geoscientists | Both returned Hydrologists first. PCA substituted Food Scientists and Technologists for Remote Sensing Scientists and Technologists. The food-science link reflects broad science and numerical abilities, but loses the more direct geoscience subject-matter connection. |

Additional examples for software, nursing, and solar installation are in `career_exploration_evaluation.json`, including the underlying paired O*NET ratings and the standardized-space comparison. The occupational data does not model individual qualifications, credential equivalence, employers, or actual career transitions.

## Why exploration instead of ranking

Phase 1 LSA had weaker development retrieval than lexical TF-IDF and unstable paraphrase behavior. The PCA/K-Means ranking experiment improved cluster coverage slightly while reducing SOC coverage, without evidence of improved recommendation quality. The current feature uses the fitted model to find occupations with similar recorded skill, ability, and activity profiles. The model decides which links appear after an explicit expression of interest. The live ranking, readiness gates, LLM validation, and dismissal behavior continue to use the existing pipeline. See [Phase 1](CAREER_TASK_SIMILARITY.md) and the [diversity experiment](OCCUPATIONAL_DIVERSITY.md).

## Reproduce

From the repository root, with the pinned Python environment:

```bash
python3 -B evaluate_career_exploration.py > career_exploration_evaluation.json
PYTHON_DOTENV_DISABLED=1 python3 -B -m unittest discover -s tests
python3 -B -m streamlit run app.py --server.address 127.0.0.1 --server.port 8508
```

Open [NextPlay on port 8508](http://localhost:8508) and complete onboarding through Career Discovery. Open any recommended career and mark it **Interested**. Scroll below **Your next play** to **Explore Similar Careers**. Open a related occupation, choose **Save to My Profile**, and find it under **My Profile → Saved careers → Explored occupations**. Interest selections belong to the current Streamlit session, so a fresh session requires a new selection. Use the pinned scikit-learn version from `requirements.txt` and restart the same server process when updating the inline component assets.
