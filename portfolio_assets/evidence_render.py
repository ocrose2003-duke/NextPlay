"""Read and format the source evidence displayed by the standalone portfolio."""

import csv
from html import escape
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from nextplay_benchmark import replay

ROOT = Path(__file__).resolve().parents[1]
BENCHMARK_FILES = (
    "nextplay_benchmark.py", "BENCHMARK_SUBMISSION.md", "benchmark_cases.csv", "benchmark_rubric.md",
    "benchmark_v1_results.csv", "benchmark_v2_results.csv", "benchmark_grounding_review.csv",
    "benchmark_grounding_scored.csv", "benchmark_human_review.csv", "grounding_judge.py",
    "agent.py", "athletic_library.py", "requirements.txt", "nextplay_careers_ml.csv",
)
ML_FILES = (
    "nextplay_careers_ml.csv", "CAREER_TASK_SIMILARITY.md", "OCCUPATIONAL_DIVERSITY.md",
    "CAREER_EXPLORATION.md", "career_task_similarity_evaluation.json",
    "occupational_diversity_evaluation.json", "career_exploration_evaluation.json",
    "nextplay_pca_integration_audit.json", "train_career_task_similarity.py", "train_occupational_diversity.py",
    "evaluate_career_task_similarity.py", "evaluate_occupational_diversity.py", "evaluate_career_exploration.py",
    "portfolio_assets/build_landscape.py", "requirements.txt",
    "models/career_task_lsa/v1/metadata.json", "models/career_task_lsa/v1/model.joblib",
    "models/occupational_diversity/v1/metadata.json", "models/occupational_diversity/v1/model.joblib",
    "models/occupational_diversity/v1/occupation_clusters.csv",
)


def archive(paths, readme):
    output = BytesIO()
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as bundle:
        bundle.writestr("START_HERE.txt", readme)
        for path in paths:
            bundle.write(ROOT / path, path)
    return output.getvalue()


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def bars(rows, maximum, label):
    lines = []
    for name, value, display, color in rows:
        lines.append(
            f'<li><span>{escape(name)}</span><i class="{color}" style="--bar:{value / maximum:.3%}"></i>'
            f'<b>{escape(display)}</b></li>'
        )
    return f'<ul class="bars" aria-label="{escape(label, quote=True)}">{"".join(lines)}</ul>'


def benchmark_content():
    evidence = replay()
    summary = [evidence["comparisons"][version]["overall"] for version in ("v1", "v2")]
    before, after = summary
    counts = [row["grounding_counts"] for row in summary]
    total = sum(counts[0].values())
    stacks = []
    for version, series in zip(("V1", "V2"), counts):
        chunks = "".join(
            f'<span class="label-{key}" style="width:{value / total:.3%}" '
            f'title="{name}: {value}">{value}</span>'
            for key, name in (("0", "Unsupported"), ("1", "Plausible"), ("2", "Directly supported"))
            if (value := series[key])
        )
        text = f'{series["0"]} unsupported, {series["1"]} plausible, {series["2"]} directly supported'
        stacks.append(
            f'<div class="stack"><b>{version}</b><div class="stack-line" role="img" aria-label="{text}">{chunks}</div>'
            f'<strong>{sum(series.values())}</strong></div><p class="stack-caption">{text}</p>'
        )

    ids = ("B17", "B12")
    cases = []
    datasets = []
    for item in ("benchmark_cases.csv", "benchmark_v1_results.csv", "benchmark_v2_results.csv"):
        with (ROOT / item).open(newline="", encoding="utf-8") as file:
            datasets.append({row["id"]: row for row in csv.DictReader(file) if row["id"] in ids})
    inputs, v1, v2 = datasets
    notes = {
        "B17": ("Unsupported leadership", "All six V1 labels received a grounding score of 0. V2 abstained."),
        "B12": ("Poster design and hockey", "V2 correctly retained Coordination (2/2), but poster design did not establish Technology Design (0/2)."),
    }
    for case in ids:
        title, note = notes[case]
        labels = [escape(data[case]["extracted_skills"].replace(";", " · ") or "No labels") for data in (v1, v2)]
        cases.append(
            f'<article><p class="mono section-label">{case}</p><h3>{title}</h3>'
            f'<blockquote>{escape(inputs[case]["experience"])}</blockquote>'
            f'<dl><dt>V1</dt><dd>{labels[0]}</dd><dt>V2</dt><dd>{labels[1]}</dd></dl><p>{note}</p></article>'
        )

    def comparison(metric):
        return bars([
            (version, row[metric], f'{row[metric]:.1f}%', color)
            for version, row, color in zip(("V1", "V2"), summary, ("ink", "blue"))
        ], 100, metric.replace("_", " "))

    return {
        "case_count": before["cases"],
        "unsupported_reduction": f'{100 * (1 - counts[1]["0"] / counts[0]["0"]):.1f}%',
        "ground_delta": f'+{after["grounding_percent"] - before["grounding_percent"]:.1f}',
        "stacked": "".join(stacks),
        "coverage_chart": comparison("macro_expected_coverage_percent"),
        "grounding_chart": comparison("grounding_percent"),
        "abstention_chart": bars([
            (version, len(row["empty_case_ids"]), f'{len(row["empty_case_ids"])} / {row["cases"]}', color)
            for version, row, color in zip(("V1", "V2"), summary, ("ink", "blue"))
        ], before["cases"], "Cases with no labels"),
        "human_agreement": f'{evidence["human_judge_agreement"]["exact_agreements"]} / {evidence["human_judge_agreement"]["reviewed_skill_labels"]}',
        "benchmark_cases": "".join(cases),
    }


def ml_content():
    lsa = read_json("models/career_task_lsa/v1/metadata.json")
    diversity = read_json("occupational_diversity_evaluation.json")
    metadata = read_json("models/occupational_diversity/v1/metadata.json")
    preservation = read_json("career_exploration_evaluation.json")
    selection = lsa["selection"]
    baseline = selection["tfidf_baseline"]["mrr"]
    ratios = metadata["pca"]["explained_variance_ratios"]
    dimensions = metadata["pca"]["selected_components"]
    heldout = diversity["heldout"]
    methods = ("production", "pca", "kmeans", "hybrid")
    method_names = ("Production", "PCA", "K-Means", "Hybrid")
    table = "".join(
        f'<tr><th scope="row">{name}</th>' + "".join(
            f'<td>{heldout[method]["summary"][metric]:.3f}</td>'
            for metric in ("cluster_coverage", "soc_coverage", "attribute_cosine", "mean_relevance")
        ) + "</tr>"
        for method, name in zip(methods, method_names)
    )

    return {
        "occupation_count": metadata["dataset"]["occupations"],
        "feature_count": len(metadata["feature_columns"]),
        "pca_dimensions": dimensions,
        "variance_retained": f"{sum(ratios[:dimensions]):.1%}",
        "mrr_chart": bars([("TF-IDF", baseline, f"{baseline:.3f}", "blue")] + [
            (f'SVD {row["components"]}', row["mrr"], f'{row["mrr"]:.3f}', "ink")
            for row in selection["lsa_sweep"]
        ], 1, "Development mean reciprocal rank"),
        "variance_chart": bars([
            (f"{count} PCs", sum(ratios[:count]), f"{sum(ratios[:count]):.1%}", "blue" if count == dimensions else "ink")
            for count in (4, 12, 16, 24, 32)
        ], 1, "Cumulative explained variance"),
        "diversity_rows": table,
        "neighbor_overlap": f'{preservation["mean_neighbor_overlap"]:.1%}',
        "first_neighbor": f'{preservation["same_first_neighbor_rate"]:.1%}',
        "cosine_pca": f'{preservation["mean_reference_cosine"]["pca"]:.3f}',
        "cosine_full": f'{preservation["mean_reference_cosine"]["standardized"]:.3f}',
        "eligible_count": preservation["eligible_occupations"],
    }
