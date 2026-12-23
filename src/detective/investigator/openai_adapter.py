"""OpenAI-compatible production LLM adapter using environment configuration."""

import json
import os
import urllib.error
import urllib.request
from typing import Any

from detective.investigator.llm import LLMError, LLMResponse, ToolCall


class OpenAIInvestigatorLLM:
    """Configurable OpenAI-compatible chat completions adapter."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout_seconds: float = 30.0,
    ) -> None:
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
        self.base_url = (base_url or os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        self.model = model or os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
        self.timeout_seconds = timeout_seconds

        if not self.api_key:
            raise LLMError("OPENAI_API_KEY environment variable is not set.")

    def generate(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> LLMResponse:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.0,
        }
        if tools:
            payload["tools"] = [{"type": "function", "function": t} for t in tools]

        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise LLMError(f"LLM API HTTP error {exc.code}: {exc.reason}") from exc
        except urllib.error.URLError as exc:
            raise LLMError(f"LLM API connection/timeout error: {exc.reason}") from exc
        except (json.JSONDecodeError, KeyError) as exc:
            raise LLMError(f"Malformed LLM API response: {exc}") from exc

        try:
            message = body["choices"][0]["message"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError(f"Unexpected LLM response structure: {exc}") from exc

        tool_calls: list[ToolCall] = []
        for tc in message.get("tool_calls") or []:
            try:
                fn = tc["function"]
                args = fn.get("arguments", "{}")
                parsed_args = json.loads(args) if isinstance(args, str) else args
                tool_calls.append(
                    ToolCall(
                        call_id=tc["id"],
                        tool_name=fn["name"],
                        arguments=parsed_args,
                    )
                )
            except (KeyError, json.JSONDecodeError, TypeError) as exc:
                raise LLMError(f"Malformed tool_call in LLM response: {exc}") from exc

        return LLMResponse(content=message.get("content"), tool_calls=tool_calls)
