import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from criteria_gen.generate_criteria import (
    RUBRIC_STRATEGIES,
    RubricStrategy,
    criteria_as_lines,
    generate_rubrics,
)
from scoring.analysis import analyze_scores, format_score_analysis, write_score_analysis
from scoring.grading import ScoringModel
from scoring.score_nouns import score_rubrics
from workflow import output_directory, sample_nouns, validate_adjective

GREEN_CARDS_PATH = Path(__file__).resolve().parent / "data" / "apples_to_apples_green_cards.txt"


def select_adjectives(count: int) -> list[str]:
    cards = [
        line.strip()
        for line in GREEN_CARDS_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not 1 <= count <= len(cards):
        raise ValueError(f"The number of adjectives must be between 1 and {len(cards)}.")
    adjectives = [validate_adjective(card) for card in cards[:count]]
    if len(set(adjectives)) != len(adjectives):
        raise ValueError("The selected green cards must have distinct adjectives.")
    return adjectives


def process_adjective(
    adjective: str, directory: Path, model: ScoringModel = "haiku",
    strategy: RubricStrategy = "different_aspects",
) -> tuple[dict[str, int], dict[str, int]]:
    print(f"[{adjective}] Processing...", flush=True)
    nouns = sample_nouns()
    print(f"[{adjective}] Selected 30 nouns for calibration and scoring.", flush=True)
    generated = generate_rubrics(adjective, nouns, strategy)
    print(f"[{adjective}] Scoring both criteria with {model}...", flush=True)
    results = score_rubrics([criteria for criteria, _ in generated], adjective, nouns, model)
    agreements = [analyze_scores(first, second)["mean_absolute_difference"] for first, second in results]
    analysis = analyze_scores(results[0][0], results[1][0])
    report = format_score_analysis(analysis)
    print(f"[{adjective}] Score analysis:\n{report}", flush=True)

    directory.mkdir(exist_ok=False)
    for index, ((criteria, prompt), (scores, scores_2), agreement) in enumerate(
        zip(generated, results, agreements), start=1
    ):
        data = {
            "criteria": criteria_as_lines(criteria),
            "prompt": prompt.split("\n"),
            "scores": scores,
            "scores_2": scores_2,
            "agreement": {"mean_absolute_difference": agreement},
        }
        (directory / f"criteria_{index}.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    write_score_analysis(directory, analysis, report)
    print(f"[{adjective}] Wrote results to {directory}", flush=True)
    return results[0][0], results[1][0]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate criteria, score 30 nouns, and analyze the scores."
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--adjective", help="Adjective to grade nouns against")
    group.add_argument("--count", type=int, help="Number of green cards to process")
    parser.add_argument("--model", choices=("haiku", "jev"), default="haiku", help="Scoring model (default: haiku)")
    parser.add_argument(
        "--strategy", choices=RUBRIC_STRATEGIES, default="different_aspects",
        help="Rubric generation strategy (default: different_aspects)",
    )
    args = parser.parse_args()
    try:
        if args.adjective is not None:
            adjectives = [validate_adjective(args.adjective)]
        else:
            adjectives = select_adjectives(args.count)
        if any(adjective.casefold() in {"analysis.json", "analysis.md"} for adjective in adjectives):
            raise ValueError("An adjective cannot match a global analysis filename.")
    except ValueError as error:
        parser.error(str(error))

    root = Path("output").resolve()
    timestamp = datetime.now(ZoneInfo("America/Los_Angeles")).strftime("%Y%m%dT%H%M%S")
    directories = [output_directory(root, timestamp, adjective) for adjective in adjectives]
    run_directory = root / timestamp
    run_directory.mkdir(parents=True, exist_ok=False)

    errors: list[BaseException] = []
    first_scores: dict[tuple[str, str], int] = {}
    second_scores: dict[tuple[str, str], int] = {}
    with ThreadPoolExecutor(max_workers=5) as executor:
        futures = {
            executor.submit(process_adjective, adjective, directory, args.model, args.strategy): adjective
            for adjective, directory in zip(adjectives, directories)
        }
        for future in as_completed(futures):
            if future.cancelled():
                continue
            error = future.exception()
            if error is not None:
                print(f"Failed to process {futures[future]}: {error}", file=sys.stderr, flush=True)
                errors.append(error)
                for pending in futures:
                    pending.cancel()
            else:
                first, second = future.result()
                adjective = futures[future]
                first_scores.update({(adjective, noun): score for noun, score in first.items()})
                second_scores.update({(adjective, noun): score for noun, score in second.items()})
    if errors:
        raise errors[0]

    analysis = analyze_scores(first_scores, second_scores)
    report = format_score_analysis(analysis, pooled=True)
    print(f"[global] Score analysis:\n{report}", flush=True)
    write_score_analysis(run_directory, analysis, report)
    print(f"[global] Wrote analysis to {run_directory}", flush=True)


if __name__ == "__main__":
    main()
