import json
import requests
from abc import ABC, abstractmethod
from .config import AIConfig


class LLMError(Exception):
    """Raised when a completion request fails (network or malformed reply)."""

class InvalidAPIKeyError(LLMError):
    """Raised when the API key is invalid or missing."""

class LLMClient(ABC):
    """Minimal interface the service depends on: prompt in, raw text out."""

    @abstractmethod
    def complete(self, prompt: str) -> str:
        """Return the model's raw message content for the given prompt."""


class OpenRouterClient(LLMClient):
    """Calls OpenRouter's chat completions API with a fallback model."""

    def __init__(self, config: AIConfig, session: requests.Session | None = None):
        self._config = config
        self._session = session or requests.Session()

    def complete(self, prompt: str) -> str:
        """Try the primary model, then the fallback; raise LLMError if both fail."""
        for model in (self._config.model, self._config.fallback_model):
            try:
                return self._post(model, prompt)
            except InvalidAPIKeyError:
                raise
            except (requests.RequestException, LLMError):
                continue
        raise LLMError("All models failed to return a completion")

    def _post(self, model: str, prompt: str) -> str:
        """Send one request and extract the message content."""
        try:
            response = self._session.post(
                url=self._config.endpoint,
                headers={
                    "Authorization": f"Bearer {self._config.api_key}",
                    "Content-Type": "application/json",
                },
                data=json.dumps({
                    "model": model,
                    "messages": [{"role": "user", "content": prompt}],
                    "reasoning": {"enabled": False},
                    "response_format": {
                        "type": "json_schema",
                        "json_schema": {
                            "name": "car_recommendation",
                            "strict": True,
                            "schema": self._schema(),
                        },
                    },
                }),
                timeout=30,
            )
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]
        except (requests.RequestException, KeyError, IndexError, TypeError, requests.HTTPError) as exc:
            if exc.response is not None and exc.response.status_code == 401:
                raise InvalidAPIKeyError("Invalid or missing OpenRouter API key") from exc
            raise LLMError(f"OpenRouter request failed for model {model}: {exc}") from exc

    def _schema(self) -> dict:
        from schemas import AI_RESPONSE_SCHEMA
        return AI_RESPONSE_SCHEMA
