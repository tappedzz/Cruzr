import re
 
class NumberParser:
    ERROR_MESSAGE = "Please enter a number like 50000, 50,000, 50k or 1.2m."
 
    # Order matters: "million" is tried before "mil", and "mil" before "m".
    SUFFIXES = (
        ("million", 1_000_000),
        ("mil", 1_000_000),
        ("m", 1_000_000),
        ('thousand',1_000),
        ("k", 1_000),
    )
 
    def parse_number(self, raw):
        # Turn things like 50k, 1.2m, 1.2 million or $50,000 into float
        text = raw.strip().lower().replace("$", "")
 
        text, multiplier = self._strip_suffix(text)
 
        # comma error handling
        if "," in text:
            if not re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", text):
                raise ValueError(self.ERROR_MESSAGE)
            text = text.replace(",", "")
 
        try:
            return round(float(text) * multiplier, 2)
        except ValueError:
            raise ValueError(self.ERROR_MESSAGE)
 
    def _strip_suffix(self, text):
        """Split '50k' into ('50', 1000). No suffix -> (text, 1)."""
        for suffix, multiplier in self.SUFFIXES:
            if text.endswith(suffix):
                return text[:-len(suffix)].strip(), multiplier
        return text.strip(), 1