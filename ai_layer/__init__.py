"""
AI package: prompt building, LLM calls, and response validation.
Exposes a single RecommendationEngine.
"""

from .config import AIConfig
from .client import OpenRouterClient
from .formatting import ListingFormatter
from .prompt_builder import PromptBuilder
from .parsing import ResponseParser
from .validation import ResponseValidator
from .engine import RecommendationEngine


def build_engine() -> RecommendationEngine:
    """Composition root helper: build the engine with default wiring."""
    config = AIConfig.from_env()
    return RecommendationEngine(
        client=OpenRouterClient(config),
        prompt_builder=PromptBuilder(formatter=ListingFormatter()),
        parser=ResponseParser(),
        validator=ResponseValidator(),
        max_attempts=config.max_attempts,
    )
