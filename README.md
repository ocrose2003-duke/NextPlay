# NextPlay

NextPlay helps athletes describe what they did in sport, identify transferable skills they can support with evidence, and explore related work. Athletes can review and confirm suggested skills before seeing career directions, typical preparation, and next steps. The workspace keeps changes, saved roles, and actions in the current Streamlit session.

Two Streamlit entry points share this repository.

| Entry point | What it does | Credentials |
| --- | --- | --- |
| [`app.py`](app.py) | Athlete onboarding, evidence review, Career Discovery, Explore Similar Careers, and the personal workspace. | OpenAI API key for live model calls. |
| [`portfolio.py`](portfolio.py) | Project case study, walkthrough video, occupational landscape, benchmark, and downloadable evidence. | No API key required. |

Career Discovery uses confirmed skill evidence, interests, and occupation data. Optional LLM proposals must pass catalog, evidence, and readiness checks. The fitted 24-component PCA model powers **Explore Similar Careers** after an occupation is marked Interested. It does not rank personalized recommendations. The LSA and K-Means reranking experiments remain offline.

## Install and run

Use **Python 3.12** for Community Cloud and a matching local environment. The requirements also retain a Python 3.10 Streamlit pin for local use. Install the pinned dependencies from the repository root.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

In separate terminals with the environment activated:

```bash
python -m streamlit run app.py --server.port 8501
python -m streamlit run portfolio.py --server.port 8512
```

Open the product at [localhost:8501](http://localhost:8501/) and the portfolio at [localhost:8512](http://localhost:8512/). The walkthrough uses Streamlit's media route to serve the committed MP4. FFmpeg is unnecessary to run or deploy either app.

## Configure credentials

For local use, set `OPENAI_API_KEY` in your terminal environment or in the ignored `.streamlit/secrets.toml` file. The app also recognizes an ignored local `.env` file. Use your private key in place of the placeholder.

```toml
OPENAI_API_KEY = "YOUR_OPENAI_API_KEY"
```

For [Streamlit Community Cloud](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy), deploy **two separate apps** from the approved repository revision, one for each entry point. Choose Python 3.12 in Advanced settings. Put the real key in **Secrets** for the product app only. Streamlit exposes top-level secrets to the app without storing them in Git. Keep `NEXTPLAY_DEMO_MODE` unset for hosted use. See [Community Cloud secrets management](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management).

After the product URL is known, optionally configure the portfolio's top-level secrets or environment variables `NEXTPLAY_PORTFOLIO_APP_URL` and `NEXTPLAY_PORTFOLIO_SOURCE_URL` with the actual HTTPS links. Without them, the portfolio retains its local run instructions and downloadable resources.

Only enter information you are authorized to share. Reported evidence is sent to OpenAI when model-assisted features are used. Profile state is session-scoped.

## Repository structure

| Path | Contents |
| --- | --- |
| `app.py`, `agent.py`, `discovery.py`, `stage_five.py`, `workspace*.py`, `components/` | Product flow, evidence processing, ranking, and Streamlit components. |
| `portfolio.py`, `portfolio_assets/`, `static/nextplay-walkthrough.mp4` | Case study, diagram and chart templates, selected screenshots, occupational landscape, and compressed walkthrough. |
| `models/occupational_diversity/v1/` | Fitted scaler and PCA used for exploration, plus the experimental K-Means model, metadata, and cluster mapping. |
| `models/career_task_lsa/v1/` | Offline TF-IDF and SVD artifacts with training metadata. |
| `train_*.py`, `evaluate_*.py` | Training and evaluation programs, including offline PCA neighbor and diversity evaluations. |
| `nextplay_benchmark.py`, `benchmark_*.csv`, `BENCHMARK_SUBMISSION.md` | Historical LLM skill extraction benchmark, results, reviews, and reproduction instructions. |
| `tests/` | Automated regression tests for onboarding, recommendation evidence, workspace, and models. |

## Dataset and fitted files

NextPlay uses data derived from the [O*NET® Database](https://www.onetcenter.org/database.html) by the U.S. Department of Labor, Employment and Training Administration. O*NET® is its trademark. NextPlay joins and adapts the source tables and adds prepared fields and derived assets. The agency has not endorsed the modifications. See the [O*NET database license](https://www.onetcenter.org/license_db.html) and [release archive](https://www.onetcenter.org/db_releases.html). The exact release behind the local snapshot and the original embedding generation settings are unverified.

- [`nextplay_careers_ml.csv`](nextplay_careers_ml.csv) is the prepared catalog of 910 occupations. It contains codes, titles, tasks, preparation context, and 128 occupational ratings used for PCA. The task-search experiment uses 5,386 task entries from 909 occupations with tasks.
- `nextplay_augmented.csv`, `nextplay_embedding_lookup.csv`, and `nextplay_embeddings.npy` hold the separate 1,016-occupation embedding snapshot. The app checks code and title alignment before using the embeddings for occupational diversity.
- The root O*NET source CSVs include occupations, tasks, preparation and Job Zones, essential and transferable skills, abilities, and work activities. The prepared snapshot and fitted files are included so evaluation does not depend on fetching newer upstream data.
- The fitted files record their input snapshots and package versions. Keep scikit-learn at **1.7.2** with the other pinned scientific packages. See [career exploration](CAREER_EXPLORATION.md), [task similarity](CAREER_TASK_SIMILARITY.md), and [occupational diversity](OCCUPATIONAL_DIVERSITY.md) for provenance, fit, and offline evaluation instructions.

## Reproduce the benchmark and run the tests

```bash
python3 nextplay_benchmark.py replay
python -m unittest discover -s tests
```

The replay requires only Python 3.10 or later, the archived CSVs, and no API key or network. It rebuilds the historical V1 and V2 single-message skill-extraction results. Those metrics do not evaluate the current full product, career ranking, or the PCA model. See [the benchmark write-up](BENCHMARK_SUBMISSION.md) for scoring, archived cases, judge limitations, and separately documented optional fresh API runs.
