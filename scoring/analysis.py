import json
import statistics
from collections.abc import Hashable
from pathlib import Path
from typing import TypeVar, TypedDict

ScoreKey = TypeVar("ScoreKey", bound=Hashable)


class ScoreCount(TypedDict):
    count: int
    percent: float


class Distribution(TypedDict):
    mean: float
    population_standard_deviation: float
    total_variation_from_uniform: float
    counts_by_score: dict[str, ScoreCount]


class ScoreAnalysis(TypedDict):
    noun_count: int
    mean_absolute_difference: float
    criteria_1: Distribution
    criteria_2: Distribution


def analyze_scores(first: dict[ScoreKey, int], second: dict[ScoreKey, int]) -> ScoreAnalysis:
    if not first or first.keys() != second.keys():
        raise ValueError("Both score sets must contain the same non-empty set of nouns.")
    if any(
        type(score) is not int or not 1 <= score <= 5
        for result in (first, second)
        for score in result.values()
    ):
        raise ValueError("Scores must be integers from 1 through 5.")

    first_values = list(first.values())
    second_values = [second[noun] for noun in first]
    distributions: list[Distribution] = []
    for values in (first_values, second_values):
        counts = {str(score): values.count(score) for score in range(1, 6)}
        percentages = {score: count * 100 / len(values) for score, count in counts.items()}
        distributions.append({
            "mean": statistics.fmean(values),
            "population_standard_deviation": statistics.pstdev(values),
            "total_variation_from_uniform": (
                sum(abs(percent / 100 - 0.2) for percent in percentages.values()) / 2
            ),
            "counts_by_score": {
                score: {"count": count, "percent": percentages[score]}
                for score, count in counts.items()
            },
        })

    mean_absolute_difference = statistics.fmean(
        abs(first[noun] - second[noun]) for noun in first
    )
    return {
        "noun_count": len(first),
        "mean_absolute_difference": mean_absolute_difference,
        "criteria_1": distributions[0],
        "criteria_2": distributions[1],
    }


def format_score_analysis(analysis: ScoreAnalysis, *, pooled: bool = False) -> str:
    singular = "adjective-noun pair" if pooled else "noun"
    plural = "adjective-noun pairs" if pooled else "nouns"
    lines = [
        f"Score analysis ({analysis['noun_count']} {plural})",
        f"Mean absolute difference: {analysis['mean_absolute_difference']:.2f}",
        f"  Average difference per {singular}: 0 means identical scores; 4 is the maximum difference.",
        "",
        "How to read the distributions:",
        "  Mean: average score; higher means stronger fit to the adjective.",
        "  Population standard deviation: score spread; higher means more spread, lower means less.",
        "  Total variation from uniform: 0 means evenly distributed; higher means less even.",
        f"  Score counts: 1 is the weakest fit and 5 the strongest; higher counts mean more {plural}.",
    ]
    max_count = max(
        entry["count"]
        for key in ("criteria_1", "criteria_2")
        for entry in analysis[key]["counts_by_score"].values()
    ) if pooled else 0
    bar_label = (
        f"Bar (50 # = {max_count} {singular if max_count == 1 else plural}; rounded)"
        if pooled else f"Bar (# = 1 {singular})"
    )
    for index, key in enumerate(("criteria_1", "criteria_2"), start=1):
        distribution = analysis[key]
        lines.extend([
            "",
            f"Criteria {index}:",
            f"  Mean: {distribution['mean']:.2f}",
            f"  Population standard deviation: {distribution['population_standard_deviation']:.2f}",
            f"  Total variation from uniform: {distribution['total_variation_from_uniform']:.2f}",
            f"  Score  Count  Percent  {bar_label}",
        ])
        for score, count in distribution["counts_by_score"].items():
            bar_length = (
                (count["count"] * 100 + max_count) // (2 * max_count)
                if pooled and max_count else count["count"]
            )
            bar = "#" * bar_length
            lines.append(f"  {score:>5}  {count['count']:>5}  {count['percent']:>6.1f}%  {bar}".rstrip())
    return "\n".join(lines)


def write_score_analysis(directory: Path, analysis: ScoreAnalysis, report: str) -> None:
    (directory / "analysis.json").write_text(
        json.dumps(analysis, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (directory / "analysis.md").write_text(f"{report}\n", encoding="utf-8")
