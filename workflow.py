import random
from pathlib import Path

CARDS_PATH = Path(__file__).resolve().parent / "data" / "apples_to_apples_red_cards.txt"


def validate_adjective(value: str) -> str:
    adjective = value.strip()
    if (
        not adjective
        or adjective in {".", ".."}
        or "/" in adjective
        or "\\" in adjective
        or any(ord(char) < 32 or ord(char) == 127 for char in adjective)
    ):
        raise ValueError("The adjective must be a non-empty, safe directory name.")
    return adjective


def sample_nouns() -> list[str]:
    cards = [line.strip() for line in CARDS_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
    if len(cards) < 30:
        raise ValueError("The red card file must contain at least 30 non-empty cards.")
    nouns = random.sample(cards, 30)
    if len(set(nouns)) != len(nouns):
        raise ValueError("The sampled red cards must be unique.")
    return nouns


def output_directory(root: Path, timestamp: str, adjective: str) -> Path:
    root = root.resolve()
    directory = root / timestamp / validate_adjective(adjective)
    if directory.parent.resolve().parent != root or directory.resolve().parent != directory.parent.resolve():
        raise ValueError(f"The adjective directory must be inside {root}.")
    return directory
