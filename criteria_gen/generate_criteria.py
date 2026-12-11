import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Literal, get_args
from zoneinfo import ZoneInfo

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from criteria_gen.grading_criteria import (
    generate_aspects,
    generate_grading_criteria_with_prompt,
)
from workflow import CARDS_PATH, output_directory, sample_nouns, validate_adjective

RubricStrategy = Literal["different_aspects", "literal_vs_tongue_in_cheek"]
RUBRIC_STRATEGIES = get_args(RubricStrategy)


def generate_rubrics(
    adjective: str, nouns: list[str], strategy: RubricStrategy = "different_aspects"
) -> list[tuple[dict[int, str], str]]:
    if strategy == "different_aspects":
        print(f"[{adjective}] Choosing distinct aspects with Claude...", flush=True)
        first_aspect, second_aspect = generate_aspects(adjective, nouns)
    elif strategy == "literal_vs_tongue_in_cheek":
        first_aspect = "A very literal, serious interpretation of the adjective"
        second_aspect = "A very tongue in cheek, unserious, possible reverse interpretation of the adjective"
    else:
        raise ValueError(f"Unknown rubric strategy: {strategy}")
    print(f"[{adjective}] Generating first criteria with Claude...", flush=True)
    rubric, prompt = generate_grading_criteria_with_prompt(adjective, nouns, first_aspect)
    print(f"[{adjective}] Generating alternative criteria with Claude...", flush=True)
    alternative, alternative_prompt = generate_grading_criteria_with_prompt(
        adjective, nouns, second_aspect
    )
    return [(rubric, prompt), (alternative, alternative_prompt)]


def criteria_as_lines(criteria: dict[int, str]) -> dict[int, list[str]]:
    return {score: description.split("\n") for score, description in criteria.items()}


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a five-score grading rubric.")
    parser.add_argument("adjective", help="Adjective to grade nouns against")
    parser.add_argument(
        "--strategy", choices=RUBRIC_STRATEGIES, default="different_aspects",
        help="Rubric generation strategy (default: different_aspects)",
    )
    args = parser.parse_args()
    try:
        adjective = validate_adjective(args.adjective)
    except ValueError as error:
        parser.error(str(error))

    nouns = sample_nouns()
    print("Selected 30 nouns for calibration.", flush=True)
    rubrics = generate_rubrics(adjective, nouns, args.strategy)

    root = Path("criteria").resolve()
    timestamp = datetime.now(ZoneInfo("America/Los_Angeles")).strftime("%Y%m%dT%H%M%S")
    directory = output_directory(root, timestamp, adjective)
    print(f"Writing criteria and prompts to {directory}...", flush=True)
    directory.mkdir(parents=True, exist_ok=False)
    for index, (criteria, criteria_prompt) in enumerate(rubrics, start=1):
        suffix = "" if index == 1 else "_2"
        criteria_name, prompt_name = f"criteria{suffix}.json", f"prompt{suffix}.txt"
        with (directory / criteria_name).open("x", encoding="utf-8") as file:
            json.dump(
                criteria_as_lines(criteria),
                file, ensure_ascii=False, indent=2,
            )
            file.write("\n")
        with (directory / prompt_name).open("x", encoding="utf-8", newline="") as file:
            file.write(criteria_prompt)
    print(directory / "criteria.json")


if __name__ == "__main__":
    main()
