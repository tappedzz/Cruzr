from abc import ABC, abstractmethod
from io_layer.number_parser import NumberParser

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
        pass

class ChoiceQuestion(Question):
    """Pick ONE option by its letter or by its full text."""
 
    def _convert(self, raw):
        # letter
        if raw.upper() in self.choices:
            return self.choices[raw.upper()]
 
        # full option text
        for text in self.choices.values():
            if raw.lower() == text.lower():
                return text
 
        # neither matched
        raise ValueError(
            f"Invalid choice '{raw}', Please enter one of this {', '.join(self.choices)}"
        )
 
 
class NumberQuestion(Question):
    """A numeric answer. Accepts 80000, 80,000, 80k, 1.2m, $50,000 ...
 
    SRP: this class only checks the range and int/float. Reading the text
    is NumberParser's job."""
 
    def __init__(self, *args, min_value=None, max_value=None, as_int=False,
                 parser=None, **kwargs):
        super().__init__(*args, **kwargs)
        # DIP: the parser can be injected; the default is only a convenience.
        self._parser = parser or NumberParser()
        self.min_value = min_value
        self.max_value = max_value
        self.as_int = as_int
 
    def _convert(self, raw):
        value = self._parser.parse_number(raw)
 
        # set range for number
        if self.min_value is not None and self.max_value is not None:
            if not (self.min_value <= value <= self.max_value):
                raise ValueError(
                    f"Please enter a valid number between "
                    f"{self.min_value:,} and {self.max_value:,}."
                )
 
        # convert to int after the range check so inf/nan are already rejected
        if self.as_int:
            value = int(value)
        return value


class MultiChoiceQuestion(Question):
    #Pick A,B,C type of questions
 
    def __init__(self, *args, allowed_values=None, unknown_message=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.allowed_values = allowed_values        # None = accept anything
        self.unknown_message = unknown_message or "Unknown option: {invalid}."
 
    def _convert(self, raw):
        # string to list
        values = [x.strip().lower() for x in raw.split(",") if x.strip()]
        if not values:
            raise ValueError("Please pick at least one option, separated by commas, e.g. '1, 5'.")
 
        # map "1" -> "sedan" etc. when the question has numbered choices
        if self.choices:
            values = [self.choices.get(x, x).lower() for x in values]
 
        if self.allowed_values is not None:
            invalid = [x for x in values if x not in self.allowed_values]
            if invalid:
                raise ValueError(self.unknown_message.format(invalid=", ".join(invalid)))
        return values
 
 
class BrandQuestion(Question):
    #use brands that are scrapped
 
    def __init__(self, *args, valid_brands=(), **kwargs):
        super().__init__(*args, **kwargs)
        # DIP: the brand list is handed in, this class never loads data itself.
        self._valid_brands = {b.lower() for b in valid_brands}
 
    def _convert(self, raw):
        brand = raw.lower()
        if brand == "":
            return ""
        if "," in brand:
            raise ValueError("Please enter just one brand.")
        if brand not in self._valid_brands:
            raise ValueError(f"'{raw}' doesn't match any brand in our listings.")
        return brand
 
 
class TextQuestion(Question):
    """Free text. Used when no other question type applies."""
 
    def _convert(self, raw):
        return raw

class QuestionFactory:
    """Builds Question objects from a schema such as schemas.USER_INPUT_SCHEMA."""
 
    def __init__(self, valid_brands, car_types):
        self._valid_brands = valid_brands
        self._car_types = car_types
 
    def build_all(self, schema):
        """Build one Question per schema entry, in schema order."""
        return [self.build(field_name, spec) for field_name, spec in schema.items()]
 
    def build(self, field_name, spec):
        """Build the right Question subclass for ONE schema entry."""
        # arguments every question type shares
        common = dict(
            field_name=field_name,
            prompt=spec["prompt"],
            choices=spec.get("choices"),
            compact=bool(spec.get("compact")),
            max_len=spec.get("max_len", Question.DEFAULT_MAX_LEN),
        )
 
        if spec.get("len"):                                   # the A/B/C/D questions
            return ChoiceQuestion(**common)
 
        if spec.get("type") in (int, float):                  # budget, max_mileage
            return NumberQuestion(
                **common,
                min_value=spec.get("min"),
                max_value=spec.get("max"),
                as_int=spec["type"] is int,
            )
 
        if spec.get("multi-choice"):
            if spec.get("car_type"):
                # car type is just a MultiChoice with a whitelist, no extra class needed
                return MultiChoiceQuestion(
                    **common,
                    allowed_values=self._car_types,
                    unknown_message=(
                        "Unknown car type: {invalid}. "
                        "Use numbers 1-8 or names, separated by commas."
                    ),
                )
            return MultiChoiceQuestion(**common)
 
        if spec.get("check_brand"):
            return BrandQuestion(**common, valid_brands=self._valid_brands)
 
        return TextQuestion(**common)