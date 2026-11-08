import json

class ResponseParser:
    """Converts the raw model message content into a Python dict."""

    def parse(self, raw: str | None) -> dict:
        """Parse the model's raw response; raise ValueError if invalid."""
        if not isinstance(raw, str) or not raw.strip():
            raise ValueError("AI response is empty or invalid")
        
        return json.loads(raw)
