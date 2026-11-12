"""Validate the parsed AI response against the AI response schema."""

from schemas import AI_RESPONSE_SCHEMA, CAR_TYPES


class ResponseValidator:
    """
    Checks that the parsed response matches AI_RESPONSE_SCHEMA.

    Single Responsibility: this class checks that parsed AI data has the
    expected fields and values. ResponseParser handles JSON conversion and
    OpenRouterClient handles network requests, so validation rules can change
    without changing those responsibilities.
    """

    def __init__(self, schema: dict = AI_RESPONSE_SCHEMA):
        self.schema = schema

    def validate(self, data) -> dict:
        """Validate the parsed response; raise ValueError on any violation."""
        self._check_object(data)
        self._check_recommended(data)
        return data

    def _check_object(self, data) -> None:
        if not isinstance(data, dict):
            raise ValueError("AI response must be a JSON object")
        for field in self.schema["required"]:
            if field not in data:
                raise ValueError(f"AI response is missing required field: {field}")

    def _check_recommended(self, data) -> None:
        recommended = data["recommended"]
        if not isinstance(recommended, list):
            raise ValueError("AI response 'recommended' must be a list")

        item_schema = self.schema["properties"]["recommended"]["items"]
        for index, item in enumerate(recommended):
            if not isinstance(item, dict):
                raise ValueError(f"Recommendation {index} must be an object")

            for field in item_schema["required"]:
                if field not in item:
                    raise ValueError(f"Recommendation {index} is missing required field: {field}")

            self._check_core_fields(item, index)
            self._check_assessment_fields(item, index)

    def _check_core_fields(self, item: dict, index: int) -> None:
        for field in ("platform", "id", "reason"):
            if not isinstance(item[field], str):
                raise ValueError(f"Recommendation {index} field '{field}' must be a string")

    def _check_assessment_fields(self, item: dict, index: int) -> None:
        if item["accident_history"] is not None \
                and not isinstance(item["accident_history"], bool):
            raise ValueError(f"Recommendation {index} field 'accident_history' must be a boolean or null")

        if item["service_records"] is not None \
                and item["service_records"] not in ("full", "partial", "none"):
            raise ValueError(f"Recommendation {index} field 'service_records' must be 'full', 'partial', 'none' or null")

        if item["num_owners"] is not None \
                and not (isinstance(item["num_owners"], int) and not isinstance(item["num_owners"], bool)):
            raise ValueError(f"Recommendation {index} field 'num_owners' must be an integer or null")

        if item["car_type"] is not None and item["car_type"] not in CAR_TYPES:
            raise ValueError(f"Recommendation {index} field 'car_type' must be one of {CAR_TYPES} or null")

        if item["seats"] is not None \
                and not (isinstance(item["seats"], int) and not isinstance(item["seats"], bool)):
            raise ValueError(f"Recommendation {index} field 'seats' must be an integer or null")
