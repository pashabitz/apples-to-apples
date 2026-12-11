from collections.abc import Mapping
import json
from math import floor, isfinite
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel, Field
from typesafe_sdk import Score, TypeSafeClient

from claude import structured_output

ScoringModel = Literal["jev", "haiku"]
SCORING_INSTRUCTIONS = (
    "Score how well the noun fits the adjective using the rubric's thresholds. "
    "Select the highest score when its criterion is met; do not add requirements."
)


class NounScore(BaseModel):
    score: int = Field(ge=1, le=5, strict=True)


def validate_criteria(
    criteria: Mapping[int, str] | Mapping[str, str | list[str]],
) -> list[str]:
    """Return the five descriptions in score order."""
    if set(criteria) not in (set(range(1, 6)), {str(i) for i in range(1, 6)}):
        raise ValueError("Criteria must contain exactly scores 1 through 5.")
    normalized = {str(key): value for key, value in criteria.items()}
    descriptions = []
    for i in range(1, 6):
        value = normalized[str(i)]
        if isinstance(value, list):
            if not all(isinstance(line, str) for line in value):
                raise ValueError("Each criterion must be a string or an array of strings.")
            value = "\n".join(value)
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Each criterion must be non-empty text.")
        descriptions.append(value)
    return descriptions


def score_nouns(
    criteria: Mapping[int, str] | Mapping[str, str | list[str]],
    adjective: str,
    nouns: list[str],
    model: ScoringModel = "haiku",
) -> dict[str, int]:
    """Score each noun on the rubric's 1-5 scale."""
    descriptions = validate_criteria(criteria)
    if not adjective.strip():
        raise ValueError("The adjective must not be empty.")
    if not nouns or any(not noun.strip() for noun in nouns):
        raise ValueError("Provide at least one non-empty noun, with no empty entries.")
    if len(set(nouns)) != len(nouns):
        raise ValueError("Nouns must be unique.")
    if model not in ("jev", "haiku"):
        raise ValueError(f"Unknown scoring model: {model!r}")

    if model == "haiku":
        results = {}
        for noun in nouns:
            prompt = (
                f"{SCORING_INSTRUCTIONS}\n"
                "Return a single integer score from 1 to 5.\n"
                + json.dumps(
                    {
                        "criteria": {str(i): text for i, text in enumerate(descriptions, start=1)},
                        "adjective": adjective,
                        "noun": noun,
                    },
                    ensure_ascii=False,
                )
            )
            results[noun] = structured_output(prompt, NounScore).score
        return results

    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
    question = Score(
        instructions=SCORING_INSTRUCTIONS,
        criteria=descriptions,
    )
    results: dict[str, int] = {}
    with TypeSafeClient(model="jev-latest") as client:
        for noun in nouns:
            response = client.system_one(
                state={"noun": noun, "adjective": adjective},
                questions={"fit": question},
            )
            score = response.scores["fit"].score
            if not isfinite(score) or not 0 <= score <= 4:
                raise ValueError(f"Invalid Jev score for {noun!r}: {score}")
            results[noun] = floor(score + 1.5)
    return results
