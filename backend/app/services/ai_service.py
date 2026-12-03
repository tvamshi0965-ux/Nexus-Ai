from collections.abc import Iterator

from openai import APIConnectionError, APIError, APITimeoutError, OpenAI, RateLimitError

from ..config import settings
from ..utils.error_handler import AIServiceError

STYLE_INSTRUCTIONS = {
    "friendly": "Use a warm, encouraging, and conversational tone.",
    "technical": "Prioritize precision, implementation details, tradeoffs, and engineering best practices.",
    "balanced": "Balance clarity, usefulness, and concision.",
}


def _item_role_content(item) -> tuple[str, str]:
    if isinstance(item, dict):
        role = item.get("role", "user")
        content = item.get("content", "")
    else:
        role = getattr(item, "role", "user")
        content = getattr(item, "content", "")
    return (role if role in {"user", "assistant"} else "user", content)


def _raise_mapped_error(exc: Exception) -> None:
    if isinstance(exc, APITimeoutError):
        raise AIServiceError("OpenAI request timed out. Please try again.") from exc
    if isinstance(exc, RateLimitError):
        message = str(exc).lower()
        if "insufficient_quota" in message or "credit_balance_exhausted" in message or "no credits" in message:
            raise AIServiceError("OpenAI account has no credits remaining. Add credits in OpenAI Billing and try again.") from exc
        raise AIServiceError("OpenAI rate limit reached. Please wait and try again.") from exc
    if isinstance(exc, APIConnectionError):
        raise AIServiceError("AI provider is unreachable. Check that the configured base URL is running.") from exc
    if isinstance(exc, APIError):
        raise AIServiceError(f"OpenAI API error: {exc}") from exc
    raise AIServiceError("Unexpected AI service error. Please try again.") from exc


class AIService:
    def __init__(self) -> None:
        self._client: OpenAI | None = None

    @property
    def client(self) -> OpenAI | None:
        if self._client is None and settings.openai_api_key:
            self._client = OpenAI(
                api_key=settings.openai_api_key,
                base_url=settings.openai_base_url or None,
                timeout=settings.openai_timeout,
            )
        return self._client

    @property
    def is_configured(self) -> bool:
        return self.client is not None

    def _build_messages(self, history: list, response_style: str | None, system_prompt: str | None = None) -> list[dict]:
        style = (response_style or "balanced").lower()
        style_instruction = STYLE_INSTRUCTIONS.get(style, STYLE_INSTRUCTIONS["balanced"])
        prompt = system_prompt or f"{settings.system_prompt}\nResponse style: {style_instruction}"

        recent_history = history[-settings.max_history_messages :] if settings.max_history_messages > 0 else history
        messages = [{"role": "system", "content": prompt}]
        for item in recent_history:
            role, content = _item_role_content(item)
            messages.append({"role": role, "content": content})
        return messages

    def generate_response(self, history: list, response_style: str | None = None, system_prompt: str | None = None) -> str:
        client = self.client
        if client is None:
            raise AIServiceError("OpenAI API key is not configured. Set OPENAI_API_KEY in backend/.env and restart the server.")

        messages = self._build_messages(history, response_style, system_prompt)

        try:
            completion = client.chat.completions.create(
                model=settings.openai_model,
                messages=messages,
                max_tokens=settings.openai_max_tokens,
                temperature=settings.openai_temperature,
            )
        except Exception as exc:
            _raise_mapped_error(exc)

        content = (completion.choices[0].message.content or "").strip() if completion.choices else ""
        if not content:
            raise AIServiceError("OpenAI returned an empty response. Please try again.")
        return content

    def stream_response(self, history: list, response_style: str | None = None, system_prompt: str | None = None) -> Iterator[str]:
        client = self.client
        if client is None:
            raise AIServiceError("OpenAI API key is not configured. Set OPENAI_API_KEY in backend/.env and restart the server.")

        messages = self._build_messages(history, response_style, system_prompt)

        try:
            stream = client.chat.completions.create(
                model=settings.openai_model,
                messages=messages,
                max_tokens=settings.openai_max_tokens,
                temperature=settings.openai_temperature,
                stream=True,
            )
            produced = False
            for chunk in stream:
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta.content or ""
                if delta:
                    produced = True
                    yield delta
            if not produced:
                raise AIServiceError("OpenAI returned an empty response. Please try again.")
        except AIServiceError:
            raise
        except Exception as exc:
            _raise_mapped_error(exc)


ai_service = AIService()
