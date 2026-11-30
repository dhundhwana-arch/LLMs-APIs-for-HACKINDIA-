"""Safe JSON extraction and Pydantic validation for structured LLM outputs."""

import json
import re
from typing import Tuple

from pydantic import ValidationError

from app.schemas import StructuredAnalysis
from app.services.error_handler import MalformedStructuredOutputError

CODE_FENCE_PATTERN = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL | re.IGNORECASE)


def parse_and_validate_structured_output(raw_text: str) -> Tuple[StructuredAnalysis, str]:
    """
    Parse raw LLM text into a validated StructuredAnalysis model.

    Returns (validated_model, parse_method).
    Raises MalformedStructuredOutputError if JSON cannot be parsed or fails validation.
    """
    if not raw_text or not raw_text.strip():
        raise MalformedStructuredOutputError(
            "Model returned an empty response instead of structured JSON."
        )

    cleaned = raw_text.strip()
    parse_method = "direct_json"
    candidate_json = cleaned

    # Fallback 1: Strip markdown ```json ... ``` fences if present
    fence_match = CODE_FENCE_PATTERN.search(cleaned)
    if fence_match:
        candidate_json = fence_match.group(1).strip()
        parse_method = "fenced_json_fallback"
    elif not cleaned.startswith("{"):
        # Fallback 2: Extract first JSON object substring if wrapped in prose
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            candidate_json = cleaned[start : end + 1]
            parse_method = "substring_json_fallback"

    try:
        parsed_dict = json.loads(candidate_json)
    except json.JSONDecodeError as exc:
        raise MalformedStructuredOutputError(
            f"Model output is not valid JSON (parse error at line {exc.lineno}, col {exc.colno})."
        ) from exc

    if not isinstance(parsed_dict, dict):
        raise MalformedStructuredOutputError(
            "Structured output must be a JSON object matching the required schema."
        )

    try:
        validated = StructuredAnalysis(**parsed_dict)
    except ValidationError as exc:
        first_err = exc.errors()[0] if exc.errors() else {"loc": ["unknown"], "msg": "invalid"}
        field_name = ".".join(str(x) for x in first_err.get("loc", []))
        raise MalformedStructuredOutputError(
            f"JSON parsed but failed schema validation on '{field_name}': {first_err.get('msg')}."
        ) from exc

    return validated, parse_method
