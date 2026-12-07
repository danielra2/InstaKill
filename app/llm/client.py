"""Week 9: a minimal client for a LOCAL OpenAI-compatible chat completions server
(LM Studio, Ollama, llama.cpp server). Standard library only: no LLM framework, no SDK.

Configuration comes from environment variables (see README, "Configuration"):

    LLM_URL              full URL of the chat completions endpoint
    LLM_MODEL            model name sent to the server
    LLM_TIMEOUT_SECONDS  default 30
"""
import json
import os
import socket
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Protocol

DEFAULT_TIMEOUT_SECONDS = 30.0


class LLMError(Exception):
    """Base class of the errors of this module."""


class LLMUnavailableError(LLMError):
    """Not configured, unreachable, too slow, or the server answered with an HTTP error. -> 503"""


class LLMBadResponseError(LLMError):
    """The server answered, but not with a usable message (not JSON, no choices...)."""


@dataclass(frozen=True)
class LLMConfig:
    url: str | None
    model: str | None
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS

    @classmethod
    def from_env(cls, environ: dict[str, str] | None = None) -> "LLMConfig":
        env = os.environ if environ is None else environ
        raw_timeout = env.get("LLM_TIMEOUT_SECONDS", "").strip()
        try:
            timeout = float(raw_timeout) if raw_timeout else DEFAULT_TIMEOUT_SECONDS
        except ValueError:
            timeout = DEFAULT_TIMEOUT_SECONDS
        return cls(
            url=env.get("LLM_URL", "").strip() or None,
            model=env.get("LLM_MODEL", "").strip() or None,
            timeout_seconds=timeout if timeout > 0 else DEFAULT_TIMEOUT_SECONDS,
        )


class ChatClient(Protocol):
    """What the services need: send one chat completions request, get the assistant message."""

    model: str

    def chat(self, messages: list[dict[str, Any]], **options: Any) -> dict[str, Any]: ...


class HttpChatClient:
    def __init__(self, config: LLMConfig) -> None:
        self._config = config
        self.model = config.model or "(LLM_MODEL not set)"

    def chat(self, messages: list[dict[str, Any]], **options: Any) -> dict[str, Any]:
        """POST {model, messages, temperature, **options}; returns choices[0].message (a dict)."""
        if not self._config.url or not self._config.model:
            raise LLMUnavailableError("The LLM is not configured: set LLM_URL and LLM_MODEL.")
        payload = {"model": self._config.model, "messages": messages, "temperature": 0.7, **options}
        request = urllib.request.Request(
            self._config.url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self._config.timeout_seconds) as response:
                body = response.read().decode("utf-8")
        except (TimeoutError, socket.timeout) as exc:
            raise LLMUnavailableError("The LLM server took too long to answer.") from exc
        except urllib.error.HTTPError as exc:
            raise LLMUnavailableError(f"The LLM server answered with HTTP {exc.code}.") from exc
        except (urllib.error.URLError, OSError) as exc:
            if isinstance(getattr(exc, "reason", None), (TimeoutError, socket.timeout)):
                raise LLMUnavailableError("The LLM server took too long to answer.") from exc
            raise LLMUnavailableError("The LLM server is unreachable.") from exc
        try:
            message = json.loads(body)["choices"][0]["message"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMBadResponseError("The LLM server did not return a chat completion.") from exc
        if not isinstance(message, dict):
            raise LLMBadResponseError("The LLM server did not return a message object.")
        return message
