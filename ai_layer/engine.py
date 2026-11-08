"""
Orchestrates the AI recommendation flow.
"""

class RecommendationEngine:
    """Builds a prompt, calls the LLM, and retries on invalid responses."""

    def __init__(self, client, prompt_builder, parser, validator, max_attempts: int = 3):
        self.client = client
        self.prompt_builder = prompt_builder
        self.parser = parser
        self.validator = validator
        self.max_attempts = max_attempts

    def recommend(self, user_input: dict, listings: list[dict]) -> dict:
        """Return a validated recommendation response for the given input."""
        prompt = self.prompt_builder.build(user_input, listings)

        for _ in range(self.max_attempts):
            raw = self.client.complete(prompt)
            try:
                return self.validator.validate(self.parser.parse(raw))
            except ValueError:
                continue

        raise ValueError(
            f"AI returned an invalid response after {self.max_attempts} attempts"
        )
