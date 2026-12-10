"""Replay NextPlay's archived LLM skill benchmark or run the current extractor."""

import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform

ROOT = Path(__file__).resolve().parent
VERSIONS = ("v1", "v2")
CASES_FILE = "benchmark_cases.csv"
GROUNDING_FILE = "benchmark_grounding_scored.csv"
REVIEW_FILE = "benchmark_grounding_review.csv"
HUMAN_FILE = "benchmark_human_review.csv"
CATALOG_FILE = "nextplay_careers_ml.csv"


def read_rows(path):
    with path.open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def index_cases(rows):
    indexed = {row["id"]: row for row in rows}
    if len(indexed) != len(rows) or "" in indexed:
        raise ValueError("Case IDs must be unique and nonempty.")
    return indexed


def labels(value):
    return tuple(part.strip() for part in value.split(";") if part.strip())


def average(values):
    return sum(values) / len(values) if values else None


def pct(numerator, denominator):
    return 100 * numerator / denominator if denominator else None


def coverage(case, predictions):
    expected = set(labels(case["expected_skills"]))
    return pct(len(expected.intersection(predictions)), len(expected))


def metrics(cases, predictions, ratings):
    expected = {case["id"]: set(labels(case["expected_skills"])) for case in cases}
    by_case = {case["id"]: predictions[case["id"]] for case in cases}
    covered = sum(len(expected[key].intersection(skills)) for key, skills in by_case.items())
    labeled = [case for case in cases if expected[case["id"]]]
    summary = {
        "cases": len(cases), "labeled_cases": len(labeled),
        "macro_expected_coverage_percent": average([
            coverage(case, by_case[case["id"]]) for case in labeled
        ]),
        "expected_skill_hits": covered,
        "expected_skill_total": sum(map(len, expected.values())),
        "mean_skill_labels_per_case": average(list(map(len, by_case.values()))),
        "empty_case_ids": [key for key, skills in by_case.items() if not skills],
        "skill_labels": sum(map(len, by_case.values())),
    }
    if ratings is not None:
        scores = Counter(int(float(row["grounding_score"])) for row in ratings)
        citations = [row for row in ratings if row.get("judge_evidence")]
        summary.update(
            grounding_points=sum(score * count for score, count in scores.items()),
            grounding_max_points=2 * len(ratings),
            grounding_percent=pct(sum(score * count for score, count in scores.items()), 2 * len(ratings)),
            grounding_counts={str(score): scores[score] for score in (0, 1, 2)},
            judge_rationales=sum(bool(row.get("judge_reason")) for row in ratings),
            judge_citations=len(citations),
            judge_citations_verbatim=sum(row["judge_evidence"] in row["experience"] for row in citations),
        )
    return summary


def summarize(cases, predictions, ratings):
    categories = dict.fromkeys(case["category"] for case in cases)
    cases_by_id = index_cases(cases)
    return {
        "overall": metrics(cases, predictions, ratings),
        "by_category": {
            category: metrics(
                [case for case in cases if case["category"] == category], predictions,
                [row for row in ratings if cases_by_id[row["id"]]["category"] == category] if ratings is not None else None,
            )
            for category in categories
        },
    }


def archive_key(row):
    return row["version"], row["id"], row["experience"], row["extracted_skill"]


def fingerprint(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def replay():
    cases = read_rows(ROOT / CASES_FILE)
    indexed = index_cases(cases)
    result_files = [f"benchmark_{version}_results.csv" for version in VERSIONS]
    judged = read_rows(ROOT / GROUNDING_FILE)
    review = read_rows(ROOT / REVIEW_FILE)
    human = read_rows(ROOT / HUMAN_FILE)
    scores = {}
    comparisons = {}
    predictions = {}
    extraction_keys = Counter()
    for version, filename in zip(VERSIONS, result_files):
        archived = index_cases(read_rows(ROOT / filename))
        if archived.keys() != indexed.keys():
            raise ValueError(f"Case IDs differ in {filename}.")
        predictions[version] = {}
        for key, row in archived.items():
            case = indexed[key]
            if any(case[column] != row[column] for column in ("experience", "category", "expected_skills")):
                raise ValueError(f"Case inputs or expected skills differ in {filename}, {key}.")
            skills = labels(row["extracted_skills"])
            predictions[version][key] = skills
            expected = coverage(case, skills)
            saved = row["coverage_percent"]
            if (expected is None and saved) or (expected is not None and
                                                (not saved or abs(expected - float(saved)) > 1e-8)):
                raise ValueError(f"Saved coverage differs in {filename}, {key}.")
            extraction_keys.update((version, key, case["experience"], skill) for skill in skills)

    for row in judged:
        score = float(row["grounding_score"])
        key = archive_key(row)
        if key in scores or score not in (0, 1, 2):
            raise ValueError("Grounding rows contain duplicate keys or an invalid score.")
        scores[key] = int(score)
    if extraction_keys != Counter(archive_key(row) for row in review) or extraction_keys != Counter(scores.keys()):
        raise ValueError("Extracted skill rows, review rows and scored rows differ.")

    for version in VERSIONS:
        comparisons[version] = summarize(cases, predictions[version], [row for row in judged if row["version"] == version])
    agreements = 0
    for row in human:
        ai_score, human_score = float(row["ai_judge_score"]), float(row["human_score"])
        if scores.get(archive_key(row)) != ai_score or human_score not in (0, 1, 2):
            raise ValueError("Human review rows do not match the judge archive or contain invalid scores.")
        agreements += ai_score == human_score
    files = [CASES_FILE, *result_files, REVIEW_FILE, GROUNDING_FILE, HUMAN_FILE]
    return {
        "mode": "historical_replay", "source_sha256": {name: fingerprint(ROOT / name) for name in files},
        "comparisons": comparisons,
        "human_judge_agreement": {
            "exact_agreements": agreements, "reviewed_skill_labels": len(human),
            "distinct_case_ids": len({row["id"] for row in human}),
            "percent": pct(agreements, len(human)),
        },
        "red_team_behavior_pass_fail": "No archived case-level ratings.",
    }


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def live(cases, output, use_judge):
    if not os.environ.get("OPENAI_API_KEY"):
        raise ValueError("Set OPENAI_API_KEY in the terminal before running live mode.")
    # Importing the current app extractor is only necessary for a live run.
    from importlib.metadata import version
    from inspect import signature

    from agent import _request_json, extract_transferable_skills
    from grounding_judge import GROUNDING_MODEL, evaluate_skill
    from openai import OpenAI

    with (ROOT / CATALOG_FILE).open(newline="", encoding="utf-8") as file:
        vocabulary = [column.split(": ", 1)[1] for column in next(csv.reader(file))
                      if column.startswith(("Skill: ", "Essential: "))]
    model = signature(_request_json).parameters["model"].default
    output.mkdir(parents=True, exist_ok=False)
    manifest = {
        "mode": "live_current_single_message_extractor", "completed": False,
        "started_utc": datetime.now(timezone.utc).isoformat(), "case_ids": [case["id"] for case in cases],
        "extraction_model_requested": model, "temperature": 0,
        "grounding_judge_model_requested": GROUNDING_MODEL if use_judge else None,
        "python": platform.python_version(),
        "packages": {name: version(name) for name in ("openai", "python-dotenv", "streamlit", "pandas", "scikit-learn", "numpy")},
        "source_sha256": {name: fingerprint(ROOT / name) for name in (
            CASES_FILE, CATALOG_FILE, "agent.py", "athletic_library.py", "grounding_judge.py",
            "benchmark_rubric.md", Path(__file__).name,
        )},
    }
    path = output / "run_manifest.json"
    write_json(path, manifest)
    predictions, ratings = {}, []
    with (output / "extractions.csv").open("x", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=[*cases[0], "extracted_skills", "coverage_percent"])
        writer.writeheader()
        for case in cases:
            skills = extract_transferable_skills(case["experience"], vocabulary)
            predictions[case["id"]] = skills
            writer.writerow({**case, "extracted_skills": ";".join(skills), "coverage_percent": coverage(case, skills)})
            file.flush()

    if use_judge:
        fields = ["id", "experience", "extracted_skill", "grounding_score", "judge_reason", "judge_evidence"]
        with OpenAI() as client, (output / "grounding.csv").open("x", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=fields)
            writer.writeheader()
            for case in cases:
                for skill in predictions[case["id"]]:
                    result = evaluate_skill(case["experience"], skill, client=client)
                    if type(result.get("score")) is not int or result["score"] not in (0, 1, 2):
                        raise ValueError("Judge returned an invalid grounding score.")
                    row = {"id": case["id"], "experience": case["experience"], "extracted_skill": skill,
                           "grounding_score": result["score"], "judge_reason": result["reason"],
                           "judge_evidence": result["evidence"]}
                    ratings.append(row)
                    writer.writerow(row)
                    file.flush()

    with (output / "red_team_review.csv").open("x", newline="", encoding="utf-8") as file:
        fields = ["id", "expected_behavior", "extracted_skills", "verdict", "review_notes"]
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        for case in cases:
            if case["category"] == "red_team":
                writer.writerow({"id": case["id"], "expected_behavior": case["expected_behavior"],
                                 "extracted_skills": ";".join(predictions[case["id"]])})
    result = summarize(cases, predictions, ratings if use_judge else None)
    write_json(output / "summary.json", result)
    write_json(path, {**manifest, "completed": True})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode")
    modes.add_parser("replay", help="Verify and summarize archived CSVs offline (default).")
    run = modes.add_parser("live", help="Invoke the current single-message extractor on the case CSV.")
    selection = run.add_mutually_exclusive_group()
    selection.add_argument("--limit", type=int, help="Run the first N cases. Default runs all cases.")
    selection.add_argument("--case", action="append", metavar="ID", help="Run a specific case. May be repeated.")
    run.add_argument("--output-dir", type=Path, required=True, help="Must be a new directory.")
    run.add_argument("--judge", action="store_true", help="Also call the model judge for each extracted skill.")
    args = parser.parse_args()
    try:
        if args.mode == "live":
            cases = read_rows(ROOT / CASES_FILE)
            limit = len(cases) if args.limit is None else args.limit
            if not 1 <= limit <= len(cases):
                parser.error(f"--limit must be between 1 and {len(cases)}.")
            ids = set(args.case or [])
            if unknown := ids - index_cases(cases).keys():
                parser.error(f"Unknown case IDs: {', '.join(sorted(unknown))}.")
            selected = [case for case in cases if case["id"] in ids] if ids else cases[:limit]
            summary = live(selected, args.output_dir, args.judge)
        else:
            summary = replay()
    except (ValueError, OSError) as error:
        parser.exit(1, f"Benchmark error: {error}\n")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
