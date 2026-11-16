import os
from dataclasses import dataclass

from dotenv import load_dotenv

from shared.errors import StartupError

DEFAULT_ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = "dots-studio/dots-3-note-preview:free"
DEFAULT_FALLBACK_MODEL = "deepseek/deepseek-v4.1-flash"
DEFAULT_MAX_ATTEMPTS = 3

@dataclass(frozen=True)
class AIConfig:
    api_key: str
    endpoint: str = DEFAULT_ENDPOINT
    model: str = DEFAULT_MODEL
    fallback_model: str = DEFAULT_FALLBACK_MODEL
    max_attempts: int = DEFAULT_MAX_ATTEMPTS

    @classmethod
    def from_env(cls):
        load_dotenv()
        api_key = os.getenv("OPENROUTER_API_KEY")
        if not api_key:
            raise StartupError(
                "OPENROUTER_API_KEY is not set. "
                "Copy .env.example to .env and set OPENROUTER_API_KEY there."
            )
        return cls(api_key=api_key)
