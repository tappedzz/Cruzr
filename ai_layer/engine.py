"""
Orchestrates the AI recommendation flow.
"""

class RecommendationEngine:
    """Coordinate the steps that produce one validated recommendation.

    Single Responsibility: this class controls the order of the workflow and
    retries invalid responses. It delegates prompt building, API calls,
    parsing, and validation to separate objects, so each step can be changed
    independently.

    Open/Closed: the client is supplied to the constructor. A different
    LLMClient implementation can be used without editing recommend(). The
    default build_engine() still selects OpenRouterClient.
    """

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
