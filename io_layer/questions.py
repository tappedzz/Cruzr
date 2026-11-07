from abc import ABC, abstractmethod

class Question(ABC):

    DEFAULT_MAX_LEN = 300
 
    def __init__(self, field_name, prompt, choices=None, compact=False, max_len=DEFAULT_MAX_LEN):
        self.field_name = field_name
        self.prompt = prompt
        self.choices = choices
        self.compact = compact
        self.max_len = max_len

    def validate(self, raw):
        raw = raw.strip()
        if len(raw) > self.max_len:
            raise ValueError(f"Please keep your answer under {self.max_len} characters.")
        return self._convert(raw)

    @abstractmethod
    def _convert(self, raw):
        # Turn a stripped, length-checked string into the final value,
        # or raise ValueError with a friendly message.
