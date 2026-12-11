import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scoring.analysis import analyze_scores, format_score_analysis, write_score_analysis
from scoring.grading import ScoringModel, score_nouns, validate_criteria
from workflow import output_directory, sample_nouns, validate_adjective


def score_rubrics(
    rubrics: Sequence[Mapping[int, str] | Mapping[str, str | list[str]]],
    adjective: str,
    nouns: list[str],
    model: ScoringModel = "haiku",
) -> list[tuple[dict[str, int], dict[str, int]]]:
    def score_twice(rubric: Mapping[int, str] | Mapping[str, str | list[str]]) -> tuple[dict[str, int], dict[str, int]]:
        return (
            score_nouns(rubric, adjective, nouns, model),
            score_nouns(rubric, adjective, nouns, model),
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(score_twice, rubric) for rubric in rubrics]
        return [future.result() for future in futures]


def _latest_criteria_directory(criteria_root: Path, adjective: str) -> Path:
    criteria_root = criteria_root.resolve()
    if not criteria_root.is_dir():
        raise FileNotFoundError(f"Criteria directory does not exist: {criteria_root}")
    candidates = []
    for path in criteria_root.iterdir():
        if not path.is_dir():
            continue
        try:
            timestamp = datetime.strptime(path.name, "%Y%m%dT%H%M%S%z")
        except ValueError:
            try:
                timestamp = datetime.strptime(path.name, "%Y%m%dT%H%M%S")
            except ValueError:
                continue
            timestamp = timestamp.replace(tzinfo=ZoneInfo("America/Los_Angeles"), fold=1)
        adjective_directory = path / adjective
        if not adjective_directory.is_dir():
            continue
        if path.resolve().parent != criteria_root or adjective_directory.resolve().parent != path.resolve():
            raise ValueError("The adjective directory must be inside ./criteria.")
        candidates.append((timestamp.timestamp(), path.name, adjective_directory))
    if not candidates:
        raise FileNotFoundError(f"No timestamped criteria directories found for {adjective!r} in {criteria_root}")
    return max(candidates, key=lambda candidate: (candidate[0], candidate[1]))[2]


def main() -> None:
    parser = argparse.ArgumentParser(description="Score 30 red cards using two grading rubrics.")
    parser.add_argument("adjective", help="Adjective to grade nouns against")
    parser.add_argument("--criteria-dir", type=Path, help="Directory containing both criteria JSON files")
    parser.add_argument("--model", choices=("haiku", "jev"), default="haiku", help="Scoring model (default: haiku)")
    args = parser.parse_args()
    try:
        adjective = validate_adjective(args.adjective)
    except ValueError as error:
        parser.error(str(error))

    criteria_root = Path("criteria").resolve()
    latest_directory = _latest_criteria_directory(criteria_root, adjective)
    criteria_directory = args.criteria_dir or latest_directory
    if not criteria_directory.is_dir():
        raise FileNotFoundError(f"Criteria directory does not exist: {criteria_directory}")

    criteria_bytes = [
        (criteria_directory / name).read_bytes() for name in ("criteria.json", "criteria_2.json")
    ]
    rubrics = [json.loads(contents) for contents in criteria_bytes]
    for rubric in rubrics:
        if not isinstance(rubric, dict):
            raise ValueError("Criteria must be a JSON object with scores 1 through 5.")
        validate_criteria(rubric)

    nouns = sample_nouns()
    print("Selected 30 nouns for scoring.", flush=True)
    print(f"Scoring both criteria with {args.model} using {criteria_directory}...", flush=True)
    results = score_rubrics(rubrics, adjective, nouns, args.model)

    agreements = [analyze_scores(first, second)["mean_absolute_difference"] for first, second in results]
    analysis = analyze_scores(results[0][0], results[1][0])
    analysis_report = format_score_analysis(analysis)
    print(analysis_report, flush=True)

    scores_root = Path("scores").resolve()
    timestamp = datetime.now(ZoneInfo("America/Los_Angeles")).strftime("%Y%m%dT%H%M%S")
    directory = output_directory(scores_root, timestamp, adjective)
    print(f"Writing scores and criteria to {directory}...", flush=True)
    directory.mkdir(parents=True, exist_ok=False)
    for index, ((first, second), agreement, contents) in enumerate(zip(results, agreements, criteria_bytes), start=1):
        suffix = "" if index == 1 else "_2"
        with (directory / f"scores{suffix}.json").open("x", encoding="utf-8") as file:
            json.dump({
                "scores": first,
                "scores_2": second,
                "agreement": {"mean_absolute_difference": agreement},
            }, file, ensure_ascii=False, indent=2)
            file.write("\n")
        (directory / f"criteria{suffix}.json").write_bytes(contents)
    write_score_analysis(directory, analysis, analysis_report)
    print(directory)


if __name__ == "__main__":
    main()
