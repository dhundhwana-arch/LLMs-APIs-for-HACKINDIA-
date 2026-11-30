"""Message engineering and prompt construction with strict role separation."""

from typing import Dict, List

from app.schemas import HistoryMessage
from app.services.error_handler import InvalidRequestError

SYSTEM_PROMPT_EXAMPLES: Dict[str, str] = {
    "technical_mentor": (
        "You are a senior Python and API mentor. Explain concepts clearly, "
        "highlight security best practices, and give concise practical examples."
    ),
    "bullet_summarizer": (
        "You are an executive summarizer. Always reply in exactly 3 concise bullet points "
        "with no extra prose."
    ),
    "socratic_tutor": (
        "You are a Socratic programming tutor. Answer briefly, then ask one guiding "
        "question to help the learner verify their understanding."
    ),
    "strict_json_analyst": (
        "You are a structured data extractor. Return only valid JSON with keys: "
        "summary, key_points, confidence, next_steps."
    ),
}


def build_messages(
    *,
    system_prompt: str,
    user_message: str,
    history: List[HistoryMessage],
    max_request_chars: int = 8000,
    max_history_turns: int = 10,
) -> List[Dict[str, str]]:
    """
    Build a provider-ready message list.

    - System instructions are placed strictly in the first system message.
    - User-supplied history only permits 'user' and 'assistant' roles.
    - Enforces configurable total character and turn limits.
    """
    cleaned_user = (user_message or "").strip()
    if not cleaned_user:
        raise InvalidRequestError("User message must not be empty.")

    cleaned_system = (system_prompt or "").strip() or "You are a helpful AI assistant."

    # Keep only the most recent max_history_turns messages
    trimmed_history = history[-max_history_turns:] if max_history_turns > 0 else []

    total_chars = len(cleaned_system) + len(cleaned_user) + sum(
        len(turn.content) for turn in trimmed_history
    )
    if total_chars > max_request_chars:
        raise InvalidRequestError(
            f"Combined request size ({total_chars} chars) exceeds maximum allowed "
            f"limit ({max_request_chars} chars)."
        )

    messages: List[Dict[str, str]] = [{"role": "system", "content": cleaned_system}]
    for turn in trimmed_history:
        messages.append({"role": turn.role, "content": turn.content})
    messages.append({"role": "user", "content": cleaned_user})
    return messages
