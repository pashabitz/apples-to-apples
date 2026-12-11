import logging
from pathlib import Path
from typing import TypeVar

from anthropic import Anthropic
from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError

OutputT = TypeVar("OutputT", bound=BaseModel)
_MAX_VALIDATION_ATTEMPTS = 3
_logger = logging.getLogger(__name__)


def structured_output(
    prompt: str, output_schema: type[OutputT], *, max_tokens: int = 1024
) -> OutputT:
    """Return a validated response from Claude Haiku 4.5."""
    load_dotenv(Path(__file__).parent / ".env")
    with Anthropic() as client:
        attempt = 1
        while True:
            try:
                response = client.messages.parse(
                    model="claude-haiku-4-5-20251001",
                    max_tokens=max_tokens,
                    messages=[{"role": "user", "content": prompt}],
                    output_format=output_schema,
                )
            except ValidationError:
                if attempt >= _MAX_VALIDATION_ATTEMPTS:
                    raise
                _logger.warning(
                    "Claude structured response failed validation; retrying (attempt %d of %d)",
                    attempt + 1,
                    _MAX_VALIDATION_ATTEMPTS,
                )
                attempt += 1
                continue

            if response.stop_reason != "end_turn" or response.parsed_output is None:
                raise RuntimeError(
                    f"Claude did not return a complete structured response "
                    f"(stop reason: {response.stop_reason!r})"
                )
            return response.parsed_output
