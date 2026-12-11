import json
import unittest
from unittest.mock import patch

import httpx2
from anthropic import Anthropic, BadRequestError
from pydantic import BaseModel, ValidationError

from claude import structured_output
from criteria_gen.grading_criteria import _Criteria


class Answer(BaseModel):
    value: str


def message(text: str, stop_reason: str = "end_turn") -> dict:
    return {
        "id": "msg_test",
        "type": "message",
        "role": "assistant",
        "model": "claude-haiku-4-5-20251001",
        "content": [{"type": "text", "text": text}],
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": 1, "output_tokens": 1},
    }


class StructuredOutputTests(unittest.TestCase):
    def call_with_response(self, payload: dict, status_code: int = 200):
        requests = []

        def respond(request: httpx2.Request) -> httpx2.Response:
            requests.append(json.loads(request.content))
            return httpx2.Response(status_code, json=payload)

        http_client = httpx2.Client(transport=httpx2.MockTransport(respond))
        client = Anthropic(api_key="test-key", http_client=http_client)
        with patch("claude.Anthropic", return_value=client):
            result = structured_output("Say hello", Answer, max_tokens=50)
        return result, requests

    def test_sends_schema_and_returns_typed_output(self):
        result, requests = self.call_with_response(message('{"value":"hello"}'))

        self.assertEqual(result, Answer(value="hello"))
        self.assertEqual(requests[0]["model"], "claude-haiku-4-5-20251001")
        self.assertEqual(requests[0]["max_tokens"], 50)
        self.assertEqual(requests[0]["messages"], [{"role": "user", "content": "Say hello"}])
        output_format = requests[0]["output_config"]["format"]
        self.assertEqual(output_format["type"], "json_schema")
        self.assertEqual(output_format["schema"]["properties"]["value"]["type"], "string")

    def test_rejects_incomplete_response_even_if_json_is_valid(self):
        with self.assertRaisesRegex(RuntimeError, "max_tokens"):
            self.call_with_response(message('{"value":"hello"}', "max_tokens"))

    def test_rejects_invalid_structured_output(self):
        with self.assertRaises(ValidationError):
            self.call_with_response(message('{"value":12}'))

    def test_retries_empty_rubric_explanation_and_returns_valid_response(self):
        requests = []
        rubric = {
            str(i): {
                "description": f"Level {i}",
                "examples": [{"noun": "a lantern", "explanation": "It fits."}],
            }
            for i in range(1, 6)
        }
        invalid = json.loads(json.dumps(rubric))
        invalid["4"]["examples"][0]["explanation"] = ""
        responses = iter([invalid, rubric])

        def respond(request: httpx2.Request) -> httpx2.Response:
            requests.append(json.loads(request.content))
            return httpx2.Response(200, json=message(json.dumps(next(responses))))

        http_client = httpx2.Client(transport=httpx2.MockTransport(respond))
        client = Anthropic(api_key="test-key", http_client=http_client)
        with patch("claude.Anthropic", return_value=client), self.assertLogs("claude", "WARNING"):
            result = structured_output("Generate rubric", _Criteria, max_tokens=2048)

        self.assertEqual(result.score_4.examples[0].explanation, "It fits.")
        self.assertEqual(len(requests), 2)
        self.assertEqual(requests[0], requests[1])

    def test_validation_retries_are_bounded_and_last_error_propagates(self):
        requests = []

        def respond(request: httpx2.Request) -> httpx2.Response:
            requests.append(request)
            return httpx2.Response(200, json=message('{"value":12}'))

        http_client = httpx2.Client(transport=httpx2.MockTransport(respond))
        client = Anthropic(api_key="test-key", http_client=http_client)
        with patch("claude.Anthropic", return_value=client), self.assertLogs("claude", "WARNING"):
            with self.assertRaises(ValidationError) as error:
                structured_output("Say hello", Answer)
        self.assertEqual(len(requests), 3)
        self.assertEqual(error.exception.errors()[0]["loc"], ("value",))

    def test_propagates_api_errors(self):
        with self.assertRaises(BadRequestError):
            self.call_with_response(
                {"type": "error", "error": {"type": "invalid_request_error", "message": "bad request"}},
                status_code=400,
            )


if __name__ == "__main__":
    unittest.main()
