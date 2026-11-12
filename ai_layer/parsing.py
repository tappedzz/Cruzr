import json

class ResponseParser:
    """Convert raw model message content from JSON into a Python dict.

    Single Responsibility: this class only converts JSON text to Python data.
    ResponseValidator separately checks required fields and their types, so
    changes to the response rules do not need to change JSON parsing.
    """

    def parse(self, raw: str | None) -> dict:
        """Parse the model's raw response; raise ValueError if invalid."""
        if not isinstance(raw, str) or not raw.strip():
            raise ValueError("AI response is empty or invalid")
        
        return json.loads(raw)
