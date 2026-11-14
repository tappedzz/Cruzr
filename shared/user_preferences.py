import schemas


class UserPreferences:
    """The user's search answers, turned into values the rules can use.

    Every property returns None when the user has no preference.
    """

    def __init__(self, answers: dict):
        self.__answers = dict(answers or {})

    @property
    def budget(self) -> float:
        return self.__answers.get("budget") or None

    @property
    def seats(self) -> int:
        return self.__answer_value("seater")

    @property
    def min_coe_years(self) -> float:
        return self.__answer_value("coe")

    @property
    def min_year(self) -> int:
        return self.__answer_value("manufacturing_year")

    @property
    def max_mileage(self) -> int:
        return self.__answers.get("max_mileage") or None   # 0 means no limit

    @property
    def transmission(self) -> str:
        return self.__answer_value("transmission")

    @property
    def fuel_type(self) -> str:
        return self.__answer_value("fuel_type")

    @property
    def car_types(self) -> list[str]:
        car_types = self.__answers.get("car_type") or []
        if isinstance(car_types, str):
            car_types = car_types.split(",")
        choices = schemas.USER_INPUT_SCHEMA["car_type"]["choices"]
        types = []
        for token in car_types:
            key = self.__choice_key("car_type", token)
            if key:
                types.append(choices[key].lower())
        return types or None

    @property
    def risk_tolerance(self) -> str:
        """'low', 'moderate' or 'high'; None for no preference."""
        return self.__answer_value("risk_tolerance")

    @property
    def brand(self) -> str:
        brand = self.__answers.get("brand")
        return brand.lower() if brand else None

    def __choice_key(self, field: str, answer: str) -> str:
        """Accept either the MCQ key ('A') or the choice text ('Automatic transmission')."""
        choices = schemas.USER_INPUT_SCHEMA[field]["choices"]
        answer = str(answer).strip()
        if answer in choices:
            return answer
        for key, text in choices.items():
            if text.lower() == answer.lower():
                return key
        return None

    def __answer_value(self, field: str):
        """Value behind a multiple-choice answer, or None for 'No preference'."""
        answer = self.__answers.get(field)
        if not answer:
            return None
        key = self.__choice_key(field, answer)
        return schemas.USER_INPUT_SCHEMA[field]["values"].get(key)

    